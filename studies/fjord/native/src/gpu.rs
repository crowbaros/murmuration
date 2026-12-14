use crate::{
    frame::{Mode, Plan, SHADERS, UNIFORM_BYTES},
    image::{self, Target},
    mesh,
    pack::Pack,
    pipeline::{self, Program},
};
use anyhow::{Context, Result, ensure};
use std::{collections::HashMap, sync::mpsc, thread};
use wgpu::{self as w, util::DeviceExt};

struct Geometry {
    buffers: Vec<w::Buffer>,
    indices: Option<(w::Buffer, w::IndexFormat)>,
    vertices: u32,
    instances: u32,
}

impl Geometry {
    fn upload(device: &w::Device, name: &str, data: mesh::Mesh) -> Self {
        let buffer = |usage, contents| {
            device.create_buffer_init(&w::util::BufferInitDescriptor {
                label: Some(name),
                usage,
                contents,
            })
        };
        let buffers = data
            .streams
            .iter()
            .map(|bytes| buffer(w::BufferUsages::VERTEX, bytes))
            .collect();
        let indices = (!data.indices.is_empty()).then(|| {
            (
                buffer(w::BufferUsages::INDEX, &data.indices),
                if data.short {
                    w::IndexFormat::Uint16
                } else {
                    w::IndexFormat::Uint32
                },
            )
        });
        Self {
            buffers,
            indices,
            vertices: data.vertices,
            instances: data.instances,
        }
    }

    fn draw(&self, pass: &mut w::RenderPass<'_>, count: Option<u32>) {
        let instances = 0..count.unwrap_or(self.instances);
        for (i, buffer) in self.buffers.iter().enumerate() {
            pass.set_vertex_buffer(i as u32, buffer.slice(..));
        }
        if let Some((indices, kind)) = &self.indices {
            pass.set_index_buffer(indices.slice(..), *kind);
            pass.draw_indexed(0..self.vertices, 0, instances);
        } else {
            pass.draw(0..self.vertices, instances);
        }
    }
}

type Key = (&'static str, Option<usize>);
type Pipeline = (&'static str, Mode, bool, u32);
const MAX_DRAWS: usize = 2048;

fn playback_pipelines(samples: u32) -> Vec<Pipeline> {
    let mut variants = vec![
        ("coast", Mode::Screen, true, samples),
        ("scouts", Mode::Over, true, samples),
        ("birds", Mode::Flat, false, 1),
        ("shadow", Mode::Shadow, false, 1),
        ("flight", Mode::Over, true, samples),
        ("flight", Mode::Depth, true, samples),
        ("flight", Mode::Screen, true, 1),
        ("flight", Mode::Solid, true, 1),
        ("nimbus", Mode::Screen, false, 1),
        ("stratus", Mode::Screen, false, 1),
        ("divide", Mode::Solid, true, 1),
        ("bank", Mode::Solid, true, 1),
        ("pines", Mode::Solid, true, 1),
        ("torrent", Mode::Torrent, true, 1),
        ("reef", Mode::Screen, true, 1),
        ("bank", Mode::Over, true, samples),
        ("pines", Mode::Over, true, samples),
        ("reef", Mode::Over, true, samples),
        ("rest", Mode::Over, true, samples),
        ("spray", Mode::Over, true, samples),
        ("canopy", Mode::Over, true, samples),
        ("canopy", Mode::Transparent, true, samples),
        ("focus", Mode::Screen, true, samples),
    ];
    if samples != 1 {
        variants.extend([
            ("coast", Mode::Screen, true, 1),
            ("scouts", Mode::Over, true, 1),
            ("bank", Mode::Over, true, 1),
            ("pines", Mode::Over, true, 1),
        ]);
    }
    variants
}

pub struct Renderer {
    pub device: w::Device,
    pub queue: w::Queue,
    pub adapter: w::Adapter,
    pub limit: u32,
    programs: HashMap<&'static str, Program>,
    pipelines: HashMap<Pipeline, w::RenderPipeline>,
    pictures: HashMap<&'static str, w::TextureView>,
    models: HashMap<String, Vec<Geometry>>,
    targets: HashMap<Key, Target>,
    filters: [w::Sampler; 2],
    down: image::Downsample,
    stride: usize,
    uniforms: w::Buffer,
    group: w::BindGroup,
    data: Vec<u8>,
}

impl Renderer {
    pub fn new(
        instance: &w::Instance,
        surface: Option<&w::Surface<'_>>,
        pack: &Pack,
    ) -> Result<Self> {
        let adapter = pollster::block_on(instance.request_adapter(&w::RequestAdapterOptions {
            compatible_surface: surface,
            power_preference: w::PowerPreference::HighPerformance,
            ..Default::default()
        }))
        .context("no compatible Vulkan adapter")?;
        let limit = adapter.limits().max_texture_dimension_2d.min(16384);
        ensure!(limit >= 8192, "this scene requires 8192-pixel textures");
        let features = adapter.features() & w::Features::TIMESTAMP_QUERY;
        let (device, queue) = pollster::block_on(adapter.request_device(&w::DeviceDescriptor {
            required_features: features,
            required_limits: w::Limits {
                max_texture_dimension_2d: limit,
                ..w::Limits::default()
            },
            ..Default::default()
        }))?;
        let uniform_layout = pipeline::uniform_layout(&device);
        let stride = UNIFORM_BYTES
            .next_multiple_of(device.limits().min_uniform_buffer_offset_alignment as usize);
        let uniforms = device.create_buffer(&w::BufferDescriptor {
            label: Some("flight parameters"),
            size: (stride * MAX_DRAWS) as u64,
            usage: w::BufferUsages::UNIFORM | w::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let group = device.create_bind_group(&w::BindGroupDescriptor {
            label: Some("flight"),
            layout: &uniform_layout,
            entries: &[w::BindGroupEntry {
                binding: 0,
                resource: w::BindingResource::Buffer(w::BufferBinding {
                    buffer: &uniforms,
                    offset: 0,
                    size: w::BufferSize::new(UNIFORM_BYTES as u64),
                }),
            }],
        });
        let programs = SHADERS
            .iter()
            .map(|shader| (shader.name, Program::new(&device, &uniform_layout, shader)))
            .collect();
        let filters = [w::AddressMode::ClampToEdge, w::AddressMode::Repeat].map(|mode| {
            device.create_sampler(&w::SamplerDescriptor {
                address_mode_u: mode,
                address_mode_v: mode,
                address_mode_w: mode,
                mag_filter: w::FilterMode::Linear,
                min_filter: w::FilterMode::Linear,
                mipmap_filter: w::MipmapFilterMode::Linear,
                ..Default::default()
            })
        });
        let down = image::Downsample::new(&device, image::FORMAT, "reduce");
        let pictures = image::load(&device, &queue, pack, &down)?;
        let models = mesh::load(pack)?
            .into_iter()
            .map(|(name, items)| {
                let shapes = items
                    .into_iter()
                    .map(|m| Geometry::upload(&device, &name, m))
                    .collect();
                (name, shapes)
            })
            .collect();
        queue.submit([]);
        device.poll(w::PollType::wait_indefinitely())?;
        Ok(Self {
            device,
            queue,
            adapter,
            limit,
            programs,
            pipelines: HashMap::new(),
            pictures,
            models,
            targets: HashMap::new(),
            filters,
            down,
            stride,
            uniforms,
            group,
            data: vec![],
        })
    }

    pub fn warm_up(&mut self, samples: u32) {
        let device = &self.device;
        let programs = &self.programs;
        let keys = playback_pipelines(samples);
        let workers = thread::available_parallelism().map_or(1, |n| n.get().min(4));
        thread::scope(|scope| {
            let mut jobs = vec![];
            for i in 0..workers {
                let batch = keys.iter().copied().skip(i).step_by(workers);
                jobs.push(scope.spawn(move || {
                    batch
                        .map(|key @ (name, mode, depth, samples)| {
                            (key, programs[name].pipeline(device, mode, depth, samples))
                        })
                        .collect::<Vec<_>>()
                }));
            }
            for job in jobs {
                self.pipelines.extend(job.join().unwrap());
            }
        });
    }

    pub fn pipeline_count(&self) -> usize {
        self.pipelines.len()
    }

    pub fn clear_views(&mut self) {
        self.targets.clear();
    }

    fn textures(&self, name: &str, panel: Option<usize>) -> w::BindGroup {
        let program = &self.programs[name];
        let entries = program
            .shader
            .bindings
            .iter()
            .map(|&(binding, key)| {
                let resource = match key {
                    "clamp" => w::BindingResource::Sampler(&self.filters[0]),
                    "repeat" => w::BindingResource::Sampler(&self.filters[1]),
                    _ => {
                        let view = self
                            .targets
                            .get(&(key, panel))
                            .or_else(|| self.targets.get(&(key, None)))
                            .map(|t| &t.view)
                            .unwrap_or_else(|| &self.pictures[key]);
                        w::BindingResource::TextureView(view)
                    }
                };
                w::BindGroupEntry { binding, resource }
            })
            .collect::<Vec<_>>();
        self.device.create_bind_group(&w::BindGroupDescriptor {
            label: Some(name),
            layout: &program.textures,
            entries: &entries,
        })
    }

    fn prepare(&mut self, plan: &Plan) -> Result<()> {
        ensure!(plan.draws <= MAX_DRAWS, "frame exceeds draw budget");
        self.data.resize(plan.draws * self.stride, 0);
        self.targets.retain(|&key, _| {
            key.1.is_some() && !plan.passes.iter().any(|p| p.panel == key.1)
                || plan.passes.iter().any(|p| key == (p.name, p.panel))
        });
        let mut offset = 0;
        for pass in &plan.passes {
            let key = (pass.name, pass.panel);
            ensure!(
                pass.size.iter().all(|&s| s > 0 && s <= self.limit),
                "unsupported size for {}",
                pass.name
            );
            if !self.targets.get(&key).is_some_and(|t| t.matches(pass)) {
                self.targets.insert(key, Target::new(&self.device, pass));
            }
            for draw in &pass.draws {
                let key = (draw.shader, draw.mode, pass.depth, pass.samples);
                self.pipelines.entry(key).or_insert_with(|| {
                    self.programs[draw.shader].pipeline(
                        &self.device,
                        draw.mode,
                        pass.depth,
                        pass.samples,
                    )
                });
                self.data[offset..offset + UNIFORM_BYTES]
                    .copy_from_slice(bytemuck::cast_slice(&draw.block.0));
                offset += self.stride;
            }
        }
        self.queue.write_buffer(&self.uniforms, 0, &self.data);
        Ok(())
    }

    pub fn encode(
        &mut self,
        plan: &Plan,
        encoder: &mut w::CommandEncoder,
        timer: Option<&w::QuerySet>,
    ) -> Result<()> {
        self.prepare(plan)?;
        let mut offset = 0;
        for (i, pass) in plan.passes.iter().enumerate() {
            let target = &self.targets[&(pass.name, pass.panel)];
            let first = i == 0;
            let last = i + 1 == plan.passes.len();
            let timestamp_writes =
                timer
                    .filter(|_| first || last)
                    .map(|query_set| w::RenderPassTimestampWrites {
                        query_set,
                        beginning_of_pass_write_index: first.then_some(0),
                        end_of_pass_write_index: last.then_some(1),
                    });
            let mut render = encoder.begin_render_pass(&w::RenderPassDescriptor {
                label: Some(pass.name),
                color_attachments: &[Some(target.colour())],
                depth_stencil_attachment: target.depth(),
                timestamp_writes,
                ..Default::default()
            });
            let mut bound = None;
            for draw in &pass.draws {
                let key = (draw.shader, draw.mode, pass.depth, pass.samples);
                render.set_pipeline(&self.pipelines[&key]);
                render.set_bind_group(0, &self.group, &[offset]);
                if bound != Some(draw.shader) {
                    let textures = self.textures(draw.shader, pass.panel);
                    render.set_bind_group(1, &textures, &[]);
                    bound = Some(draw.shader);
                }
                for shape in self
                    .models
                    .get(draw.mesh.as_ref())
                    .context("missing mesh")?
                {
                    shape.draw(&mut render, draw.count);
                }
                offset += self.stride as u32;
            }
            drop(render);
            target.mipmaps(&self.device, encoder, &self.down);
        }
        Ok(())
    }

    pub fn output(&self, index: usize) -> &Target {
        &self.targets[&("output", Some(index))]
    }

    pub fn read(&self, index: usize) -> Result<Vec<u8>> {
        let tex = &self.output(index).texture;
        let row = tex.width() * 4;
        let pitch = row.next_multiple_of(w::COPY_BYTES_PER_ROW_ALIGNMENT);
        let buffer = self.device.create_buffer(&w::BufferDescriptor {
            label: Some("readback"),
            size: u64::from(pitch) * u64::from(tex.height()),
            usage: w::BufferUsages::MAP_READ | w::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let mut cmd = self.device.create_command_encoder(&Default::default());
        cmd.copy_texture_to_buffer(
            tex.as_image_copy(),
            w::TexelCopyBufferInfo {
                buffer: &buffer,
                layout: w::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(pitch),
                    rows_per_image: None,
                },
            },
            tex.size(),
        );
        self.queue.submit([cmd.finish()]);
        let (send, recv) = mpsc::channel();
        buffer.slice(..).map_async(w::MapMode::Read, move |result| {
            let _ = send.send(result);
        });
        self.device.poll(w::PollType::wait_indefinitely())?;
        recv.recv()??;
        let view = buffer.slice(..).get_mapped_range()?;
        let mut out = Vec::with_capacity((row * tex.height()) as usize);
        for line in view.chunks_exact(pitch as usize).rev() {
            out.extend_from_slice(&line[..row as usize]);
        }
        Ok(out)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{frame::View, world::Scene};
    use serde_json::json;
    use std::collections::HashSet;

    #[test]
    fn playback_covers_reflections_and_every_foreground_pass() {
        let view = View::native(0, [0, 0, 1920, 1080]);
        for samples in [1, 4] {
            let mut needed = HashSet::new();
            for strait in [0, 1] {
                let scene = Scene {
                    cloud_step: 0,
                    common: json!({
                        "uPixels": [1920, 1080], "uFilm": [0, 0, 1920, 1080],
                        "uBuffer": [1920, 1080], "uMirrorPixels": [640, 360],
                        "uFocus": [0, strait], "uStrait": [0, 0, 0, strait],
                        "uFalls": [0, 0, 0, strait], "uSummit": [0, 0, 0, 1],
                        "uBrush": [0.1, 1, 0, 0], "uShallows": [1, 0, 0, 0]
                    }),
                    flocks: vec![
                        json!({"number": 32000, "uFlow": [0, 0, 0, 0]}),
                        json!({"number": 75, "uFlow": [0, 0, 0, 3]}),
                    ],
                    cast: vec![json!({"uPassing": [3, 0.8]}), json!({"uPassing": [4, 1]})],
                    trees: Some(vec![json!({"type": 0})]),
                    lens: Some(json!({})),
                    vigil: Some(json!({})),
                };
                let plan = Plan::new(&scene, &[view], samples, 8192).unwrap();
                for pass in plan.passes {
                    for draw in pass.draws {
                        needed.insert((draw.shader, draw.mode, pass.depth, pass.samples));
                    }
                }
            }
            let ready = playback_pipelines(samples);
            assert_eq!(ready.len(), needed.len());
            assert_eq!(ready.into_iter().collect::<HashSet<_>>(), needed);
        }
    }
}
