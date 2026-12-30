//! Respond to window, keyboard and pointer events.
use super::Player;
use crate::bookmark::Bookmark;
use std::time::Instant;
use winit::{
    application::ApplicationHandler,
    event::{ElementState, WindowEvent},
    event_loop::{ActiveEventLoop, ControlFlow},
    keyboard::{Key, NamedKey},
    window::{Fullscreen, WindowId},
};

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
