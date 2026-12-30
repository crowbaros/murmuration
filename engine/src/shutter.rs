use crate::{frame::View, gpu::Renderer, image};
use wgpu as w;

const LIGHT: w::TextureFormat = w::TextureFormat::Rgba32Float;

pub fn offset(tap: u32, count: u32, degrees: f64, fps: u32) -> f64 {
    let midpoint = (f64::from(tap) + 0.5) / f64::from(count);
    (midpoint - 0.5) * degrees / (360. * f64::from(fps))
}

pub struct Shutter {
    group: w::BindGroupLayout,
    expose: w::RenderPipeline,
    develop: w::RenderPipeline,
    panels: Vec<[w::TextureView; 2]>,
}

impl Shutter {
    pub fn new(device: &w::Device, views: &[View]) -> Self {
        let group = device.create_bind_group_layout(&w::BindGroupLayoutDescriptor {
            label: Some("exposure"),
            entries: &[0, 1].map(|binding| w::BindGroupLayoutEntry {
                binding,
                visibility: w::ShaderStages::FRAGMENT,
                ty: w::BindingType::Texture {
                    sample_type: w::TextureSampleType::Float { filterable: false },
                    view_dimension: w::TextureViewDimension::D2,
                    multisampled: false,
                },
                count: None,
            }),
        });
        let layout = device.create_pipeline_layout(&w::PipelineLayoutDescriptor {
            label: Some("exposure"),
            bind_group_layouts: &[Some(&group)],
            immediate_size: 0,
        });
        let module = device.create_shader_module(w::include_wgsl!("shutter.wgsl"));
        let pipeline = |entry, format: w::TextureFormat| {
            device.create_render_pipeline(&w::RenderPipelineDescriptor {
                label: Some(entry),
                layout: Some(&layout),
                vertex: w::VertexState {
                    module: &module,
                    entry_point: Some("triangle"),
                    compilation_options: Default::default(),
                    buffers: &[],
                },
                primitive: Default::default(),
                depth_stencil: None,
                multisample: Default::default(),
                fragment: Some(w::FragmentState {
                    module: &module,
                    entry_point: Some(entry),
                    compilation_options: Default::default(),
                    targets: &[Some(format.into())],
                }),
                cache: None,
                multiview_mask: None,
            })
        };
        let panels = views
            .iter()
            .map(|view| {
                std::array::from_fn(|_| {
                    device
                        .create_texture(&w::TextureDescriptor {
                            label: Some("linear light"),
                            size: image::extent(view.size),
                            mip_level_count: 1,
                            sample_count: 1,
                            dimension: w::TextureDimension::D2,
                            format: LIGHT,
                            usage: w::TextureUsages::RENDER_ATTACHMENT
                                | w::TextureUsages::TEXTURE_BINDING,
                            texture_binding_view_dimension: None,
                            view_formats: &[],
                        })
                        .create_view(&Default::default())
                })
            })
            .collect();
        Self {
            group,
            expose: pipeline("expose", LIGHT),
            develop: pipeline("develop", image::FORMAT),
            panels,
        }
    }

    pub fn add(&self, renderer: &Renderer, cmd: &mut w::CommandEncoder, tap: u32, last: bool) {
        let mut draw = |pipeline: &w::RenderPipeline,
                        source: &w::TextureView,
                        previous: &w::TextureView,
                        target: &w::TextureView| {
            let bind = renderer.device.create_bind_group(&w::BindGroupDescriptor {
                label: Some("exposure"),
                layout: &self.group,
                entries: &[(0, source), (1, previous)].map(|(binding, view)| w::BindGroupEntry {
                    binding,
                    resource: w::BindingResource::TextureView(view),
                }),
            });
            let mut pass = cmd.begin_render_pass(&w::RenderPassDescriptor {
                label: Some("exposure"),
                color_attachments: &[Some(w::RenderPassColorAttachment {
                    view: target,
                    depth_slice: None,
                    resolve_target: None,
                    ops: w::Operations {
                        load: w::LoadOp::Clear(w::Color::TRANSPARENT),
                        store: w::StoreOp::Store,
                    },
                })],
                ..Default::default()
            });
            pass.set_pipeline(pipeline);
            pass.set_bind_group(0, &bind, &[]);
            pass.draw(0..3, tap..tap + 1);
        };
        let current = tap as usize % 2;
        for (i, buffers) in self.panels.iter().enumerate() {
            let output = &renderer.output(i).view;
            let light = &buffers[current];
            draw(&self.expose, output, &buffers[1 - current], light);
            if last {
                draw(&self.develop, light, light, output);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_exposure_is_centred_on_the_selected_world_instant() {
        for count in 1..=256 {
            for fps in [1, 24, 60, 360] {
                for angle in [54., 84., 168., 360.] {
                    let seconds = angle / (360. * f64::from(fps));
                    let width = seconds / f64::from(count);
                    for i in 0..count {
                        let t = offset(i, count, angle, fps);
                        let opposite = offset(count - i - 1, count, angle, fps);
                        assert!(t.abs() < seconds * 0.5);
                        assert!((t + opposite).abs() < 1e-15);
                        assert!((t + seconds * 0.5 - (f64::from(i) + 0.5) * width).abs() < 1e-15);
                    }
                }
            }
        }
        assert_eq!(offset(0, 1, 168., 60), 0.);
    }
}
