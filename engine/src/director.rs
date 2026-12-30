use crate::{
    frame::{Layout, Plan, SHADERS, UNIFORM_BYTES, View, check_portrait, playback_pipelines},
    image::{self, PLATES},
    mesh::{self, Models},
    pack::Pack,
    world::{Shot, World},
};
use anyhow::{Context, Result, ensure};
use serde::Deserialize;
use serde_json::{Value, json};

#[derive(Deserialize)]
pub struct Stage {
    pub width: u32,
    pub height: u32,
    pub seed: u32,
    pub limit: u32,
    pub moment: Option<f64>,
    pub cue: String,
    pub locked: bool,
    pub natural: bool,
    pub gentle: bool,
    pub dim: bool,
    pub samples: u32,
    pub panels: Vec<[u32; 4]>,
    pub portrait_area: Option<[u32; 4]>,
}

pub struct Director {
    pub shot: Shot,
    views: Vec<View>,
    samples: u32,
}

impl Director {
    pub fn new(world: &World, stage: Stage) -> Result<Self> {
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
            exclude: vec![],
            reduced: stage.gentle,
            dim: stage.dim,
            wall: None,
            portrait_area: stage.portrait_area,
            limit: stage.limit.min(16384),
        };
        ensure!(matches!(stage.samples, 1 | 4), "unsupported samples");
        ensure!(moment.abs() < 1e10, "unsupported light");
        let layout = Layout::new([shot.width, shot.height], stage.panels)?;
        if let Some(area) = shot.portrait_area {
            check_portrait(layout.size, area)?;
        }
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

    pub fn plan(&self, world: &World, at: f64) -> Result<Plan> {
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

pub fn inventory(models: &Models, hash: &str) -> Value {
    let mut formats = json!({});
    for program in SHADERS {
        let layout = mesh::layout(program.name);
        let mut attributes = vec![];
        for (i, stream) in layout.iter().enumerate() {
            for attr in stream.attributes {
                attributes.push(json!({
                    "location": attr.shader_location,
                    "offset": attr.offset,
                    "stride": stream.array_stride,
                    "binding": i,
                    "instance": stream.step_mode == wgpu::VertexStepMode::Instance,
                    "format": format!("{:?}", attr.format),
                }));
            }
        }
        formats[program.name] = json!(attributes);
    }
    let mut meshes = json!({});
    for (name, groups) in models {
        meshes[name] = groups
            .iter()
            .map(|g| {
                json!({
                    "streams": g.streams.len(),
                    "indexed": !g.indices.is_empty(),
                    "short": g.short,
                    "instances": g.instances,
                    "count": g.vertices,
                })
            })
            .collect();
    }
    json!({
        "hash": hash,
        "uniform_bytes": UNIFORM_BYTES,
        "formats": formats,
        "meshes": meshes,
        "pictures": PLATES,
        "pipelines": playback_pipelines(4),
    })
}

pub fn picture(pack: &Pack, name: &str) -> Result<Vec<u8>> {
    if name == "uWeather" {
        return Ok(pack.get("clouds.bin")?.to_vec());
    }
    let &(_, file, size) = PLATES
        .iter()
        .find(|p| p.0 == name)
        .context("unknown image")?;
    image::rgba(pack, file, size)
}

pub fn geometry<'a>(models: &'a Models, name: &str, group: usize, stream: i64) -> Result<&'a [u8]> {
    let mesh = models
        .get(name)
        .and_then(|groups| groups.get(group))
        .context("unknown geometry")?;
    Ok(if stream == -1 {
        &mesh.indices
    } else {
        mesh.streams
            .get(usize::try_from(stream)?)
            .context("unknown vertex stream")?
    })
}

impl Plan {
    pub fn write_uniforms(&self, output: &mut [u8]) -> Result<()> {
        ensure!(
            output.len() == self.draws * UNIFORM_BYTES,
            "wrong uniform buffer size"
        );
        for (bytes, draw) in output
            .as_chunks_mut::<UNIFORM_BYTES>()
            .0
            .iter_mut()
            .zip(self.passes.iter().flat_map(|p| &p.draws))
        {
            bytes.copy_from_slice(bytemuck::cast_slice(&draw.block.0));
        }
        Ok(())
    }
}
