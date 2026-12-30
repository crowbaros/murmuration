//! One Wayland surface and the state of its redraws.
use super::{Player, Snapshot};
use crate::{blit::Blit, frame::View, gpu::Renderer, quality::Detail, wall::Panel, world::Shot};
use anyhow::{Context, Result, bail, ensure};
use std::{
    sync::Arc,
    time::{Duration, Instant},
};
use wgpu::{self as w, CurrentSurfaceTexture as SurfaceFrame};
use winit::{
    dpi::{PhysicalPosition, PhysicalSize},
    event_loop::ActiveEventLoop,
    monitor::MonitorHandle,
    platform::wayland::WindowAttributesExtWayland,
    window::{Fullscreen, Window},
};

pub(super) struct PanelWindow {
    pub(super) window: Arc<Window>,
    pub(super) monitor: Option<MonitorHandle>,
    pub(super) initial_scale: Option<f64>,
    pub(super) measured: Option<crate::calibration::Rect>,
    surface: w::Surface<'static>,
    pub(super) config: w::SurfaceConfiguration,
    blit: Blit,
    pub(super) opening: Option<Blit>,
    pub(super) configured: bool,
    pub(super) hidden: bool,
    pub(super) occluded: bool,
    pub(super) pending: bool,
    pub(super) ready: bool,
    pub(super) requested: Option<Instant>,
    pub(super) redraw_wait: Option<Duration>,
    pub(super) cursor: Option<PhysicalPosition<f64>>,
    pub(super) shift: bool,
    pub(super) period: Duration,
    pub(super) next: Instant,
    pub(super) last: Option<Instant>,
    pub(super) picture: Option<(Shot, Detail)>,
    pub(super) submitted: Option<Snapshot>,
    pub(super) frames: u64,
}

impl PanelWindow {
    pub(super) fn open(
        events: &ActiveEventLoop,
        player: &Player,
        monitor: Option<MonitorHandle>,
    ) -> Result<Self> {
        let [w, h] = player.options.layout()?.size;
        let geometry = player.outputs.as_ref().and_then(|outputs| match &monitor {
            Some(m) => outputs.geometry(m),
            None => outputs.shared_geometry(events.available_monitors()),
        });
        let size = geometry
            .map(|(pixels, _)| pixels)
            .or_else(|| monitor.as_ref().map(MonitorHandle::size))
            .filter(|size| size.width > 0 && size.height > 0)
            .unwrap_or(PhysicalSize::new(w, h));
        let mut attrs = Window::default_attributes()
            .with_name("murmuration", "Murmuration")
            .with_title("Murmuration · The Fjord")
            .with_inner_size(size);
        if player.options.fullscreen || monitor.is_some() {
            attrs = attrs.with_fullscreen(Some(Fullscreen::Borderless(monitor.clone())));
        }
        let window = Arc::new(events.create_window(attrs)?);
        if player.options.idle || player.options.fullscreen || monitor.is_some() {
            window.set_cursor_visible(false);
        }
        let surface = player.instance.create_surface(window.clone())?;
        let renderer = &player.renderer;
        let mut config = surface
            .get_default_config(&renderer.adapter, w, h)
            .context("Vulkan cannot present to this Wayland surface")?;
        let caps = surface.get_capabilities(&renderer.adapter);
        if let Some(&format) = caps.formats.iter().find(|&&f| {
            matches!(
                f,
                w::TextureFormat::Bgra8Unorm | w::TextureFormat::Rgba8Unorm
            )
        }) {
            config.format = format;
        }
        config.present_mode = w::PresentMode::Fifo;
        let blit = Blit::display(&renderer.device, config.format, player.options.highlights);
        Ok(Self {
            window,
            monitor,
            initial_scale: geometry.map(|(_, scale)| scale),
            measured: None,
            surface,
            config,
            blit,
            opening: None,
            configured: false,
            hidden: false,
            occluded: false,
            pending: false,
            ready: false,
            requested: None,
            redraw_wait: None,
            cursor: None,
            shift: false,
            period: player.period,
            next: Instant::now(),
            last: None,
            picture: None,
            submitted: None,
            frames: 0,
        })
    }

    pub(super) fn area(&self) -> Panel {
        let size = self.window.inner_size();
        let origin = self
            .monitor
            .as_ref()
            .map(|m| {
                let p = m.position().to_logical::<i32>(m.scale_factor());
                [p.x, p.y]
            })
            .unwrap_or([0, 0]);
        Panel {
            origin,
            size: [size.width, size.height],
            scale: self
                .initial_scale
                .unwrap_or_else(|| self.window.scale_factor()),
        }
    }

    pub(super) fn refresh(&self) -> Option<u32> {
        self.monitor
            .as_ref()
            .and_then(MonitorHandle::refresh_rate_millihertz)
            .or_else(|| self.window.current_monitor()?.refresh_rate_millihertz())
    }

    pub(super) fn visible(&self) -> bool {
        let size = self.window.inner_size();
        !self.hidden && size.width > 0 && size.height > 0
    }

    pub(super) fn request(&mut self) {
        if self.visible() && !self.pending {
            self.pending = true;
            self.requested = Some(Instant::now());
            self.window.request_redraw();
        }
    }

    // The compositor holds this buffer. There is no clock, frame callback
    // loop, presentation log or listener for a screen left dark.
    pub(super) fn black(
        &mut self,
        renderer: &Renderer,
        instance: &w::Instance,
        stats: bool,
    ) -> Result<()> {
        if !self.visible() || self.configured {
            return Ok(());
        }
        let Some(image) = self.acquire(renderer, instance)? else {
            // Retry on the next output scan if the surface was not ready.
            self.configured = false;
            return Ok(());
        };
        let target = image.texture.create_view(&Default::default());
        let mut cmd = renderer.device.create_command_encoder(&Default::default());
        cmd.begin_render_pass(&w::RenderPassDescriptor {
            label: Some("dark output"),
            color_attachments: &[Some(w::RenderPassColorAttachment {
                view: &target,
                depth_slice: None,
                resolve_target: None,
                ops: w::Operations {
                    load: w::LoadOp::Clear(w::Color::BLACK),
                    store: w::StoreOp::Store,
                },
            })],
            ..Default::default()
        });
        renderer.queue.submit([cmd.finish()]);
        self.window.pre_present_notify();
        renderer.queue.present(image);
        if stats {
            eprintln!("black surface ready");
        }
        Ok(())
    }

    pub(super) fn copy(
        &self,
        device: &w::Device,
        cmd: &mut w::CommandEncoder,
        source: &w::TextureView,
        image: &w::SurfaceTexture,
        view: View,
        mirror: bool,
    ) {
        let target = image.texture.create_view(&Default::default());
        let viewport =
            mirror.then(|| crate::wall::contain([view.rect[2], view.rect[3]], view.size));
        self.opening
            .as_ref()
            .unwrap_or(&self.blit)
            .copy_into(device, cmd, source, &target, viewport);
    }

    pub(super) fn acquire(
        &mut self,
        renderer: &Renderer,
        instance: &w::Instance,
    ) -> Result<Option<w::SurfaceTexture>> {
        let [width, height] = self.area().size;
        if !self.configured || [self.config.width, self.config.height] != [width, height] {
            ensure!(
                width <= renderer.limit && height <= renderer.limit,
                "window exceeds Vulkan limit"
            );
            self.config.width = width;
            self.config.height = height;
            self.surface.configure(&renderer.device, &self.config);
            self.configured = true;
        }
        let current = self.surface.get_current_texture();
        self.occluded = matches!(current, SurfaceFrame::Occluded);
        let frame = match current {
            SurfaceFrame::Success(image) => Some(image),
            SurfaceFrame::Suboptimal(image) => {
                self.configured = false;
                Some(image)
            }
            SurfaceFrame::Timeout | SurfaceFrame::Occluded => None,
            SurfaceFrame::Outdated => {
                self.configured = false;
                None
            }
            SurfaceFrame::Lost => {
                self.surface = instance.create_surface(self.window.clone())?;
                self.configured = false;
                None
            }
            SurfaceFrame::Validation => bail!("Wayland acquisition failed validation"),
        };
        Ok(frame)
    }
}
