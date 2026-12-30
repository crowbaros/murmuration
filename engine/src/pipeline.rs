use crate::{
    frame::{Mode, Shader, UNIFORM_BYTES},
    image::{DEPTH, FORMAT},
    mesh,
};
use wgpu::{self as w, naga};

fn shader_source(bytes: &'static [u8], centroids: &[u32]) -> w::ShaderSource<'static> {
    if centroids.is_empty() {
        return w::util::make_spirv(bytes);
    }
    let options = naga::front::spv::Options {
        adjust_coordinate_space: false,
        strict_capabilities: true,
        block_ctx_dump_prefix: None,
    };
    let mut module =
        naga::front::spv::parse_u8_slice(bytes, &options).expect("compiled Fjord shader");
    let restore_centroid = |binding: &mut Option<naga::Binding>| {
        if let Some(naga::Binding::Location {
            location, sampling, ..
        }) = binding
            && centroids.contains(location)
        {
            *sampling = Some(naga::Sampling::Centroid);
        }
    };
    for entry in &mut module.entry_points {
        match entry.stage {
            naga::ShaderStage::Fragment => {
                for input in &mut entry.function.arguments {
                    restore_centroid(&mut input.binding);
                }
            }
            naga::ShaderStage::Vertex => {
                let result = entry.function.result.as_ref().expect("vertex position");
                let mut ty = module.types[result.ty].clone();
                if let naga::TypeInner::Struct { members, .. } = &mut ty.inner {
                    for output in members {
                        restore_centroid(&mut output.binding);
                    }
                    if ty != module.types[result.ty] {
                        module.types.replace(result.ty, ty);
                    }
                }
            }
            _ => unreachable!("render stages only"),
        }
    }
    w::ShaderSource::Naga(std::borrow::Cow::Owned(module))
}

pub fn uniform_layout(device: &w::Device) -> w::BindGroupLayout {
    device.create_bind_group_layout(&w::BindGroupLayoutDescriptor {
        label: Some("frame"),
        entries: &[w::BindGroupLayoutEntry {
            binding: 0,
            visibility: w::ShaderStages::VERTEX_FRAGMENT,
            ty: w::BindingType::Buffer {
                ty: w::BufferBindingType::Uniform,
                has_dynamic_offset: true,
                min_binding_size: w::BufferSize::new(UNIFORM_BYTES as u64),
            },
            count: None,
        }],
    })
}

/// Only opaque driver data can survive between views. Never accept bytes
/// from the pack, a scene file or the control pipe.
#[derive(Default)]
pub struct PreviewCache(Option<Vec<u8>>);

impl PreviewCache {
    pub fn populated(&self) -> bool {
        self.0.is_some()
    }

    pub fn restore(&self, device: &w::Device) -> Option<w::PipelineCache> {
        if !device.features().contains(w::Features::PIPELINE_CACHE) {
            return None;
        }
        // SAFETY: the only writer below stores an unmodified get_data result
        // from this process. wgpu can discard it if the adapter changed.
        Some(unsafe {
            device.create_pipeline_cache(&w::PipelineCacheDescriptor {
                label: None,
                data: self.0.as_deref(),
                fallback: true,
            })
        })
    }

    pub fn update(&mut self, cache: &w::PipelineCache) {
        self.0 = cache
            .get_data()
            .filter(|bytes| !bytes.is_empty() && bytes.capacity() <= 16 * 1024 * 1024);
    }
}

pub struct Program {
    pub shader: &'static Shader,
    pub textures: w::BindGroupLayout,
    layout: w::PipelineLayout,
    vertex: w::ShaderModule,
    fragment: w::ShaderModule,
}

impl Program {
    pub fn new(
        device: &w::Device,
        uniforms: &w::BindGroupLayout,
        shader: &'static Shader,
        seasonal: bool,
    ) -> Self {
        let label = Some(shader.name);
        let entries = shader
            .bindings
            .iter()
            .map(|&(binding, name)| w::BindGroupLayoutEntry {
                binding,
                visibility: w::ShaderStages::VERTEX_FRAGMENT,
                count: None,
                ty: if binding < 3 {
                    w::BindingType::Sampler(w::SamplerBindingType::Filtering)
                } else {
                    w::BindingType::Texture {
                        sample_type: w::TextureSampleType::Float { filterable: true },
                        view_dimension: if name == "uWeather" {
                            w::TextureViewDimension::D3
                        } else {
                            w::TextureViewDimension::D2
                        },
                        multisampled: false,
                    }
                },
            })
            .collect::<Vec<_>>();
        let textures = device.create_bind_group_layout(&w::BindGroupLayoutDescriptor {
            label,
            entries: &entries,
        });
        let layout = device.create_pipeline_layout(&w::PipelineLayoutDescriptor {
            label,
            bind_group_layouts: &[Some(uniforms), Some(&textures)],
            immediate_size: 0,
        });
        let module = |bytes| {
            device.create_shader_module(w::ShaderModuleDescriptor {
                label,
                source: shader_source(bytes, shader.centroids),
            })
        };
        Self {
            shader,
            textures,
            layout,
            vertex: module(shader.vertex),
            fragment: module(if seasonal {
                shader.seasonal.unwrap_or(shader.fragment)
            } else {
                shader.fragment
            }),
        }
    }

    pub fn pipeline(
        &self,
        device: &w::Device,
        mode: Mode,
        depth: bool,
        samples: u32,
        cache: Option<&w::PipelineCache>,
    ) -> w::RenderPipeline {
        let name = self.shader.name;
        let strip = matches!(name, "birds" | "shadow" | "canopy" | "torrent" | "spray");
        let blend = match mode {
            Mode::Over | Mode::Transparent | Mode::Flat => {
                Some(w::BlendState::PREMULTIPLIED_ALPHA_BLENDING)
            }
            Mode::Shadow => {
                let overlay = w::BlendComponent {
                    src_factor: w::BlendFactor::One,
                    dst_factor: w::BlendFactor::OneMinusSrc,
                    operation: w::BlendOperation::Add,
                };
                Some(w::BlendState {
                    color: overlay,
                    alpha: overlay,
                })
            }
            Mode::Torrent => Some(w::BlendState {
                color: w::BlendState::ALPHA_BLENDING.color,
                alpha: w::BlendComponent {
                    src_factor: w::BlendFactor::Zero,
                    dst_factor: w::BlendFactor::One,
                    operation: w::BlendOperation::Add,
                },
            }),
            _ => None,
        };
        let test = !matches!(mode, Mode::Screen);
        let stencil = depth.then_some(w::DepthStencilState {
            format: DEPTH,
            depth_write_enabled: Some(test && !matches!(mode, Mode::Transparent | Mode::Torrent)),
            depth_compare: Some(if test {
                w::CompareFunction::LessEqual
            } else {
                w::CompareFunction::Always
            }),
            stencil: Default::default(),
            bias: Default::default(),
        });
        let buffers = mesh::layout(name).into_iter().map(Some).collect::<Vec<_>>();
        device.create_render_pipeline(&w::RenderPipelineDescriptor {
            label: Some(name),
            layout: Some(&self.layout),
            vertex: w::VertexState {
                module: &self.vertex,
                entry_point: Some("main"),
                buffers: &buffers,
                compilation_options: Default::default(),
            },
            primitive: w::PrimitiveState {
                topology: if strip {
                    w::PrimitiveTopology::TriangleStrip
                } else {
                    w::PrimitiveTopology::TriangleList
                },
                ..Default::default()
            },
            depth_stencil: stencil,
            multisample: w::MultisampleState {
                count: samples,
                ..Default::default()
            },
            fragment: Some(w::FragmentState {
                module: &self.fragment,
                entry_point: Some("main"),
                targets: &[Some(w::ColorTargetState {
                    format: FORMAT,
                    blend,
                    write_mask: if mode == Mode::Depth {
                        w::ColorWrites::empty()
                    } else {
                        w::ColorWrites::ALL
                    },
                })],
                compilation_options: Default::default(),
            }),
            cache,
            multiview_mask: None,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::frame::SHADERS;
    use naga::{Binding, Interpolation, Sampling, TypeInner};

    #[test]
    fn feather_and_rock_inputs_take_their_values_inside_the_primitive() {
        for (name, count) in [("flight", 7), ("rest", 7), ("divide", 4)] {
            let shader = SHADERS.iter().find(|s| s.name == name).unwrap();
            for bytes in [shader.vertex, shader.fragment] {
                let w::ShaderSource::Naga(module) = shader_source(bytes, shader.centroids) else {
                    panic!("missing centroid inputs for {name}")
                };
                let entry = &module.entry_points[0];
                let function = &entry.function;
                let bindings: Vec<_> = if entry.stage == naga::ShaderStage::Vertex {
                    let result = function.result.as_ref().unwrap();
                    let TypeInner::Struct { members, .. } = &module.types[result.ty].inner else {
                        panic!("missing outputs")
                    };
                    members.iter().filter_map(|v| v.binding.as_ref()).collect()
                } else {
                    function
                        .arguments
                        .iter()
                        .filter_map(|v| v.binding.as_ref())
                        .collect()
                };
                let mut covered = 0;
                for binding in bindings {
                    if let Binding::Location {
                        interpolation,
                        sampling,
                        ..
                    } = binding
                    {
                        if *interpolation == Some(Interpolation::Flat) {
                            assert_eq!(*sampling, None);
                        } else {
                            assert_eq!(
                                *sampling,
                                Some(Sampling::Centroid),
                                "{name} {:?}",
                                entry.stage
                            );
                            covered += 1;
                        }
                    }
                }
                assert_eq!(covered, count, "{name} {:?}", entry.stage);
            }
        }
    }
}
