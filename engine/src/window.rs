mod diagnostics;
mod draw;
mod input;
mod outputs;
mod panel;

use crate::{
    audio::Audio,
    blit::Entrance,
    desktop,
    flight::Flight,
    frame::playback_pipelines,
    gpu::Renderer,
    options::Options,
    outputs::Outputs,
    pack::Pack,
    pipeline::PreviewCache,
    presentation::{Diagnostic, Diagnostics, Feedback, Timings},
    quality::{Detail, Monitor},
    timing::ms,
    wall::Wall,
    world::{Shot, World},
};
use anyhow::{Result, ensure};
use panel::PanelWindow;
use std::{
    collections::HashMap,
    io::{self, IsTerminal, Write},
    time::{Duration, Instant},
};
use wgpu as w;
use winit::event_loop::{ActiveEventLoop, ControlFlow, EventLoop};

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
