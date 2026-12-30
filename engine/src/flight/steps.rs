//! Steer a hidden approach and step through a paused flight.
use super::{Flight, rewind::Rewind};
use crate::{
    live::{Bank, pause::Pose},
    mark::Mark,
    options::{Options, PAUSED_BACK_FRAMES, PAUSED_STEP_FPS, Task, epoch},
    quality::Detail,
    world::{Scene, Shot, World},
};
use anyhow::{Result, ensure};
use fjord::flock::{HZ, MAX_STEPS};
use std::{collections::VecDeque, time::Instant};

// Keep a full second at either step size. Four sixtieths between
// poses leave less than a steering batch to recover a nearby picture.
const HALF_FPS: u32 = 2 * PAUSED_STEP_FPS;
const HISTORY: i64 = 2 * PAUSED_BACK_FRAMES as i64;
const STRIDE: i64 = 4;

pub(super) struct Steps {
    origin: f64,
    count: i64,
    oldest: i64,
    newest: i64,
    poses: VecDeque<(i64, Pose)>,
}

impl Steps {
    fn new(origin: f64) -> Self {
        Self {
            origin,
            count: 0,
            oldest: 0,
            newest: 0,
            poses: VecDeque::new(),
        }
    }

    fn step(&mut self, key: char, bank: Option<&Bank>) -> bool {
        let next = match key {
            ',' => self.count - 2,
            '.' => self.count + 2,
            '<' => self.count - 1,
            '>' => self.count + 1,
            '⏮' => self.oldest,
            '⏭' => self.newest,
            _ => return false,
        };
        if next < self.oldest || next == self.count {
            return false;
        }
        if next > self.newest {
            self.newest = next;
            self.oldest = self.oldest.max(next - HISTORY);
            // Keep one anchor at or before the oldest available step.
            // A mixture of full and half steps can skip any fixed grid.
            while self.poses.get(1).is_some_and(|(n, _)| *n <= self.oldest) {
                self.poses.pop_front();
            }
            if let Some(bank) = bank
                && self
                    .poses
                    .back()
                    .is_none_or(|(n, _)| self.count - n >= STRIDE)
            {
                self.poses.push_back((self.count, bank.pose()));
            }
        }
        self.count = next;
        true
    }

    // Count from one origin. Adding a rounded fraction at each press
    // drifts at large calendar times. Use the exact launch offset whenever
    // the picture can be shared, just as when replaying a marked scene.
    fn time(&self, moment: f64, mark: Option<f64>, count: i64) -> f64 {
        if let Some(at) = mark.and_then(|at| Mark::half_steps(at, count)) {
            moment + at.seconds
        } else {
            self.origin + count as f64 / f64::from(HALF_FPS)
        }
    }
}

impl Flight {
    /// A replayable pause has no cadence to maintain. Give every view
    /// the same cloud and reflection detail as a retake from this mark.
    pub fn picture_detail(&self, requested: Detail) -> Detail {
        if self.paused && self.mark_origin.is_some() {
            requested
        } else {
            self.detail
        }
    }

    pub(super) fn stepped_mark(&self) -> Option<Mark> {
        Mark::half_steps(
            self.mark_origin?,
            self.steps.as_ref().map_or(0, |s| s.count),
        )
    }

    pub(super) fn approach(&mut self, world: &World, options: &Options) -> Result<()> {
        let world = self.cycle.as_ref().unwrap_or(world);
        let mut steps = Steps::new(self.shot.time);
        let mut earlier = Vec::new();
        if options.task == Task::Watch {
            // Keep the last second during the original approach. A short
            // approach stops at launch, including a fractional first frame.
            for n in 1..=HISTORY {
                if n as f64 / f64::from(HALF_FPS) > options.at {
                    break;
                }
                steps.oldest = -n;
            }
            if self.bank.is_some() {
                for index in (steps.oldest..0).step_by(STRIDE as usize) {
                    let prior = Shot {
                        time: steps.time(self.shot.moment, self.mark_origin, index),
                        ..self.shot.clone()
                    };
                    earlier.push((
                        index,
                        world.scene_with_weather(&prior, self.weather)?.air_time,
                    ));
                }
            }
        }
        if let Some(bank) = &mut self.bank {
            // Anchor on the first exposure of an uninterrupted recording,
            // including The Stillness. Offline captures can steer in one pass.
            let opening = Shot {
                time: self.shot.moment
                    + options.speed.for_view(options.gentle).rate() * options.exposure_offset(0),
                ..self.shot.clone()
            };
            let first = world.scene_with_weather(&opening, self.weather)?;
            if options.task != Task::Watch && !options.hold_shot {
                bank.start_at(first.air_time, options.stats);
                return Ok(());
            }
            let end = world.scene_with_weather(&self.shot, self.weather)?.air_time;
            steps.poses = steer_interval(
                bank,
                world,
                self.weather,
                first,
                end,
                Approach {
                    report: options.ready || options.stats,
                    earlier: &earlier,
                    rewind: self.rewind.as_mut(),
                },
            )?;
        }
        if steps.oldest < 0 {
            self.steps = Some(steps);
        }
        Ok(())
    }

    pub(super) fn play_marked(&mut self, world: &World) -> Result<()> {
        if let Some(bank) = &self.bank {
            let world = self.cycle.as_ref().unwrap_or(world);
            let air = world.scene_with_weather(&self.shot, self.weather)?.air_time;
            let history = self.rewind.get_or_insert_with(Rewind::recent_only);
            history.clear_recent();
            history.follow(bank, self.shot.time, air);
        }
        self.steps = None;
        self.mark_origin = Some(self.shot.time - self.shot.moment);
        self.crop = Default::default();
        self.paused = false;
        self.start = Instant::now();
        Ok(())
    }

    /// Draw a new, exact exposure on pause. Never attach a rounded time
    /// to pixels that were submitted while the flight was moving.
    fn pause_on_frame(&mut self, world: &World, time: f64) -> Result<bool> {
        let Some(start) = self.mark_origin else {
            return Ok(false);
        };
        let hz = f64::from(PAUSED_STEP_FPS);
        let mut frame = ((time - self.shot.moment) * hz).round() as i64;
        if self.shot.moment + frame as f64 / hz < time {
            frame += 1;
        }
        let Some(mark) = Mark::stepped(0., frame) else {
            return Ok(false);
        };
        if mark.check(self.shot.moment, self.calendar).is_err() {
            return Ok(false);
        }
        let first = self
            .rewind
            .as_ref()
            .and_then(Rewind::oldest_recent)
            .unwrap_or(self.shot.moment + start);
        self.paused = true;
        self.shot.time = self.shot.moment + mark.seconds;
        self.mark_origin = Some(mark.seconds);
        if self.bank.is_some() {
            // The next key can arrive before the first paused redraw.
            // A dropped tick on this last interval also invalidates the mark.
            self.scene(world, &self.shot.clone())?;
            if self.mark_origin.is_none() {
                return Ok(true);
            }
        }
        let mut steps = Steps::new(self.shot.time);
        for n in 1..=HISTORY {
            if steps.time(self.shot.moment, self.mark_origin, -n) < first {
                break;
            }
            // Recover just the requested pose from the last second of
            // playback. A simple pause never has to steer that second twice.
            steps.oldest = -n;
        }
        self.steps = Some(steps);
        Ok(true)
    }

    pub fn control(&mut self, world: &World, key: char) -> Result<bool> {
        if key == ' ' && self.mark_origin.is_some() {
            if self.paused {
                self.play_marked(world)?;
                return Ok(true);
            }
            let elapsed = self.elapsed_at(Instant::now(), true);
            if self.pause_on_frame(world, self.time(elapsed))? {
                return Ok(true);
            }
        }
        if !matches!(key, ',' | '.' | '<' | '>' | '⏮' | '⏭') {
            return self.direct(key, epoch);
        }
        if !self.paused {
            return Ok(false);
        }
        let steps = self.steps.get_or_insert_with(|| Steps::new(self.shot.time));
        let previous = steps.count;
        if !steps.step(key, self.bank.as_ref()) {
            return Ok(false);
        }
        let next = steps.time(self.shot.moment, self.mark_origin, steps.count);
        // Return to the nearest earlier sampled pose. Between samples,
        // advance the original simulation, including holds in The Stillness.
        if let Some(bank) = &mut self.bank
            && let Some((at, pose)) = steps.poses.iter().rev().find(|(n, _)| *n <= steps.count)
            && (steps.count < previous || *at > previous)
        {
            bank.restore(pose.clone());
            self.shot.time = steps.time(self.shot.moment, self.mark_origin, *at);
        }
        if self.shot.time != next {
            self.steer_to(world, next, false)?;
        }
        Ok(true)
    }

    pub(super) fn steer_to(&mut self, world: &World, next: f64, report: bool) -> Result<()> {
        if let Some(bank) = &mut self.bank {
            let world = self.cycle.as_ref().unwrap_or(world);
            let first = world.scene_with_weather(&self.shot, self.weather)?;
            let shot = Shot {
                time: next,
                ..self.shot.clone()
            };
            let end = world.scene_with_weather(&shot, self.weather)?.air_time;
            steer_interval(
                bank,
                world,
                self.weather,
                first,
                end,
                Approach {
                    report,
                    earlier: &[],
                    rewind: self.rewind.as_mut(),
                },
            )?;
        }
        self.shot.time = next;
        Ok(())
    }

    pub(super) fn lose_mark(&mut self) {
        self.finish_stepping();
        self.rewind = None;
    }

    pub fn finish_stepping(&mut self) {
        self.steps = None;
        self.mark_origin = None;
    }
}

struct Approach<'a> {
    report: bool,
    earlier: &'a [(i64, f64)],
    rewind: Option<&'a mut Rewind>,
}

/// A live bank drops work beyond MAX_STEPS after a stall. Advance in short
/// intervals on the original air clock so every wind sample survives.
/// Keep the bank hidden to avoid building vertex streams on the way.
fn steer_interval(
    bank: &mut Bank,
    world: &World,
    weather: Option<fjord::weather::WeatherSample>,
    mut first: Scene,
    end: f64,
    approach: Approach<'_>,
) -> Result<VecDeque<(i64, Pose)>> {
    let Approach {
        report,
        earlier,
        mut rewind,
    } = approach;
    let mut start = first.air_time;
    if let Some(history) = &rewind {
        start = history.resume(bank, start, end);
        ensure!(start <= end, "earlier pose unavailable for this flight");
    }
    let hz = f64::from(HZ);
    let steps = ((end - start) * hz).ceil() as u32;
    first.bank.fade = 1.;
    let mut past = VecDeque::new();
    // Keep the complete progress stream and ready line under one Linux pipe
    // page, even when a launcher waits for a late picture without reading.
    let mut previous = None;
    for tick in (0..steps).step_by(MAX_STEPS as usize).chain([steps]) {
        if report && steps > 0 {
            let percent = 100 * u64::from(tick) / u64::from(steps);
            if previous.replace(percent) != Some(percent) {
                eprintln!("lead={tick} total={steps}");
            }
        }
        let time = if tick == steps {
            end
        } else {
            start + f64::from(tick) / hz
        };
        // Insert samples between the usual steering ticks. Several frames
        // can share one air time while the flock is held still.
        while let Some(&(index, at)) = earlier.get(past.len())
            && (at <= time || tick == steps)
        {
            first.air_time = at;
            bank.expose(&mut first, world, weather, true)?;
            past.push_back((index, bank.pose()));
        }
        first.air_time = time;
        bank.expose(&mut first, world, weather, true)?;
        if let Some(history) = &mut rewind {
            history.remember(bank, time, end);
        }
    }
    Ok(past)
}

#[cfg(test)]
mod tests;
