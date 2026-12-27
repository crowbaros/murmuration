use wgpu as w;
use wgpu::util::DeviceExt;

pub struct Blit {
    pipeline: w::RenderPipeline,
    sampler: w::Sampler,
    group: w::BindGroupLayout,
    curve: Option<w::Buffer>,
}

impl Blit {
    pub fn new(device: &w::Device, format: w::TextureFormat, entry: &str) -> Self {
        Self::pipeline(device, format, entry, None)
    }

    pub fn display(
        device: &w::Device,
        format: w::TextureFormat,
        highlights: crate::highlights::Highlights,
    ) -> Self {
        let curve = highlights.curve().map(|table| {
            device.create_buffer_init(&w::util::BufferInitDescriptor {
                label: Some("highlight curve"),
                contents: bytemuck::cast_slice(&table.0),
                usage: w::BufferUsages::UNIFORM,
            })
        });
        let srgb = matches!(
            format,
            w::TextureFormat::Bgra8UnormSrgb | w::TextureFormat::Rgba8UnormSrgb
        );
        let entry = match (srgb, curve.is_some()) {
            (false, false) => "display",
            (true, false) => "srgb",
            (false, true) => "limited_display",
            (true, true) => "limited_srgb",
        };
        Self::pipeline(device, format, entry, curve)
    }

    fn pipeline(
        device: &w::Device,
        format: w::TextureFormat,
        entry: &str,
        curve: Option<w::Buffer>,
    ) -> Self {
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
            curve,
        }
    }

    pub fn copy(
        &self,
        device: &w::Device,
        encoder: &mut w::CommandEncoder,
        src: &w::TextureView,
        dst: &w::TextureView,
    ) {
        self.copy_into(device, encoder, src, dst, None);
    }

    pub fn copy_into(
        &self,
        device: &w::Device,
        encoder: &mut w::CommandEncoder,
        src: &w::TextureView,
        dst: &w::TextureView,
        viewport: Option<[u32; 4]>,
    ) {
        let source = w::BindGroupEntry {
            binding: 0,
            resource: w::BindingResource::TextureView(src),
        };
        let filter = w::BindGroupEntry {
            binding: 1,
            resource: w::BindingResource::Sampler(&self.sampler),
        };
        let bind = |entries: &[w::BindGroupEntry<'_>]| {
            device.create_bind_group(&w::BindGroupDescriptor {
                label: Some("copy"),
                layout: &self.group,
                entries,
            })
        };
        let group = match &self.curve {
            None => bind(&[source, filter]),
            Some(curve) => bind(&[
                source,
                filter,
                w::BindGroupEntry {
                    binding: 2,
                    resource: curve.as_entire_binding(),
                },
            ]),
        };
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
        if let Some([x, y, width, height]) = viewport {
            pass.set_viewport(x as f32, y as f32, width as f32, height as f32, 0., 1.);
            pass.set_scissor_rect(x, y, width, height);
        }
        pass.set_pipeline(&self.pipeline);
        pass.set_bind_group(0, &group, &[]);
        pass.draw(0..3, 0..1);
    }
}
