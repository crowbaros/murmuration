//! Draw one frame for the ready windows and present it.
use super::{HeldFrame, Player, Snapshot};
use crate::{
    desktop,
    frame::View,
    gpu::Renderer,
    presentation::{Diagnostic, Frame, Timing},
    quality::Detail,
    timing::{ms, panel_deadline, panel_period, single_deadline},
    world::{Scene, Shot},
};
use anyhow::Result;
use std::{
    io::{self, Write},
    time::{Duration, Instant},
};
use wgpu as w;

fn output<'a>(gpu: &'a Renderer, held: Option<&'a HeldFrame>, id: usize) -> &'a w::TextureView {
    held.and_then(|held| held.pixels[id].as_ref())
        .unwrap_or_else(|| &gpu.output(id).view)
}

type Surface = (View, w::SurfaceTexture);

impl Player {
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

    pub(super) fn draw(&mut self) -> Result<Option<Scene>> {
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
}
