use crate::{
    audio::Audio,
    blit::{Blit, Entrance},
    bookmark::Bookmark,
    desktop,
    flight::Flight,
    frame::{View, playback_pipelines},
    gpu::Renderer,
    options::Options,
    outputs::Outputs,
    pack::Pack,
    pipeline::PreviewCache,
    presentation::{Diagnostic, Diagnostics, Feedback, Frame, Timing, Timings},
    quality::{Detail, Monitor},
    timing::{ms, panel_deadline, panel_period, single_deadline},
    wall::{Panel, Wall},
    world::{Scene, Shot, World},
};
use anyhow::{Context, Result, bail, ensure};
use std::{
    collections::HashMap,
    io::{self, IsTerminal, Write},
    sync::Arc,
    time::{Duration, Instant},
};
use wgpu::{self as w, CurrentSurfaceTexture as SurfaceFrame};
use winit::{
    application::ApplicationHandler,
    dpi::{PhysicalPosition, PhysicalSize},
    event::{ElementState, WindowEvent},
    event_loop::{ActiveEventLoop, ControlFlow, EventLoop},
    keyboard::{Key, NamedKey},
    monitor::MonitorHandle,
    platform::wayland::WindowAttributesExtWayland,
    window::{Fullscreen, Window, WindowId},
};

pub fn run(options: Options, pack: Pack, world: World, start: Instant) -> Result<()> {
    if let Some(shot) = watch(options, pack, world, start)? {
        crate::batch::retake(shot)?;
    }
    Ok(())
}

fn watch(
    options: Options,
    pack: Pack,
    world: World,
    start: Instant,
) -> Result<Option<crate::batch::HeldShot>> {
    ensure!(
        !options.snapshot || !io::stdout().is_terminal(),
        "redirect stdout to receive the PNG from F12"
    );
    let events = EventLoop::new()?;
    let feedback = options
        .feedback
        .as_ref()
        .map(|path| Feedback::new(events.owned_display_handle(), path))
        .transpose()?;
    let outputs = (options.multi_output() || options.fullscreen)
        .then(|| Outputs::new(events.owned_display_handle()))
        .transpose()?;
    let pack_hash = pack.hash.clone();
    let restore = || {
        options
            .state
            .as_deref()
            .map(|dir| {
                crate::season::Season::open(
                    dir,
                    &pack_hash,
                    options.seed,
                    options.paused,
                    options.speed.for_view(options.gentle),
                )
            })
            .transpose()
    };
    // Standalone playback checks for an existing writer before preparing
    // graphics. Idle startup can still be withdrawn while graphics load.
    let mut season = if options.desktop_v1 { None } else { restore()? };
    if desktop::cancelled(&options) {
        return Ok(None);
    }
    let power = crate::power::Supply::start(options.follow_power, options.fps);
    let instance = w::Instance::default();
    let before = Instant::now();
    let mut shaders = PreviewCache::default();
    let Some(renderer) = desktop::load(&options, |check| {
        Renderer::new(
            &instance,
            &pack,
            options.season.is_some(),
            check,
            options.hold_shot.then_some(&mut shaders),
            |_| {
                Ok(if options.adaptive {
                    crate::frame::adaptive_pipelines(options.samples())
                } else {
                    playback_pipelines(options.detail.samples(options.samples()))
                })
            },
        )
    })?
    else {
        return Ok(None);
    };
    let prepared = before.elapsed();
    drop(pack);
    if options.stats {
        eprintln!(
            "prepared pipelines={} prepare_ms={:.2} elapsed_ms={:.2}",
            renderer.pipeline_count(),
            ms(prepared),
            ms(start.elapsed())
        );
    }
    if desktop::cancelled(&options) {
        return Ok(None);
    }
    if options.desktop_v1 {
        season = restore()?;
    }
    let air = season.as_mut().map(crate::season::Season::sample);
    let flight = Flight::visit(&options, &world, renderer.limit, air)?;
    let period = Duration::from_secs_f64(1. / options.fps as f64);
    let timings = options.timings.as_deref().map(Timings::new).transpose()?;
    let diagnostics = options
        .diagnostics
        .as_deref()
        .map(Diagnostics::new)
        .transpose()?;
    let mut app = Player {
        audio: Audio::new(&options, period),
        entrance: (options.idle && !options.paused)
            .then(|| Entrance::new(&renderer.device, options.highlights)),
        pack_hash,
        outputs,
        feedback,
        monitor: (options.adaptive || options.diagnostics.is_some())
            .then(|| Monitor::new(&renderer)),
        timings,
        diagnostics,
        pending_diagnostics: HashMap::new(),
        instance,
        options,
        world,
        renderer,
        power,
        flight,
        season,
        windows: vec![],
        dark: vec![],
        wall: None,
        held: None,
        mirror_snapshot: None,
        snapshot: None,
        active: false,
        error: None,
        start,
        period,
        scan: start,
        ends: None,
        frames: 0,
        last_draw: None,
    };
    if app.options.desktop_v1 {
        desktop::wake_on_stop(events.create_proxy())?;
    }
    events.run_app(&mut app)?;
    app.windows.clear();
    app.dark.clear();
    drop(app.audio.take());
    let saved = app
        .season
        .take()
        .map(crate::season::Season::finish)
        .transpose();
    let feedback = app.feedback.as_mut().map(Feedback::flush).transpose();
    let timings = app.timings.as_mut().map(Timings::flush).transpose();
    let diagnostics = app.finish_diagnostics();
    if app.options.stats {
        eprintln!(
            "exit submissions={} elapsed_ms={:.2} pipelines={}",
            app.frames,
            ms(start.elapsed()),
            app.renderer.pipeline_count()
        );
    }
    if let Some(error) = app.error {
        return Err(error);
    }
    saved?;
    feedback?;
    timings?;
    diagnostics?;
    if let Some(Snapshot { texture, mark }) = app.snapshot {
        // Read only on request, after the windows and audio have closed.
        // The surface shader normally applies the SDR curve on the way out.
        let size = [texture.width(), texture.height()];
        let mut pixels = app.renderer.read_texture(&texture)?;
        if let Some(curve) = app.options.highlights.curve() {
            curve.apply(&mut pixels);
        }
        crate::batch::png(io::stdout().lock(), size, &pixels)?;
        if let Some(mark) = mark {
            let sent = writeln!(
                io::stderr().lock(),
                "snapshot={}",
                serde_json::to_string(&mark)?
            );
            // An unsubmitted step can move the flock away from the
            // picture. In that case the launcher can replay the mark.
            if sent.is_ok()
                && app.options.hold_shot
                && app.flight.snapshot_mark().as_ref() == Some(&mark)
            {
                let options =
                    crate::retake::after_picture(app.options, app.flight.shot.moment, mark)?;
                app.flight.finish_stepping();
                app.flight.detail = options.detail;
                return Ok(Some(crate::batch::HeldShot {
                    options,
                    content: app.pack_hash,
                    world: app.world,
                    flight: app.flight,
                    shaders,
                }));
            }
        }
    }
    Ok(None)
}

struct PanelWindow {
    window: Arc<Window>,
    monitor: Option<MonitorHandle>,
    initial_scale: Option<f64>,
    measured: Option<crate::calibration::Rect>,
    surface: w::Surface<'static>,
    config: w::SurfaceConfiguration,
    blit: Blit,
    opening: Option<Blit>,
    configured: bool,
    hidden: bool,
    occluded: bool,
    pending: bool,
    ready: bool,
    requested: Option<Instant>,
    redraw_wait: Option<Duration>,
    cursor: Option<PhysicalPosition<f64>>,
    shift: bool,
    period: Duration,
    next: Instant,
    last: Option<Instant>,
    picture: Option<(Shot, Detail)>,
    submitted: Option<Snapshot>,
    frames: u64,
}

impl PanelWindow {
    fn open(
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

    fn area(&self) -> Panel {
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

    fn refresh(&self) -> Option<u32> {
        self.monitor
            .as_ref()
            .and_then(MonitorHandle::refresh_rate_millihertz)
            .or_else(|| self.window.current_monitor()?.refresh_rate_millihertz())
    }

    fn visible(&self) -> bool {
        let size = self.window.inner_size();
        !self.hidden && size.width > 0 && size.height > 0
    }

    fn request(&mut self) {
        if self.visible() && !self.pending {
            self.pending = true;
            self.requested = Some(Instant::now());
            self.window.request_redraw();
        }
    }

    // The compositor holds this buffer. There is no clock, frame callback
    // loop, presentation log or listener for a screen left dark.
    fn black(&mut self, renderer: &Renderer, instance: &w::Instance, stats: bool) -> Result<()> {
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

    fn copy(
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

    fn acquire(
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

struct HeldFrame {
    wall: Wall,
    pixels: Vec<Option<w::TextureView>>,
    picture: Shot,
    detail: Detail,
}

struct Snapshot {
    texture: w::Texture,
    mark: Option<crate::mark::SnapshotMark>,
}

fn output<'a>(gpu: &'a Renderer, held: Option<&'a HeldFrame>, id: usize) -> &'a w::TextureView {
    held.and_then(|held| held.pixels[id].as_ref())
        .unwrap_or_else(|| &gpu.output(id).view)
}

type Surface = (View, w::SurfaceTexture);

struct Player {
    audio: Option<Audio>,
    entrance: Option<Entrance>,
    pack_hash: String,
    outputs: Option<Outputs>,
    feedback: Option<Feedback>,
    instance: w::Instance,
    options: Options,
    world: World,
    renderer: Renderer,
    power: Option<crate::power::Supply>,
    flight: Flight,
    season: Option<crate::season::Season>,
    windows: Vec<PanelWindow>,
    dark: Vec<PanelWindow>,
    wall: Option<Wall>,
    held: Option<HeldFrame>,
    mirror_snapshot: Option<Snapshot>,
    snapshot: Option<Snapshot>,
    active: bool,
    error: Option<anyhow::Error>,
    start: Instant,
    period: Duration,
    scan: Instant,
    ends: Option<Instant>,
    frames: u64,
    timings: Option<Timings>,
    diagnostics: Option<Diagnostics>,
    pending_diagnostics: HashMap<u64, Diagnostic>,
    monitor: Option<Monitor>,
    last_draw: Option<Instant>,
}

impl Player {
    fn record_gpu_samples(&mut self, samples: Vec<crate::quality::GpuSample>) -> Result<()> {
        for sample in samples {
            if let Some(mut row) = self.pending_diagnostics.remove(&sample.submission) {
                row.gpu_ms = sample.gpu_ms;
                if let Some(log) = &mut self.diagnostics {
                    log.record(row)?;
                }
            }
        }
        Ok(())
    }

    fn finish_diagnostics(&mut self) -> Result<()> {
        if self.diagnostics.is_some()
            && let Some(mut monitor) = self.monitor.take()
        {
            let samples = monitor.finish(
                &self.renderer,
                &mut self.flight.detail,
                self.options.adaptive,
            )?;
            self.record_gpu_samples(samples)?;
            self.monitor = Some(monitor);
        }
        if let Some(log) = &mut self.diagnostics {
            for (_, row) in self.pending_diagnostics.drain() {
                log.record(row)?;
            }
            log.flush()?;
        }
        Ok(())
    }
}

impl Player {
    fn reconcile(&mut self, events: &ActiveEventLoop) -> Result<()> {
        let monitors = if self.options.multi_output() {
            let mut outputs = events.available_monitors().collect::<Vec<_>>();
            outputs.sort_by_key(|m| {
                let p = m.position().to_logical::<i32>(m.scale_factor());
                (p.x, p.y)
            });
            outputs.into_iter().map(Some).collect::<Vec<_>>()
        } else {
            vec![None]
        };
        ensure!(monitors.len() <= 8, "at most eight outputs");
        // Match the advertised Wayland name every time. Reordering or
        // attaching a new output must not transfer an opt-in to another panel.
        let (monitors, dark): (Vec<_>, Vec<_>) = if self.options.show_on.is_empty() {
            (monitors, Vec::new())
        } else {
            monitors.into_iter().partition(|monitor| {
                self.options
                    .selected_output(monitor.as_ref().and_then(MonitorHandle::name).as_deref())
            })
        };
        ensure!(
            self.options.show_on.is_empty() || !monitors.is_empty() || self.frames > 0,
            "None of the selected Wayland outputs is available"
        );
        self.scan = Instant::now() + Duration::from_millis(500);
        let changed = monitors.iter().ne(self.windows.iter().map(|w| &w.monitor))
            || dark.iter().ne(self.dark.iter().map(|w| &w.monitor));
        if let Some(outputs) = &mut self.outputs {
            outputs.refresh(changed)?;
        }
        if !changed {
            for win in &mut self.dark {
                if !win.configured {
                    win.request();
                }
            }
            if self.flight.paused && self.windows.iter().any(PanelWindow::visible) {
                self.layout()?;
            }
            return Ok(());
        }
        let mut old = std::mem::take(&mut self.windows);
        let previous = old.len() + self.dark.len();
        // Reuse a surface only if it keeps its role.
        old.retain(|w| monitors.contains(&w.monitor));
        self.dark.retain(|w| dark.contains(&w.monitor));
        old.append(&mut self.dark);
        let contracted = old.len() < previous;
        let lit = monitors.len();
        for (i, monitor) in monitors.into_iter().chain(dark).enumerate() {
            if desktop::cancelled(&self.options) {
                events.exit();
                return Ok(());
            }
            let mut peer = if let Some(index) = old.iter().position(|w| w.monitor == monitor) {
                let retained = old.swap_remove(index);
                if contracted {
                    retained
                        .window
                        .set_fullscreen(Some(Fullscreen::Borderless(monitor)));
                }
                retained
            } else {
                PanelWindow::open(events, self, monitor)?
            };
            if i < lit {
                if let Some(entrance) = &self.entrance {
                    peer.opening.get_or_insert_with(|| {
                        entrance.display(&self.renderer.device, peer.config.format)
                    });
                }
                if !self.options.screen_mm.is_empty() {
                    peer.measured = peer
                        .monitor
                        .as_ref()
                        .and_then(MonitorHandle::name)
                        .and_then(|name| {
                            crate::calibration::lookup(&self.options.screen_mm, &name)
                        });
                }
                peer.request();
                self.windows.push(peer);
            } else {
                // Keep these surfaces out of composition, timing and audio.
                if !peer.configured {
                    peer.request();
                }
                self.dark.push(peer);
            }
        }
        self.wall = None;
        self.renderer.clear_views();
        if self.options.stats {
            eprintln!("outputs={}", self.windows.len());
            if !self.options.show_on.is_empty() {
                eprintln!("dark={}", self.dark.len());
            }
        }
        Ok(())
    }

    fn layout(&mut self) -> Result<()> {
        let panels = self
            .windows
            .iter()
            .map(PanelWindow::area)
            .collect::<Vec<_>>();
        if panels.is_empty() || panels.iter().any(|p| p.size.contains(&0)) {
            return Ok(());
        }
        let measured = if self.options.screen_mm.is_empty() {
            None
        } else {
            crate::calibration::panorama(&panels, self.windows.iter().map(|p| p.measured))
        };
        let using_measurements = measured.is_some();
        let wall = if let Some(wall) = measured {
            wall
        } else if self.options.mirror {
            Wall::mirror(&panels, self.options.size)?
        } else if panels.len() == self.options.panels.len() {
            let views = panels
                .iter()
                .enumerate()
                .map(|(id, p)| View {
                    id,
                    size: p.size,
                    rect: self.options.panels[id],
                })
                .collect();
            Wall {
                size: self.options.layout()?.size,
                views,
            }
        } else {
            Wall::fit(&panels)?
        };
        if self.wall.as_ref() != Some(&wall) {
            if let Some(held) = &self.held
                && (held.wall.size != wall.size || !self.options.mirror && held.wall != wall)
            {
                self.held = None;
            }
            if self.options.stats {
                if !self.options.screen_mm.is_empty() {
                    eprintln!("measured={using_measurements}");
                }
                if self.options.stop_after.is_some() || self.ends.is_some() {
                    for view in &wall.views {
                        let [x, y, w, h] = view.rect;
                        eprintln!(
                            "viewport={} film={}x{} crop={w}x{h}+{x}+{y}",
                            view.id, wall.size[0], wall.size[1]
                        );
                    }
                }
                eprintln!(
                    "wall={}x{} views={:?}",
                    wall.size[0], wall.size[1], wall.views
                );
            }
            self.renderer.clear_views();
            self.wall = Some(wall);
            for peer in &mut self.windows {
                if !peer.ready {
                    peer.request();
                }
            }
        }
        Ok(())
    }

    fn present(
        &mut self,
        images: Vec<Surface>,
        picture: &Shot,
        detail: Detail,
        paths: usize,
    ) -> Result<()> {
        for (view, image) in images {
            if desktop::cancelled(&self.options) {
                return Ok(());
            }
            let peer = &mut self.windows[view.id];
            let id = Frame {
                panel: view.id,
                frame: peer.frames + 1,
                submission: self.frames,
            };
            if let Some(feedback) = &self.feedback {
                feedback.watch(&peer.window, id)?;
            }
            peer.window.pre_present_notify();
            self.renderer.queue.present(image);
            let now = Instant::now();
            if let Some(entrance) = &mut self.entrance {
                entrance.presented(now);
            }
            peer.frames = id.frame;
            if let Some(seconds) = self.options.stop_after.take() {
                self.ends = Some(now + Duration::from_secs(seconds));
            }
            if std::mem::take(&mut self.options.ready) {
                // One short line across all panels. Keep the render loop
                // independent of the launcher after it hides its window.
                let _ = writeln!(io::stderr().lock(), "ready");
            }
            if self.options.stats && (peer.frames == 1 || peer.frames.is_multiple_of(60)) {
                if self.ends.is_some() {
                    eprintln!(
                        "display={} pixels={}x{} scale={:.5} refresh_mhz={}",
                        view.id,
                        view.size[0],
                        view.size[1],
                        peer.area().scale,
                        peer.refresh().unwrap_or_default()
                    );
                }
                eprintln!(
                    "panel={} frame={} time={:.5} paths={} detail={detail:?} interval_ms={:.3} elapsed_ms={:.2} target_ms={:.5} steering={} tick={}",
                    view.id,
                    peer.frames,
                    picture.time,
                    paths,
                    ms(now - peer.last.unwrap_or(now)),
                    ms(now - self.start),
                    ms(peer.period),
                    self.options.flock,
                    self.flight.steering_tick()
                );
            }
            if let Some(log) = &mut self.timings {
                let time = Timing {
                    world_s: picture.time,
                    elapsed: now - self.start,
                    interval: now - peer.last.unwrap_or(now),
                    size: view.size,
                    paths,
                };
                log.record(id, time, format_args!("{detail:?}"))?;
            }
            if self.options.bookmarks.is_some() {
                peer.picture = Some((picture.clone(), detail));
            }
            if self.options.snapshot {
                // Keep the time with the submitted pixels. A later key can
                // arrive before either panel has had its next redraw.
                let id = if self.options.mirror { 0 } else { view.id };
                let photo = Snapshot {
                    texture: output(&self.renderer, self.held.as_ref(), id)
                        .texture()
                        .clone(),
                    mark: self.flight.snapshot_mark(),
                };
                if self.options.mirror {
                    // Both mirrors use the latest shared texture even if
                    // only one output was ready for this submission.
                    self.mirror_snapshot = Some(photo);
                } else {
                    peer.submitted = Some(photo);
                }
            }
            peer.last = Some(now);
        }
        Ok(())
    }

    fn draw(&mut self) -> Result<Option<Scene>> {
        let begin = Instant::now();
        self.layout()?;
        let mut images = Vec::new();
        let mut views = Vec::new();
        // Use the same mode reading for the period and the pair decision.
        // A stalled or newly configured surface keeps the usual schedule.
        let mut refresh = [None; 2];
        for (i, win) in self.windows.iter_mut().enumerate() {
            if !win.visible() {
                continue;
            }
            let rate = win.refresh();
            win.period = panel_period(self.period, rate);
            if let Some(slot) = refresh.get_mut(i)
                && win.configured
                && !win.occluded
                && win.last.is_some_and(|last| begin - last < win.period * 3)
            {
                *slot = rate;
            }
        }
        if let [a, b] = &mut self.windows[..]
            && a.visible()
            && b.visible()
        {
            [a.period, b.period] = crate::timing::pair_periods(a.period, b.period);
        }
        if self.options.adaptive
            && let Some(adaptive) = &mut self.monitor
            && let Some(fastest) = self
                .windows
                .iter()
                .filter(|win| win.visible())
                .map(|win| win.period)
                .min()
        {
            let limit = adaptive.limit(fastest);
            for win in &mut self.windows {
                win.period = win.period.max(limit);
            }
        }
        // Keep the mixed-rate calculation after the adaptive limit. It moves
        // only the next request and leaves each surface free to redraw now.
        let pair = if let [a, b] = self.windows.as_slice()
            && !self.options.mirror
            && !self.flight.paused
            && a.period == self.period
            && b.period == self.period
        {
            crate::timing::mixed_deadlines(
                begin,
                self.period,
                refresh,
                [a.next, b.next],
                [a.ready, b.ready],
            )
        } else {
            None
        };
        let acquire_begin = Instant::now();
        let (wall_size, portrait_area, redraw_wait) = {
            let Some(wall) = &self.wall else {
                return Ok(None);
            };
            let single = self.windows.len() == 1;
            for (i, win) in self.windows.iter_mut().enumerate() {
                let ready = std::mem::take(&mut win.ready) && win.visible();
                if let Some(next) = pair {
                    win.next = next[i];
                } else if ready {
                    win.next = if single {
                        single_deadline(win.next, begin, win.period)
                    } else {
                        panel_deadline(self.start, begin, win.period)
                    };
                }
                if ready && let Some(image) = win.acquire(&self.renderer, &self.instance)? {
                    images.push((wall.views[i], image));
                    views.push(wall.views[i]);
                }
            }
            if views.is_empty() {
                return Ok(None);
            }
            let redraw_wait = self
                .windows
                .iter_mut()
                .filter_map(|win| win.redraw_wait.take())
                .max()
                .unwrap_or_default();
            (wall.size, wall.portrait_area(), redraw_wait)
        };
        // A failed acquisition has no row, so leave the previous successful
        // submission as the reference for the next diagnostic row.
        let redraw = self.last_draw.map_or(Duration::ZERO, |previous| {
            begin.saturating_duration_since(previous)
        });
        self.last_draw = Some(begin);
        let mirror = self.options.mirror;
        let source = |view: &View| if mirror { 0 } else { view.id };
        if let Some(held) = &self.held {
            // Panels can become ready on different callbacks. Draw only
            // missing views of this pose, even after a surface is replaced.
            views.retain(|view| held.pixels[source(view)].is_none());
            if views.is_empty() {
                let acquire = acquire_begin.elapsed();
                let blit_begin = Instant::now();
                let gpu = &self.renderer;
                let mut cmd = gpu.device.create_command_encoder(&Default::default());
                for (view, image) in &images {
                    let pixels = held.pixels[source(view)].as_ref().unwrap();
                    self.windows[view.id].copy(&gpu.device, &mut cmd, pixels, image, *view, mirror);
                }
                let blit = blit_begin.elapsed();
                let submit_begin = Instant::now();
                gpu.queue.submit([cmd.finish()]);
                let submit = submit_begin.elapsed();
                self.frames += 1;
                images.sort_by_key(|(view, _)| self.windows[view.id].period);
                // Count the presentation, but no new paths, ticks or load sample.
                let picture = held.picture.clone();
                let detail = held.detail;
                let present_begin = Instant::now();
                self.present(images, &picture, detail, 0)?;
                if let Some(log) = &mut self.diagnostics {
                    log.record(Diagnostic {
                        submission: self.frames,
                        world_s: picture.time,
                        elapsed: self.start.elapsed(),
                        callback: redraw,
                        redraw_wait,
                        acquire,
                        blit,
                        submit,
                        present: present_begin.elapsed(),
                        detail: format!("{detail:?}"),
                        ..Default::default()
                    })?;
                }
                return Ok(None);
            }
        }
        let acquire = acquire_begin.elapsed();
        let poll_begin = Instant::now();
        let (timer, completed) = if let Some(adaptive) = &mut self.monitor {
            adaptive.begin(
                &self.renderer,
                &mut self.flight.detail,
                self.options.adaptive,
            )?
        } else {
            (None, Vec::new())
        };
        let poll = poll_begin.elapsed();
        self.record_gpu_samples(completed)?;
        let cpu = Instant::now();
        if self.options.mirror {
            // One world sample and one full-size render, even when only a slower
            // secondary output is ready. Keep the actual surfaces in images.
            let film = views[0].rect;
            views.clear();
            views.push(View::native(0, film));
        }
        if let Some(season) = &mut self.season {
            self.flight.weather = Some(season.sample());
        }
        let elapsed = self.flight.redraw_elapsed(Instant::now());
        let detail = self.flight.picture_detail(self.options.detail);
        let live_detail = std::mem::replace(&mut self.flight.detail, detail);
        let mut picture = self.flight.picture(wall_size, elapsed);
        picture.portrait_area = portrait_area;
        let (plan, scene, scene_time, plan_time) =
            self.flight
                .views_timed(&self.world, &picture, &views, self.options.samples())?;
        self.flight.detail = live_detail;
        if !plan.portrait {
            picture.portrait_area = None;
        }
        let gpu = &mut self.renderer;
        let mut cmd = gpu.device.create_command_encoder(&Default::default());
        let encode_begin = Instant::now();
        gpu.encode(
            &plan,
            self.flight.instances(),
            &mut cmd,
            timer.as_ref().map(crate::timing::Timer::query),
        )?;
        if let Some(query) = &timer {
            query.capture(&mut cmd);
        }
        let encode = encode_begin.elapsed();
        let blit_begin = Instant::now();
        if self.options.multi_output()
            && self.flight.paused
            && let Some(wall) = &self.wall
        {
            // A view keeps the final texture alive after a layout change
            // drops the intermediate targets. A mirror needs just one.
            let held = self.held.get_or_insert_with(|| HeldFrame {
                wall: wall.clone(),
                pixels: vec![None; if mirror { 1 } else { wall.views.len() }],
                picture: picture.clone(),
                detail,
            });
            for view in &views {
                let id = source(view);
                held.pixels[id] = Some(gpu.output(id).view.clone());
            }
        }
        if let Some(entrance) = &self.entrance
            && !entrance.prepare(&gpu.queue, Instant::now())
        {
            self.entrance = None;
            for win in &mut self.windows {
                win.opening = None;
            }
        }
        for (view, image) in &images {
            let id = source(view);
            let pixels = output(gpu, self.held.as_ref(), id);
            self.windows[view.id].copy(&gpu.device, &mut cmd, pixels, image, *view, mirror);
        }
        let blit = blit_begin.elapsed();
        if desktop::cancelled(&self.options) {
            return Ok(None);
        }
        let submit_begin = Instant::now();
        gpu.queue.submit([cmd.finish()]);
        let submit = submit_begin.elapsed();
        let cpu_ms = ms(cpu.elapsed());
        let submission = self.frames + 1;
        let timer_available = timer.is_some();
        if let Some(adaptive) = &mut self.monitor {
            let load = self
                .windows
                .iter()
                .enumerate()
                .filter(|(i, win)| {
                    images.iter().any(|(v, _)| v.id == *i)
                        || win.last.is_some_and(|t| t.elapsed() < win.period * 4)
                })
                .map(|(_, win)| 1. / ms(win.period))
                .sum::<f64>();
            adaptive.submitted(
                timer,
                submission,
                &mut self.flight.detail,
                cpu_ms,
                images.len() as f64 / load,
                self.options.adaptive,
            );
        }
        self.frames = submission;
        images.sort_by_key(|(view, _)| self.windows[view.id].period);
        let present_begin = Instant::now();
        self.present(images, &picture, detail, plan.paths)?;
        let present = present_begin.elapsed();
        if self.diagnostics.is_some() {
            let (steering, steering_steps) = self.flight.steering_timing.unwrap_or_default();
            let row = Diagnostic {
                submission,
                world_s: picture.time,
                elapsed: Instant::now() - self.start,
                callback: redraw,
                redraw_wait,
                acquire,
                poll,
                scene: scene_time,
                steering,
                steering_steps,
                plan: plan_time,
                encode,
                blit,
                submit,
                present,
                gpu_ms: None,
                paths: plan.paths,
                draws: plan.draws,
                views: views.len(),
                detail: format!("{detail:?}"),
            };
            if timer_available {
                self.pending_diagnostics.insert(submission, row);
            } else if let Some(log) = &mut self.diagnostics {
                log.record(row)?;
            }
        }
        Ok(Some(scene))
    }

    fn pump(&mut self, events: &ActiveEventLoop) -> Result<()> {
        if let Some(feedback) = &mut self.feedback {
            feedback.dispatch()?;
        }
        if self.ends.is_some_and(|end| Instant::now() >= end) {
            if self.options.stats {
                eprintln!("visit timer elapsed");
            }
            events.exit();
            return Ok(());
        }
        if !self.active || events.exiting() {
            return Ok(());
        }
        if desktop::cancelled(&self.options) {
            events.exit();
            return Ok(());
        }
        if self.options.multi_output() && Instant::now() >= self.scan {
            self.reconcile(events)?;
        }
        let scene = if !events.exiting() && self.windows.iter().any(|p| p.ready) {
            if let Some(power) = &mut self.power
                && !self.flight.paused
                && self
                    .windows
                    .iter()
                    .any(|p| p.ready && p.visible() && !p.occluded)
            {
                self.period = power.period(Instant::now());
            }
            self.draw()?
        } else {
            None
        };
        if desktop::cancelled(&self.options) {
            events.exit();
            return Ok(());
        }
        if let Some(audio) = &self.audio
            && audio.available()
        {
            let visible = self
                .windows
                .iter()
                .any(|p| p.visible() && !p.occluded && p.window.current_monitor().is_some());
            audio.update(self.flight.paused, visible, scene.as_ref());
        }
        let now = Instant::now();
        let mut wake = self.ends;
        if self.options.multi_output() {
            wake = Some(wake.map_or(self.scan, |end| end.min(self.scan)));
        }
        if !self.flight.paused {
            for win in &mut self.windows {
                if !win.visible() || win.pending {
                    continue;
                }
                if now >= win.next {
                    win.request();
                } else {
                    wake = Some(wake.map_or(win.next, |t| t.min(win.next)));
                }
            }
        }
        events.set_control_flow(wake.map_or(ControlFlow::Wait, ControlFlow::WaitUntil));
        Ok(())
    }

    fn stop(&mut self, events: &ActiveEventLoop, error: anyhow::Error) {
        self.error = Some(error);
        events.exit();
    }
}

impl ApplicationHandler for Player {
    fn user_event(&mut self, events: &ActiveEventLoop, (): ()) {
        events.exit();
    }

    fn resumed(&mut self, events: &ActiveEventLoop) {
        self.active = true;
        if let Err(e) = self.reconcile(events) {
            self.stop(events, e);
        }
    }

    fn suspended(&mut self, events: &ActiveEventLoop) {
        if self.options.desktop_v1 {
            events.exit();
            return;
        }
        self.active = false;
        self.held = None;
        self.mirror_snapshot = None;
        if let Some(audio) = &self.audio {
            audio.silence();
        }
        self.windows.clear();
        self.dark.clear();
        self.renderer.clear_views();
        self.wall = None;
        events.set_control_flow(self.ends.map_or(ControlFlow::Wait, ControlFlow::WaitUntil));
    }

    fn window_event(&mut self, events: &ActiveEventLoop, id: WindowId, event: WindowEvent) {
        let (peer, dark) = if let Some(win) = self.windows.iter_mut().find(|p| p.window.id() == id)
        {
            (win, false)
        } else if let Some(win) = self.dark.iter_mut().find(|p| p.window.id() == id) {
            (win, true)
        } else {
            return;
        };
        match event {
            WindowEvent::CloseRequested => events.exit(),
            WindowEvent::ModifiersChanged(state) => peer.shift = state.state().shift_key(),
            WindowEvent::Focused(false) => peer.shift = false,
            WindowEvent::Destroyed => {
                peer.hidden = true;
                self.scan = Instant::now();
            }
            WindowEvent::Resized(_) | WindowEvent::ScaleFactorChanged { .. } => {
                self.scan = Instant::now();
                if matches!(event, WindowEvent::ScaleFactorChanged { .. }) {
                    peer.initial_scale = None;
                }
                peer.configured = false;
                peer.request();
            }
            WindowEvent::Occluded(hidden) => {
                peer.hidden = hidden;
                if !hidden {
                    peer.request();
                }
            }
            WindowEvent::RedrawRequested => {
                peer.pending = false;
                peer.redraw_wait = peer.requested.take().map(|at| at.elapsed());
                if dark {
                    if let Err(error) =
                        peer.black(&self.renderer, &self.instance, self.options.stats)
                    {
                        self.stop(events, error);
                    }
                } else {
                    peer.ready = true;
                }
            }
            WindowEvent::KeyboardInput {
                event,
                is_synthetic: false,
                ..
            } if event.state == ElementState::Pressed && !event.repeat => {
                if self.options.idle || event.logical_key == Key::Named(NamedKey::Escape) {
                    events.exit();
                    return;
                }
                if event.logical_key == Key::Named(NamedKey::F12)
                    && !dark
                    && peer.visible()
                    && peer.frames > 0
                    && let Some(photo) = if self.options.mirror {
                        self.mirror_snapshot.take()
                    } else {
                        peer.submitted.take()
                    }
                {
                    self.snapshot = Some(photo);
                    events.exit();
                    return;
                }
                if self.options.snapshot
                    && self.options.bookmarks.is_none()
                    && let Some(crop) = self.flight.crop.adjust(&event.logical_key, peer.shift)
                {
                    if self.flight.paused && !dark && crop != self.flight.crop {
                        self.flight.crop = crop;
                        self.held = None;
                        for peer in &mut self.windows {
                            peer.request();
                        }
                    }
                    return;
                }
                if let Some(audio) = &mut self.audio {
                    match &event.logical_key {
                        Key::Named(NamedKey::F2) => return audio.toggle_mute(),
                        Key::Character(key) if key == "-" => return audio.volume_step(false),
                        Key::Character(key) if key == "+" || key == "=" => {
                            return audio.volume_step(true);
                        }
                        _ => {}
                    }
                }
                let key = match event.logical_key {
                    Key::Character(raw) => raw.chars().next().map(|k| k.to_ascii_lowercase()),
                    Key::Named(NamedKey::Space) => Some(' '),
                    Key::Named(NamedKey::ArrowLeft) => Some('['),
                    Key::Named(NamedKey::ArrowRight) => Some(']'),
                    Key::Named(NamedKey::Backspace) => Some('⏮'),
                    Key::Named(NamedKey::End) => Some('⏭'),
                    Key::Named(NamedKey::ArrowDown) => Some('↓'),
                    Key::Named(NamedKey::ArrowUp) => Some('↑'),
                    _ => None,
                };
                if key == Some('h') {
                    if let (Some(dir), Some((picture, detail))) =
                        (&self.options.bookmarks, &peer.picture)
                    {
                        let entry = Bookmark::new(
                            picture,
                            *detail,
                            self.options.single_sample,
                            &self.pack_hash,
                        );
                        match entry.save(dir) {
                            Ok(name) => eprintln!("Saved {name}"),
                            Err(error) => eprintln!("Cannot save the bookmark. {error}"),
                        }
                    }
                } else if key == Some('f') && !self.options.multi_output() {
                    let fullscreen = peer.window.fullscreen().is_none();
                    peer.window
                        .set_fullscreen(fullscreen.then_some(Fullscreen::Borderless(None)));
                    peer.window.set_cursor_visible(!fullscreen);
                } else if let Some(k) = key {
                    match self.flight.control(&self.world, k) {
                        Ok(false) => return,
                        Err(error) => return self.stop(events, error),
                        Ok(true) => {}
                    }
                    self.held = None;
                    if let Some(season) = &mut self.season
                        && let Err(error) = season.controls(self.flight.paused, self.flight.speed())
                    {
                        self.stop(events, error);
                        return;
                    }
                    if self.flight.paused
                        && let Some(audio) = &self.audio
                    {
                        audio.pause();
                    }
                    if self.options.stats {
                        eprintln!(
                            "paused={} cue={} time={:.4} submissions={}",
                            self.flight.paused,
                            self.flight.shot.cue.as_deref().unwrap_or("clock"),
                            self.flight.time(self.flight.elapsed()),
                            self.frames
                        );
                    }
                    for peer in &mut self.windows {
                        peer.request();
                    }
                }
            }
            WindowEvent::CursorMoved { position, .. }
                if self.options.idle && !self.options.ignore_pointer_motion =>
            {
                let first = peer.cursor.get_or_insert(position);
                if (first.x - position.x).hypot(first.y - position.y) > 4. {
                    events.exit();
                }
            }
            WindowEvent::MouseInput {
                state: ElementState::Pressed,
                ..
            }
            | WindowEvent::MouseWheel { .. }
            | WindowEvent::Touch(_)
                if self.options.idle =>
            {
                events.exit()
            }
            _ => {}
        }
    }

    fn about_to_wait(&mut self, events: &ActiveEventLoop) {
        if let Err(e) = self.pump(events) {
            self.stop(events, e);
        }
    }
}
