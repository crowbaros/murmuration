use anyhow::{Context, Result, ensure};
use fjord::{
    frame::{Layout, Plan, SHADERS, UNIFORM_BYTES, View},
    image::{self, PLATES},
    mesh::{self, Models},
    pack::Pack,
    world::{Shot, World},
};
use godot::prelude::*;
use serde::Deserialize;
use serde_json::{Value, json};
use std::path::Path;

struct Bridge;

#[gdextension]
unsafe impl ExtensionLibrary for Bridge {}

#[derive(Deserialize)]
struct Stage {
    width: u32,
    height: u32,
    seed: u32,
    limit: u32,
    moment: Option<f64>,
    cue: String,
    locked: bool,
    natural: bool,
    gentle: bool,
    dim: bool,
    samples: u32,
    panels: Vec<[u32; 4]>,
}

struct Director {
    shot: Shot,
    views: Vec<View>,
    samples: u32,
}

impl Director {
    fn new(world: &World, stage: Stage) -> Result<Self> {
        let schedule = world.schedule()?;
        ensure!(
            stage.cue.is_empty() || schedule.cues.values().any(|cue| cue == &stage.cue),
            "unknown cue"
        );
        let moment = stage
            .moment
            .or_else(|| schedule.light.get(&stage.cue).copied())
            .unwrap_or(691.);
        let shot = Shot {
            width: stage.width,
            height: stage.height,
            moment,
            time: moment,
            cue: (!stage.cue.is_empty()).then_some(stage.cue),
            seed: stage.seed,
            locked: stage.locked,
            natural: stage.natural,
            reduced: stage.gentle,
            dim: stage.dim,
            wall: None,
            limit: stage.limit.min(16384),
        };
        ensure!(matches!(stage.samples, 1 | 4), "unsupported samples");
        ensure!(moment.abs() < 1e10, "unsupported light");
        let layout = Layout::new([shot.width, shot.height], stage.panels)?;
        let views = layout.views();
        ensure!(
            views
                .iter()
                .all(|v| v.size.iter().all(|&s| s <= shot.limit)),
            "panel exceeds maximum texture size"
        );
        Ok(Self {
            shot,
            views,
            samples: stage.samples,
        })
    }

    fn plan(&self, world: &World, at: f64) -> Result<Plan> {
        ensure!(at.abs() < 1e10, "unsupported world time");
        let scene = world.scene(&Shot {
            time: self.shot.moment + at,
            ..self.shot.clone()
        })?;
        let plan = Plan::new(&scene, &self.views, self.samples, self.shot.limit)?;
        ensure!(
            plan.passes
                .iter()
                .all(|p| p.size.iter().all(|&n| n > 0 && n <= self.shot.limit)),
            "render target exceeds device limit"
        );
        Ok(plan)
    }
}

fn inventory(models: &Models, hash: &str) -> Value {
    let mut formats = json!({});
    for program in SHADERS {
        let layout = mesh::layout(program.name);
        let mut attributes = vec![];
        for (i, stream) in layout.iter().enumerate() {
            for attr in stream.attributes {
                attributes.push(json!({"location":attr.shader_location,"offset":attr.offset,"stride":stream.array_stride,
                    "binding":i,"instance":format!("{:?}",stream.step_mode)=="Instance","format":format!("{:?}",attr.format)}));
            }
        }
        formats[program.name] = json!(attributes);
    }
    let mut meshes = json!({});
    for (name, groups) in models {
        meshes[name] = json!(
            groups
                .iter()
                .map(
                    |g| json!({"streams":g.streams.len(),"indexed":!g.indices.is_empty(),
            "short":g.short,"instances":g.instances,"count":g.vertices})
                )
                .collect::<Vec<_>>()
        );
    }
    json!({"hash":hash,"uniform_bytes":UNIFORM_BYTES,"formats":formats,"meshes":meshes,"pictures":PLATES})
}

#[derive(GodotClass)]
#[class(init,base=RefCounted)]
struct FjordFlight {
    world: Option<World>,
    pack: Option<Pack>,
    director: Option<Director>,
    models: Models,
    parameters: PackedByteArray,
}

fn checked<T: Default>(result: Result<T>) -> T {
    match result {
        Ok(item) => item,
        Err(e) => {
            godot_error!("Fjord: {e:#}");
            T::default()
        }
    }
}

impl FjordFlight {
    fn load(&mut self, path: &str) -> Result<GString> {
        let pack = Pack::open(Path::new(path))?;
        self.models = mesh::load(&pack)?;
        let world = World::new(&pack)?;
        let mut meta = inventory(&self.models, &pack.hash);
        meta["cues"] = json!(world.schedule()?.cues);
        self.world = Some(world);
        self.pack = Some(pack);
        Ok(GString::from(&meta.to_string()))
    }

    fn texture(&self, name: &str) -> Result<PackedByteArray> {
        let pack = self.pack.as_ref().context("no pack")?;
        if name == "uWeather" {
            return Ok(PackedByteArray::from(pack.get("clouds.bin")?));
        }
        let &(_, file, size) = PLATES
            .iter()
            .find(|p| p.0 == name)
            .context("unknown image")?;
        Ok(PackedByteArray::from(
            image::rgba(pack, file, size)?.as_slice(),
        ))
    }

    fn plan(&mut self, at: f64) -> Result<GString> {
        let plan = self
            .director
            .as_ref()
            .context("missing direction")?
            .plan(self.world.as_ref().context("missing world")?, at)?;
        self.parameters.resize(plan.draws * UNIFORM_BYTES);
        for (bytes, draw) in self
            .parameters
            .as_mut_slice()
            .as_chunks_mut::<UNIFORM_BYTES>()
            .0
            .iter_mut()
            .zip(plan.passes.iter().flat_map(|p| &p.draws))
        {
            bytes.copy_from_slice(bytemuck::cast_slice(&draw.block.0));
        }
        Ok(GString::from(&serde_json::to_string(&plan)?))
    }
}

#[godot_api]
impl FjordFlight {
    #[func]
    fn open_pack(&mut self, path: GString) -> GString {
        checked(self.load(&path.to_string()))
    }

    #[func]
    fn direct(&mut self, settings: GString) -> bool {
        checked((|| {
            let world = self.world.as_ref().context("missing world")?;
            self.director = Some(Director::new(
                world,
                serde_json::from_str(&settings.to_string())?,
            )?);
            Ok(true)
        })())
    }

    #[func]
    fn moment(&self) -> f64 {
        self.director
            .as_ref()
            .map_or(0.0, |director| director.shot.moment)
    }

    #[func]
    fn picture(&self, name: GString) -> PackedByteArray {
        checked(self.texture(&name.to_string()))
    }

    #[func]
    fn geometry(&self, name: GString, group: i64, stream: i64) -> PackedByteArray {
        checked((|| {
            let mesh = self
                .models
                .get(&name.to_string())
                .and_then(|groups| groups.get(group as usize))
                .context("unknown geometry")?;
            let data = if stream < 0 {
                &mesh.indices
            } else {
                mesh.streams
                    .get(stream as usize)
                    .context("unknown vertex stream")?
            };
            Ok(PackedByteArray::from(data.as_slice()))
        })())
    }

    #[func]
    fn release_geometry(&mut self) {
        self.models.clear();
    }

    #[func]
    fn sample(&mut self, at: f64) -> GString {
        checked(self.plan(at))
    }

    #[func]
    fn uniforms(&self) -> PackedByteArray {
        self.parameters.clone()
    }
}
