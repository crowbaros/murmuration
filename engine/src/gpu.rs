use crate::{
    frame::{Pipeline, Plan, SHADERS, UNIFORM_BYTES},
    image::{self, Target},
    mesh,
    pack::{LoadCheck, Pack},
    pipeline::{self, PreviewCache, Program},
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
const MAX_DRAWS: usize = 2048;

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
        pack: &Pack,
        seasonal: bool,
        check: &LoadCheck<'_>,
        preview: Option<&mut PreviewCache>,
        select: impl FnOnce(u32) -> Result<Vec<Pipeline>>,
    ) -> Result<Self> {
        check()?;
        let adapter = pollster::block_on(instance.request_adapter(&w::RequestAdapterOptions {
            power_preference: w::PowerPreference::HighPerformance,
            ..Default::default()
        }))
        .context("no compatible Vulkan adapter")?;
        check()?;
        let limit = adapter.limits().max_texture_dimension_2d.min(16384);
        ensure!(limit >= 8192, "this scene requires 8192-pixel textures");
        let keys = select(limit)?;
        let mut features = adapter.features() & w::Features::TIMESTAMP_QUERY;
        if preview.is_some() {
            features |= adapter.features() & w::Features::PIPELINE_CACHE;
        }
        let (device, queue) = pollster::block_on(adapter.request_device(&w::DeviceDescriptor {
            required_features: features,
            required_limits: w::Limits {
                max_texture_dimension_2d: limit,
                ..w::Limits::default()
            },
            ..Default::default()
        }))?;
        check()?;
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
        let mut programs = HashMap::new();
        for shader in SHADERS {
            check()?;
            programs.insert(
                shader.name,
                Program::new(&device, &uniform_layout, shader, seasonal),
            );
        }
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
        let cache = preview.as_ref().and_then(|data| data.restore(&device));
        // On a repeat view one compiler can usually finish while the
        // models upload. Save the extra workers for the first compilation.
        let compilers = if preview.as_ref().is_some_and(|data| data.populated()) {
            1
        } else {
            4
        };
        let (pictures, models, pipelines) = thread::scope(|scope| -> Result<_> {
            let device = &device;
            let programs = &programs;
            let cache = cache.as_ref();
            let workers = thread::available_parallelism()
                .map_or(1, |n| n.get().min(compilers))
                .min(keys.len());
            let mut jobs = vec![];
            for i in 0..workers {
                let batch = keys.iter().copied().skip(i).step_by(workers);
                jobs.push(scope.spawn(move || {
                    batch
                        .map(|key @ (name, mode, depth, samples)| {
                            check()?;
                            Ok((
                                key,
                                programs[name].pipeline(device, mode, depth, samples, cache),
                            ))
                        })
                        .collect::<Result<Vec<_>>>()
                }));
            }
            let pictures = image::load(device, &queue, pack, &down, check)?;
            check()?;
            let mut models = HashMap::new();
            for (name, items) in mesh::load(pack)? {
                check()?;
                let shapes = items
                    .into_iter()
                    .map(|m| Geometry::upload(device, &name, m))
                    .collect();
                models.insert(name, shapes);
            }
            queue.submit([]);
            device.poll(w::PollType::wait_indefinitely())?;
            let mut pipelines = HashMap::new();
            for job in jobs {
                pipelines.extend(job.join().unwrap()?);
            }
            Ok((pictures, models, pipelines))
        })?;
        if let (Some(preview), Some(cache)) = (preview, cache) {
            preview.update(&cache);
        }
        Ok(Self {
            device,
            queue,
            adapter,
            limit,
            programs,
            pipelines,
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
                let key = pass.pipeline(draw);
                self.pipelines.entry(key).or_insert_with(|| {
                    self.programs[draw.shader].pipeline(
                        &self.device,
                        draw.mode,
                        pass.depth,
                        pass.samples,
                        None,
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
        instances: &[u8],
        encoder: &mut w::CommandEncoder,
        timer: Option<&w::QuerySet>,
    ) -> Result<()> {
        if !instances.is_empty() {
            let model = self.models.entry("live".into()).or_insert_with(|| {
                let buffer = self.device.create_buffer(&w::BufferDescriptor {
                    label: Some("steering bank"),
                    size: instances.len() as u64,
                    usage: w::BufferUsages::VERTEX | w::BufferUsages::COPY_DST,
                    mapped_at_creation: false,
                });
                vec![Geometry {
                    buffers: vec![buffer],
                    indices: None,
                    vertices: 4,
                    instances: (instances.len() / mesh::SCHOOL_STRIDE) as u32,
                }]
            });
            let buffer = &model[0].buffers[0];
            ensure!(
                buffer.size() == instances.len() as u64,
                "steering bank changed size during playback"
            );
            self.queue.write_buffer(buffer, 0, instances);
        }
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
                render.set_pipeline(&self.pipelines[&pass.pipeline(draw)]);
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
        self.read_texture(&self.output(index).texture)
    }

    pub fn read_texture(&self, tex: &w::Texture) -> Result<Vec<u8>> {
        let row = tex.width() * 4;
        let pitch = row.next_multiple_of(w::COPY_BYTES_PER_ROW_ALIGNMENT);
        let size = u64::from(pitch) * u64::from(tex.height());
        ensure!(
            size <= self.device.limits().max_buffer_size,
            "picture exceeds the device readback limit"
        );
        let buffer = self.device.create_buffer(&w::BufferDescriptor {
            label: Some("readback"),
            size,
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
    use crate::{
        frame::{View, playback_pipelines},
        world::Scene,
    };
    use serde_json::json;
    use std::collections::HashSet;

    #[test]
    fn adaptive_playback_prepares_low_detail_before_the_first_drop() {
        let prepared = crate::frame::adaptive_pipelines(4);
        let expected: HashSet<_> = [4, 1].into_iter().flat_map(playback_pipelines).collect();
        assert_eq!(prepared.len(), expected.len());
        assert_eq!(prepared.into_iter().collect::<HashSet<_>>(), expected);
        assert_eq!(crate::frame::adaptive_pipelines(1), playback_pipelines(1));
    }

    #[test]
    fn playback_covers_reflections_and_every_foreground_pass() {
        let views = [
            View::native(0, [0, 0, 817, 1080]),
            View::native(1, [817, 0, 1103, 1080]),
        ];
        for samples in [1, 4] {
            let mut needed = HashSet::new();
            for strait in [0, 1] {
                let scene = Scene {
                    air_time: 0.,
                    bank: Default::default(),
                    cloud_step: 0,
                    unscaled_buffer: None,
                    framed: false,
                    common: json!({
                        "uPixels": [1920, 1080], "uFilm": [0, 0, 1920, 1080],
                        "uBuffer": [1920, 1080], "uMirrorPixels": [640, 360],
                        "uFocus": [0, strait], "uStrait": [0, 0, 0, strait],
                        "uFalls": [0, 0, 0, strait], "uSummit": [0, 0, 0, 1],
                        "uThermal": [0, 0, 1, 112],
                        "uBrush": [0.1, 1, 0, 0], "uShallows": [1, 0, 0, 0]
                    }),
                    flocks: vec![
                        json!({"number": 32000, "uFlow": [0,0,0,0], "uWind":[0,8,0,1], "uFlockView":[1000 * strait,0,1.77,1]}),
                        json!({"number": 75, "uFlow": [0, 0, 0, 3]}),
                    ],
                    cast: vec![json!({"uPassing": [3, 0.8]}), json!({"uPassing": [4, 1]})],
                    trees: Some(vec![json!({"type": 0})]),
                    lens: Some(json!({})),
                    vigil: Some(json!({})),
                };
                let plan = Plan::new(&scene, &views, samples, 8192).unwrap();
                let mut drawn = HashSet::new();
                for pass in &plan.passes {
                    for draw in &pass.draws {
                        drawn.insert((draw.shader, draw.mode, pass.depth, pass.samples));
                    }
                }
                let preview = plan.preview_pipelines(samples);
                assert_eq!(preview.len(), drawn.len());
                assert_eq!(preview.into_iter().collect::<HashSet<_>>(), drawn);
                needed.extend(drawn);
            }
            let ready = playback_pipelines(samples);
            assert_eq!(ready.len(), needed.len());
            assert_eq!(ready.into_iter().collect::<HashSet<_>>(), needed);
        }
    }
}
