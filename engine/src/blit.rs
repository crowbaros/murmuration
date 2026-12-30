use crate::highlights::{Curve, Highlights};
use std::time::{Duration, Instant};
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

    pub fn display(device: &w::Device, format: w::TextureFormat, highlights: Highlights) -> Self {
        let curve = highlights.curve().map(|table| {
            device.create_buffer_init(&w::util::BufferInitDescriptor {
                label: Some("highlight curve"),
                contents: bytemuck::cast_slice(&table.0),
                usage: w::BufferUsages::UNIFORM,
            })
        });
        Self::surface(device, format, curve)
    }

    fn surface(device: &w::Device, format: w::TextureFormat, curve: Option<w::Buffer>) -> Self {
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

/// One short rise in encoded SDR for the whole idle visit. All surfaces in a
/// submission read the same table. Never advance the simulation to light a view.
pub struct Entrance {
    first: Option<Instant>,
    ceiling: Curve,
    gains: w::Buffer,
}

impl Entrance {
    pub fn new(device: &w::Device, highlights: Highlights) -> Self {
        let ceiling = highlights.curve().unwrap_or(Curve([65536; 256]));
        let gains = device.create_buffer(&w::BufferDescriptor {
            label: Some("idle entrance"),
            size: std::mem::size_of_val(&ceiling.0) as u64,
            usage: w::BufferUsages::UNIFORM | w::BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        Self {
            first: None,
            ceiling,
            gains,
        }
    }

    pub fn display(&self, device: &w::Device, format: w::TextureFormat) -> Blit {
        Blit::surface(device, format, Some(self.gains.clone()))
    }

    pub fn presented(&mut self, now: Instant) {
        self.first.get_or_insert(now);
    }

    /// Update once before queue submission. At full light the usual display
    /// pipeline takes over, including the original unfiltered path.
    pub fn prepare(&self, queue: &w::Queue, now: Instant) -> bool {
        let elapsed = now.saturating_duration_since(self.first.unwrap_or(now));
        let Some(table) = rise(&self.ceiling, elapsed) else {
            return false;
        };
        queue.write_buffer(&self.gains, 0, bytemuck::cast_slice(&table.0));
        true
    }
}

fn rise(ceiling: &Curve, elapsed: Duration) -> Option<Curve> {
    const LENGTH: Duration = Duration::from_millis(1200);
    if elapsed >= LENGTH {
        return None;
    }
    // Keep the first silhouette visible and ease both ends of the change.
    let t = elapsed.div_duration_f64(LENGTH);
    let light = 0.375 + 0.625 * t * t * (3. - 2. * t);
    let mut gains = ceiling
        .0
        .map(|gain| (f64::from(gain) * light).round() as u32);
    // Near a very low ceiling two adjacent whites can straddle a rounding
    // boundary in reverse order. Lift the latter just enough to keep the ramp.
    let mut previous = 0;
    for (peak, gain) in (1..256).zip(&mut gains[1..]) {
        let level = (peak * *gain + 32768) >> 16;
        if level < previous {
            *gain = ((previous << 16) - 32768).div_ceil(peak);
        } else {
            previous = level;
        }
    }
    Some(Curve(gains))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn idle_light_starts_visible_and_settles_at_the_original_limit() {
        let white = Curve([65536; 256]);
        let gain = |ms| rise(&white, Duration::from_millis(ms)).map(|c| c.0[255]);
        assert_eq!(gain(0), Some(24576));
        assert_eq!(gain(600), Some(45056));
        assert_eq!(gain(1199), Some(65536));
        assert_eq!(gain(1200), None);
        assert!(rise(&white, Duration::MAX).is_none());
        for percent in 1..=100 {
            let limit = Highlights::try_from(percent)
                .unwrap()
                .curve()
                .unwrap_or(Curve(white.0));
            let mut previous = [0; 256];
            for ms in (0..1200).step_by(13) {
                let current = rise(&limit, Duration::from_millis(ms)).unwrap().0;
                let mut last = 0;
                for i in 0..256 {
                    assert!(previous[i] <= current[i] && current[i] <= limit.0[i]);
                    let level = (i as u32 * current[i] + 32768) >> 16;
                    assert!(
                        (last..=last + 1).contains(&level),
                        "{percent}% at {ms} ms, peak {i}"
                    );
                    last = level;
                }
                previous = current;
            }
        }
    }
}
