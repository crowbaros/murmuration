mod presentation;

use anyhow::{Context, Result, ensure};
use fjord::{
    frame::{Layout, Plan, SHADERS, UNIFORM_BYTES, View, playback_pipelines},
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
    json!({
        "hash":hash,
        "uniform_bytes":UNIFORM_BYTES,
        "formats":formats,
        "meshes":meshes,
        "pictures":PLATES,
        "pipelines":playback_pipelines(4)
    })
}

#[derive(GodotClass)]
#[class(init,base=RefCounted)]
struct FjordFlight {
    observer: Option<presentation::Observer>,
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
    fn observe_window(&mut self, dir: GString) -> bool {
        checked((|| {
            self.observer = Some(presentation::Observer::open(Path::new(&dir.to_string()))?);
            Ok(true)
        })())
    }

    #[func]
    fn mark_frame(&mut self, at: f64, paths: i64) -> bool {
        checked((|| {
            let director = self.director.as_ref().context("missing flight")?;
            let observer = self.observer.as_mut().context("missing observer")?;
            observer.mark(&director.shot, at, paths)?;
            Ok(true)
        })())
    }

    #[func]
    fn finish_window(&mut self) -> bool {
        checked(
            self.observer
                .take()
                .map(presentation::Observer::finish)
                .transpose()
                .map(|_| true),
        )
    }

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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn opening_includes_reflections_and_multisampled_wings() {
        let meta = inventory(&Models::new(), "study");
        let variants = meta["pipelines"].as_array().unwrap();
        for key in [
            json!(["flight", "Solid", true, 1]),
            json!(["flight", "Over", true, 4]),
            json!(["birds", "Flat", false, 1]),
        ] {
            assert!(variants.contains(&key));
        }
        for key in variants {
            assert!(meta["formats"][key[0].as_str().unwrap()].is_array());
        }
    }

    #[test]
    fn flight_and_perch_expose_distinct_pose_streams() {
        let meta = inventory(&Models::new(), "study");
        let formats = &meta["formats"];
        let flight = formats["flight"].as_array().unwrap();
        let rest = formats["rest"].as_array().unwrap();
        assert_eq!(&rest[..flight.len()], flight);
        assert!(
            flight
                .iter()
                .all(|v| v["binding"] == 0 && v["stride"] == 28 && v["instance"] == false)
        );
        assert_eq!(rest.len(), flight.len() + 2);
        assert!(
            rest[flight.len()..]
                .iter()
                .all(|v| v["binding"] == 1 && v["stride"] == 12)
        );
    }

    #[test]
    fn each_flock_instance_keeps_the_same_key_in_light_and_shadow() {
        let meta = inventory(&Models::new(), "study");
        let formats = &meta["formats"];
        assert_eq!(formats["shadow"], formats["birds"]);
        for name in ["scouts", "birds", "shadow"] {
            let attrs = formats[name].as_array().unwrap();
            let key = attrs.iter().find(|a| a["location"] == 7).unwrap();
            assert_eq!(key["format"], "Float32x3");
            assert_eq!(key["binding"], 0);
            assert_eq!(key["instance"], true);
            assert_eq!(key["offset"], 40);
            assert_eq!(key["stride"], 52);
        }
    }

    #[test]
    #[ignore = "requires the exported scene in FJORD_PACK"]
    fn joined_views_share_the_same_flock_and_continue_past_the_cue() -> Result<()> {
        let file = std::env::var_os("FJORD_PACK").context("set FJORD_PACK")?;
        let pack = Pack::open(Path::new(&file))?;
        let world = World::new(&pack)?;
        let stage = |cue: &str, panels| Stage {
            width: 7680,
            height: 2160,
            seed: 9801,
            limit: 8192,
            moment: Some(590.0),
            cue: cue.to_owned(),
            locked: false,
            natural: false,
            gentle: false,
            dim: false,
            samples: 4,
            panels,
        };
        let joined = Director::new(
            &world,
            stage("gathering", vec![[0, 0, 3840, 2160], [3840, 0, 3840, 2160]]),
        )?;
        let whole = Director::new(&world, stage("gathering", vec![]))?;
        let spontaneous = Director::new(&world, stage("", vec![]))?;
        let bank = joined.plan(&world, 41.5)?;
        assert!(bank.paths >= 100_000);
        assert_eq!(bank.paths, whole.plan(&world, 41.5)?.paths);
        assert_eq!(bank.passes.iter().filter(|p| p.name == "uFlock").count(), 1);
        assert_eq!(bank.passes.iter().filter(|p| p.name == "output").count(), 2);
        for at in [600., 1200., 90000.] {
            let directed = whole.plan(&world, at)?;
            let ordinary = spontaneous.plan(&world, at)?;
            assert_eq!(
                serde_json::to_value(&directed)?,
                serde_json::to_value(&ordinary)?
            );
            let uniforms = |plan: Plan| {
                plan.passes
                    .into_iter()
                    .flat_map(|p| p.draws)
                    .map(|d| d.block.0)
            };
            assert!(uniforms(directed).eq(uniforms(ordinary)), "world time {at}");
        }
        assert!(joined.plan(&world, f64::NAN).is_err());
        Ok(())
    }
}
