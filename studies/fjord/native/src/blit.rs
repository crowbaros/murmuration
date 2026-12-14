use wgpu as w;

pub struct Blit {
    pipeline: w::RenderPipeline,
    sampler: w::Sampler,
    group: w::BindGroupLayout,
}

impl Blit {
    pub fn new(device: &w::Device, format: w::TextureFormat, entry: &str) -> Self {
        let module = device.create_shader_module(w::include_wgsl!("blit.wgsl"));
        let pipeline = device.create_render_pipeline(&w::RenderPipelineDescriptor {
            label: Some(entry),
            layout: None,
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
        });
        let group = pipeline.get_bind_group_layout(0);
        let sampler = device.create_sampler(&w::SamplerDescriptor {
            mag_filter: w::FilterMode::Linear,
            min_filter: w::FilterMode::Linear,
            ..Default::default()
        });
        Self {
            pipeline,
            sampler,
            group,
        }
    }

    pub fn copy(
        &self,
        device: &w::Device,
        encoder: &mut w::CommandEncoder,
        src: &w::TextureView,
        dst: &w::TextureView,
    ) {
        let group = device.create_bind_group(&w::BindGroupDescriptor {
            label: Some("copy"),
            layout: &self.group,
            entries: &[
                w::BindGroupEntry {
                    binding: 0,
                    resource: w::BindingResource::TextureView(src),
                },
                w::BindGroupEntry {
                    binding: 1,
                    resource: w::BindingResource::Sampler(&self.sampler),
                },
            ],
        });
        let mut pass = encoder.begin_render_pass(&w::RenderPassDescriptor {
            label: Some("copy"),
            color_attachments: &[Some(w::RenderPassColorAttachment {
                view: dst,
                depth_slice: None,
                resolve_target: None,
                ops: w::Operations {
                    load: w::LoadOp::Clear(w::Color::BLACK),
                    store: w::StoreOp::Store,
                },
            })],
            ..Default::default()
        });
        pass.set_pipeline(&self.pipeline);
        pass.set_bind_group(0, &group, &[]);
        pass.draw(0..3, 0..1);
    }
}
