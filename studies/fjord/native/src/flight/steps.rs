//! Steer a hidden approach and step through a paused flight.
use super::{Flight, rewind::Rewind};
use crate::{
    live::{Bank, pause::Pose},
    mark::Mark,
    options::{Options, PAUSED_BACK_FRAMES, PAUSED_STEP_FPS, Task, epoch},
    world::{Scene, Shot, World},
};
use anyhow::{Result, ensure};
use fjord::flock::{HZ, MAX_STEPS};
use std::collections::VecDeque;

pub(super) struct Steps {
    origin: f64,
    count: i64,
    past: VecDeque<Option<Pose>>,
}

impl Steps {
    fn new(origin: f64) -> Self {
        Self {
            origin,
            count: 0,
            past: VecDeque::new(),
        }
    }

    // Count from one origin. Adding a rounded fraction at each press
    // drifts at large calendar times. Use the exact launch offset whenever
    // the picture can be shared, just as when replaying a marked scene.
    fn time(&self, moment: f64, mark: Option<f64>, count: i64) -> f64 {
        if let Some(at) = mark.and_then(|at| Mark::stepped(at, count)) {
            moment + at.seconds
        } else {
            self.origin + count as f64 / f64::from(PAUSED_STEP_FPS)
        }
    }
}

impl Flight {
    pub(super) fn stepped_mark(&self) -> Option<Mark> {
        Mark::stepped(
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
            for n in (1..=PAUSED_BACK_FRAMES).rev() {
                if f64::from(n) / f64::from(PAUSED_STEP_FPS) > options.at {
                    continue;
                }
                if self.bank.is_none() {
                    steps.past.push_back(None);
                    continue;
                }
                let prior = Shot {
                    time: steps.time(self.shot.moment, self.mark_origin, -i64::from(n)),
                    ..self.shot.clone()
                };
                earlier.push(world.scene_with_weather(&prior, self.weather)?.air_time);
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
            steps.past = steer_interval(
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
        if !steps.past.is_empty() {
            self.steps = Some(steps);
        }
        Ok(())
    }

    pub fn control(&mut self, world: &World, key: char) -> Result<bool> {
        if !matches!(key, ',' | '.') {
            return self.direct(key, epoch);
        }
        if !self.paused {
            return Ok(false);
        }
        let steps = self.steps.get_or_insert_with(|| Steps::new(self.shot.time));
        if key == ',' {
            let Some(previous) = steps.past.pop_back() else {
                return Ok(false);
            };
            if let Some(pose) = previous {
                self.bank
                    .as_mut()
                    .expect("pose belongs to this bank")
                    .restore(pose);
            }
            steps.count -= 1;
            self.shot.time = steps.time(self.shot.moment, self.mark_origin, steps.count);
        } else {
            if steps.past.len() == PAUSED_BACK_FRAMES as usize {
                steps.past.pop_front();
            }
            steps.past.push_back(self.bank.as_ref().map(Bank::pose));
            steps.count += 1;
            let next = steps.time(self.shot.moment, self.mark_origin, steps.count);
            // Keys can arrive in batches. Steer every interval, even when
            // we don't draw until after several changes of direction.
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

    pub fn finish_stepping(&mut self) {
        self.steps = None;
        self.mark_origin = None;
    }
}

struct Approach<'a> {
    report: bool,
    earlier: &'a [f64],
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
) -> Result<VecDeque<Option<Pose>>> {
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
        while let Some(&at) = earlier.get(past.len())
            && (at <= time || tick == steps)
        {
            first.air_time = at;
            bank.expose(&mut first, world, weather, true)?;
            past.push_back(Some(bank.pose()));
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
