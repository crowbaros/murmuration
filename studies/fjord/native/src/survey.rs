use crate::{
    flight::Flight,
    frame::{Block, UNIFORM_BYTES},
    gpu::Renderer,
    mesh,
    options::Options,
    pack::Pack,
    world::{Shot, World},
};
use anyhow::{Result, ensure};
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
}

impl Survey {
    fn new(device: &w::Device, pack: &Pack) -> Result<Self> {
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
        let paths = bind(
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
        );
        Ok(Self {
            params,
            result,
            download,
            pipeline,
            groups: [group, paths],
        })
    }

    fn read(&self, gpu: &Renderer, data: &Block, count: u32) -> Result<Vec<[f32; 8]>> {
        ensure!((1..=38170).contains(&count), "invalid survey size");
        gpu.queue
            .write_buffer(&self.params, 0, bytemuck::cast_slice(&data.0));
        let mut encoder = gpu.device.create_command_encoder(&Default::default());
        {
            let mut pass = encoder.begin_compute_pass(&Default::default());
            pass.set_pipeline(&self.pipeline);
            for (index, group) in self.groups.iter().enumerate() {
                pass.set_bind_group(index as u32, group, &[]);
            }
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

pub fn track(options: &Options, world: &World, pack: &Pack, gpu: &Renderer) -> Result<()> {
    let flight = Flight::new(options, world, gpu.limit)?;
    let layout = options.layout()?;
    let survey = Survey::new(&gpu.device, pack)?;
    let mut output = BufWriter::new(io::stdout().lock());
    for frame in 0..options.frames {
        let time = flight.time(frame as f64 / options.fps as f64);
        let scene = world.scene(&Shot {
            time,
            ..flight.shot.clone()
        })?;
        let mut common = Block([0.; UNIFORM_BYTES / 4]);
        common.fill(&scene.common);
        let mut bands = vec![];
        let mut total = 0;
        let mut centres = 0;
        let mut panels = vec![0u32; layout.panels.len()];
        for band in &scene.flocks {
            let count = band["number"].as_u64().unwrap() as u32;
            let records = survey.read(gpu, &common.with(band), count)?;
            let mut inside = 0;
            for point in &records {
                ensure!(point.iter().all(|f| f.is_finite()), "non-finite trajectory");
                if point[6] < 0.3 {
                    continue;
                }
                let x = point[4] * layout.size[0] as f32;
                let y = point[5] * layout.size[1] as f32;
                for (panel, &[a, b, w, h]) in layout.panels.iter().enumerate() {
                    if x >= a as f32 && x < (a + w) as f32 && y >= b as f32 && y < (b + h) as f32 {
                        inside += 1;
                        panels[panel] += 1;
                        break;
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
            bands.push(
                json!({"seed":band["uSeed"],"kind":band["uWind"][1],"shape":band["uShape"][0],
                "count":count,"centres":inside,"samples":traces}),
            );
        }
        let line = json!({"frame":frame,"time":time,"paths":total,"centres":centres,"views":panels,"bands":bands});
        writeln!(output, "{line}")?;
    }
    output.flush()?;
    Ok(())
}
