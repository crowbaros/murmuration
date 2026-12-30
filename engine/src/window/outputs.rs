//! Match windows to the connected outputs and fit the picture across them.
use super::{Player, panel::PanelWindow};
use crate::{desktop, frame::View, wall::Wall};
use anyhow::{Result, ensure};
use std::time::{Duration, Instant};
use winit::{event_loop::ActiveEventLoop, monitor::MonitorHandle, window::Fullscreen};

impl Player {
    pub(super) fn reconcile(&mut self, events: &ActiveEventLoop) -> Result<()> {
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

    pub(super) fn layout(&mut self) -> Result<()> {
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
}
