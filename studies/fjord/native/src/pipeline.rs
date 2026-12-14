use crate::{
    frame::{Mode, Shader, UNIFORM_BYTES},
    image::{DEPTH, FORMAT},
    mesh,
};
use wgpu as w;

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

pub struct Program {
    pub shader: &'static Shader,
    pub textures: w::BindGroupLayout,
    layout: w::PipelineLayout,
    vertex: w::ShaderModule,
    fragment: w::ShaderModule,
}

impl Program {
    pub fn new(device: &w::Device, uniforms: &w::BindGroupLayout, shader: &'static Shader) -> Self {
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
                source: w::util::make_spirv(bytes),
            })
        };
        Self {
            shader,
            textures,
            layout,
            vertex: module(shader.vertex),
            fragment: module(shader.fragment),
        }
    }

    pub fn pipeline(
        &self,
        device: &w::Device,
        mode: Mode,
        depth: bool,
        samples: u32,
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
            cache: None,
            multiview_mask: None,
        })
    }
}
