use crate::{
    flight::Flight,
    frame::{Block, Layout, STEERING_KIND, UNIFORM_BYTES},
    gpu::Renderer,
    mesh,
    options::Options,
    pack::Pack,
    world::World,
};
use anyhow::{Result, ensure};
use serde::Serialize;
use serde_json::json;
use std::{
    io::{self, BufWriter, Write},
    sync::mpsc,
};
use wgpu::{self as w, util::DeviceExt};

struct Survey {
    params: w::Buffer,
    result: w::Buffer,
    download: w::Buffer,
    pipeline: w::ComputePipeline,
    groups: [w::BindGroup; 2],
    live: Option<(w::Buffer, w::BindGroup)>,
}

impl Survey {
    fn new(device: &w::Device, pack: &Pack, birds: u32) -> Result<Self> {
        let scope = device.push_error_scope(w::ErrorFilter::Validation);
        let shader = device.create_shader_module(w::ShaderModuleDescriptor {
            label: Some("trajectory survey"),
            source: w::util::make_spirv(include_bytes!(concat!(
                env!("OUT_DIR"),
                "/survey.comp.spv"
            ))),
        });
        if let Some(e) = pollster::block_on(scope.pop()) {
            anyhow::bail!(
                "{e} {:?}",
                pollster::block_on(shader.get_compilation_info())
            );
        }
        let pipeline = device.create_compute_pipeline(&w::ComputePipelineDescriptor {
            label: Some("trajectory survey"),
            layout: None,
            module: &shader,
            entry_point: Some("main"),
            compilation_options: Default::default(),
            cache: None,
        });
        let atlas = device.create_buffer_init(&w::util::BufferInitDescriptor {
            label: Some("atlas"),
            usage: w::BufferUsages::STORAGE,
            contents: &mesh::seeds(pack.get("school.bin")?),
        });
        let buffer = |size, usage| {
            device.create_buffer(&w::BufferDescriptor {
                label: Some("survey"),
                size,
                usage,
                mapped_at_creation: false,
            })
        };
        let params = buffer(
            UNIFORM_BYTES as u64,
            w::BufferUsages::UNIFORM | w::BufferUsages::COPY_DST,
        );
        let result = buffer(
            38170 * 32,
            w::BufferUsages::STORAGE | w::BufferUsages::COPY_SRC,
        );
        let download = buffer(
            38170 * 32,
            w::BufferUsages::COPY_DST | w::BufferUsages::MAP_READ,
        );
        let bind = |index, entries: &[w::BindGroupEntry]| {
            device.create_bind_group(&w::BindGroupDescriptor {
                label: Some("trajectory"),
                layout: &pipeline.get_bind_group_layout(index),
                entries,
            })
        };
        let group = bind(
            0,
            &[w::BindGroupEntry {
                binding: 0,
                resource: params.as_entire_binding(),
            }],
        );
        let paths = |atlas: &w::Buffer| {
            bind(
                1,
                &[
                    w::BindGroupEntry {
                        binding: 0,
                        resource: atlas.as_entire_binding(),
                    },
                    w::BindGroupEntry {
                        binding: 1,
                        resource: result.as_entire_binding(),
                    },
                ],
            )
        };
        Ok(Self {
            params,
            download,
            groups: [group, paths(&atlas)],
            live: (birds > 0).then(|| {
                let buf = buffer(
                    u64::from(birds) * mesh::SCHOOL_STRIDE as u64,
                    w::BufferUsages::STORAGE | w::BufferUsages::COPY_DST,
                );
                let group = paths(&buf);
                (buf, group)
            }),
            result,
            pipeline,
        })
    }

    fn read(
        &self,
        gpu: &Renderer,
        data: &Block,
        count: u32,
        instances: &[u8],
    ) -> Result<Vec<[f32; 8]>> {
        ensure!((1..=38170).contains(&count), "invalid survey size");
        gpu.queue
            .write_buffer(&self.params, 0, bytemuck::cast_slice(&data.0));
        let group = if instances.is_empty() {
            &self.groups[1]
        } else {
            let (buffer, group) = self
                .live
                .as_ref()
                .ok_or_else(|| anyhow::anyhow!("missing steering bank"))?;
            gpu.queue.write_buffer(buffer, 0, instances);
            group
        };
        let mut encoder = gpu.device.create_command_encoder(&Default::default());
        {
            let mut pass = encoder.begin_compute_pass(&Default::default());
            pass.set_pipeline(&self.pipeline);
            pass.set_bind_group(0, &self.groups[0], &[]);
            pass.set_bind_group(1, group, &[]);
            pass.dispatch_workgroups(count.div_ceil(64), 1, 1);
        }
        let size = u64::from(count) * 32;
        encoder.copy_buffer_to_buffer(&self.result, 0, &self.download, 0, size);
        gpu.queue.submit([encoder.finish()]);
        let (tx, rx) = mpsc::channel();
        self.download
            .slice(..size)
            .map_async(w::MapMode::Read, move |r| {
                let _ = tx.send(r);
            });
        gpu.device.poll(w::PollType::wait_indefinitely())?;
        rx.recv()??;
        let points =
            bytemuck::cast_slice(&self.download.slice(..size).get_mapped_range()?).to_vec();
        self.download.unmap();
        Ok(points)
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Feature {
    Eye(usize),
    Brow,
    Bill,
}

fn feature(bird: &[u8; 40]) -> Option<Feature> {
    let tone = f32::from(i16::from_le_bytes([bird[38], bird[39]])) / 32000.;
    if tone > 0.54 {
        let side = i16::from_le_bytes([bird[34], bird[35]]);
        Some(Feature::Eye(usize::from(side > 0)))
    } else if tone < -0.2 {
        Some(Feature::Brow)
    } else if tone > 0.25 && tone < 0.53 {
        Some(Feature::Bill)
    } else {
        None
    }
}

#[derive(Clone, Default, Serialize)]
struct Face {
    eyes: [u32; 2],
    brows: u32,
    bill: u32,
}

impl Face {
    fn count(&mut self, part: Feature) {
        match part {
            Feature::Eye(side) => self.eyes[side] += 1,
            Feature::Brow => self.brows += 1,
            Feature::Bill => self.bill += 1,
        }
    }
}

fn panel_at(point: &[f32; 8], layout: &Layout) -> Option<usize> {
    if point[6] < 0.3 {
        return None;
    }
    let x = point[4] * layout.size[0] as f32;
    let y = point[5] * layout.size[1] as f32;
    layout.panels.iter().position(|&[a, b, w, h]| {
        x >= a as f32 && x < (a + w) as f32 && y >= b as f32 && y < (b + h) as f32
    })
}

pub fn track(options: &Options, world: &World, pack: &Pack, gpu: &Renderer) -> Result<()> {
    let mut flight = Flight::new(options, world, gpu.limit)?;
    let layout = options.layout()?;
    let survey = Survey::new(&gpu.device, pack, options.flock)?;
    let features: Vec<_> = pack
        .get("school.bin")?
        .as_chunks::<40>()
        .0
        .iter()
        .map(feature)
        .collect();
    let mut output = BufWriter::new(io::stdout().lock());
    for frame in 0..options.frame_count() {
        let request = flight.capture(options, frame, 0);
        let time = request.time;
        let scene = flight.scene(world, &request)?;
        let mut common = Block([0.; UNIFORM_BYTES / 4]);
        common.fill(&scene.common);
        let camera = if request.wall.is_some() {
            // The flock pass flies on the whole film. Keep the camera's
            // uFilm and uPixels for the final projection into the crop.
            common.fill(&json!({"uView": scene.common["uWorld"]}));
            &scene.common["uView"]
        } else {
            &scene.common["uWorld"]
        };
        let mut bands = vec![];
        let mut total = 0;
        let mut centres = 0;
        let mut panels = vec![0u32; layout.panels.len()];
        for band in &scene.flocks {
            let count = band["number"].as_u64().unwrap() as u32;
            let instances = if band["uWind"][1] == STEERING_KIND {
                flight.instances()
            } else {
                &[]
            };
            let records = survey.read(gpu, &common.with(band), count, instances)?;
            let mut inside = 0;
            let mut gaze = (band["uWind"][1].as_u64() == Some(8))
                .then(|| vec![Face::default(); layout.panels.len()]);
            let mut face = Face::default();
            for (id, point) in records.iter().enumerate() {
                ensure!(point.iter().all(|f| f.is_finite()), "non-finite trajectory");
                let panel = panel_at(point, &layout);
                if let Some(index) = panel {
                    inside += 1;
                    panels[index] += 1;
                }
                if let Some(views) = &mut gaze
                    && let Some(part) = features[id]
                {
                    face.count(part);
                    if let Some(index) = panel {
                        views[index].count(part);
                    }
                }
            }
            centres += inside;
            total += count;
            let traces = records
                .iter()
                .enumerate()
                .step_by(records.len().div_ceil(12))
                .map(|(id, p)| json!([id, p[0], p[1], p[2], p[4], p[5], p[7]]))
                .collect::<Vec<_>>();
            let mut summary = json!({"seed":band["uSeed"],"kind":band["uWind"][1],"shape":band["uShape"][0],
                "count":count,"centres":inside,"samples":traces});
            if !instances.is_empty() {
                // The steering shader shares this multiplier with the shadow
                // pass. Count the entire bank, before projection and occlusion.
                let hidden = records.iter().filter(|p| p[3] == 0.).count();
                let full = records.iter().filter(|p| p[3] == 1.).count();
                summary["visibility"] = json!({
                    "hidden": hidden, "full": full, "partial": records.len() - hidden - full
                });
            }
            if let Some(views) = gaze {
                summary["gaze"] = json!({
                    "world":camera, "total":face, "views":views,
                    "articulated":band["uFlockView"][0].as_u64().unwrap_or_default()
                });
            }
            bands.push(summary);
        }
        let line = json!({"frame":frame,"time":time,"paths":total,"centres":centres,"views":panels,"bands":bands});
        writeln!(output, "{line}")?;
    }
    output.flush()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn eyes_brows_and_both_mandibles_are_counted_separately_from_the_ruff() {
        let mut face = Face::default();
        for (side, tone) in [
            (-1i16, 0.61),
            (1, 0.79),
            (1, -0.27),
            (1, 0.29),
            (-1, 0.5),
            (1, 0.21),
        ] {
            let mut bird = [0; 40];
            bird[34..36].copy_from_slice(&side.to_le_bytes());
            bird[38..40].copy_from_slice(&((tone * 32000.) as i16).to_le_bytes());
            if let Some(part) = feature(&bird) {
                face.count(part);
            }
        }
        assert_eq!(face.eyes, [1, 1]);
        assert_eq!(face.brows, 1);
        assert_eq!(face.bill, 2);
    }

    #[test]
    fn a_gap_and_the_space_above_the_lower_screen_have_no_panel() {
        let layout = Layout::new([64, 64], vec![[0, 32, 32, 32], [36, 0, 28, 64]]).unwrap();
        let at = |x: f32, y: f32, z| panel_at(&[0., 0., 0., 0., x / 64., y / 64., z, 0.], &layout);
        assert_eq!(at(0., 32., 1.), Some(0));
        assert_eq!(at(16., 31., 1.), None);
        assert_eq!(at(32., 42., 1.), None);
        assert_eq!(at(36., 0., 1.), Some(1));
        assert_eq!(at(36., 0., -1.), None);
        assert_eq!(at(64., 0., 1.), None);
    }
}
