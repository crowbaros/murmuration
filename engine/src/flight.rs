mod capture;
mod clock;
mod direct;
mod rewind;
mod scene;
mod steps;

use crate::{
    options::{Options, Task, Weather, epoch},
    speed::Speed,
    world::{Schedule, Shot, World},
};
use anyhow::Result;
use clock::automatic_clock;
use std::time::{Duration, Instant};

pub struct Flight {
    pub shot: Shot,
    pub detail: crate::quality::Detail,
    schedule: Schedule,
    speed: Speed,
    speed_limit: Speed,
    calendar: bool,
    cycle: Option<World>,
    soft_light: bool,
    landscape: Option<crate::landscape::Landscape>,
    framing: Option<crate::framing::Framing>,
    pub crop: crate::crop::Crop,
    bank: Option<crate::live::Bank>,
    /// Elapsed time and fixed steps for the most recent steering exposure.
    pub steering_timing: Option<(Duration, u64)>,
    arrival: Option<crate::world::Arrival>,
    steps: Option<steps::Steps>,
    rewind: Option<rewind::Rewind>,
    mark_origin: Option<f64>,
    start: Instant,
    pub paused: bool,
    pub weather: Option<fjord::weather::WeatherSample>,
}

impl Flight {
    pub fn new(options: &Options, world: &World, limit: u32) -> Result<Self> {
        Self::visit(options, world, limit, None)
    }

    pub fn visit(
        options: &Options,
        world: &World,
        limit: u32,
        air: Option<fjord::weather::WeatherSample>,
    ) -> Result<Self> {
        Self::with_clock(options, world, limit, air, epoch)
    }

    fn with_clock(
        options: &Options,
        world: &World,
        limit: u32,
        saved: Option<fjord::weather::WeatherSample>,
        clock: impl FnOnce() -> f64,
    ) -> Result<Self> {
        let schedule = world.schedule()?;
        let mut flock_seed = options.seed;
        let calendar = options.sky.is_some();
        let moment = if let Some(cue) = &options.cue {
            options.moment.unwrap_or(schedule.cue_moment(cue)?)
        } else if let Some(moment) = options.moment {
            moment
        } else if calendar {
            clock()
        } else if options.task == Task::Watch {
            let now = clock();
            if options.desktop_v1 {
                // Choose the bank once per visit. A restart in the same calendar
                // minute keeps its course, even if the new visit is gentler.
                // Leave the sky, other flights and weather checkpoint on their seed.
                let minute = (now / 60.).floor() as i64;
                flock_seed = flock_seed.wrapping_add(minute as u32);
            }
            automatic_clock(now, options.gentle)
        } else {
            691.
        };
        let cycle = options
            .weather_minute
            .map(|minute| fjord::cycle::Cycle::new(options.seed, minute, moment));
        if options.flock > 0
            && let Some(front) = saved.or_else(|| cycle.as_ref().map(|cycle| cycle.at(moment)))
        {
            flock_seed = fjord::cycle::departure(flock_seed, front)?;
        }
        let [width, height] = options.layout()?.size;
        let shot = Shot {
            width,
            height,
            moment,
            time: options.replay_time.unwrap_or(moment) + options.at,
            cue: options.allowed_cue(),
            seed: options.seed,
            locked: options.locked,
            natural: options.natural,
            exclude: options.exclude.clone(),
            reduced: options.gentle,
            dim: options.dim,
            wall: None,
            portrait_area: options.portrait_area,
            limit,
        };
        let arrival = if options.idle
            && options.flock > 0
            && options.replay.is_none()
            && options.cue.is_none()
            && !calendar
            && !shot.locked
            && !shot.reduced
        {
            world.arrival(&shot)?
        } else {
            None
        };
        let mut flight = Self {
            arrival,
            steps: None,
            rewind: options.hold_shot.then(rewind::Rewind::default),
            mark_origin: options.snapshot_mark.then_some(options.at),
            detail: options.detail,
            shot,
            schedule,
            speed: options.speed,
            speed_limit: options.speed,
            calendar,
            cycle: cycle.map(|cycle| world.for_cycle(cycle)),
            soft_light: options.soft_light,
            landscape: options.season.map(|season| {
                crate::landscape::Landscape::new(season, world.southern_sky(), moment)
            }),
            framing: options.framing,
            crop: crate::crop::Crop::default(),
            bank: crate::live::Bank::new(options.flock, flock_seed, options.task == Task::Watch)?,
            steering_timing: options.diagnostics.as_ref().map(|_| Default::default()),
            start: Instant::now(),
            paused: options.paused,
            weather: match options.weather {
                Some(Weather::Steady(front)) => Some(front.sample()),
                Some(Weather::Changing | Weather::Cycle) => None,
                None => saved,
            },
        };
        if options.from_launch && (options.at > 0. || options.hold_shot)
            || options.snapshot_mark && flight.bank.is_some()
        {
            // Start a replayable bank on the opening, before the first
            // Wayland callback can shift its wind samples.
            flight.approach(world, options)?;
        }
        if options.snapshot_mark && !flight.paused {
            flight.play_marked(world)?;
        }
        Ok(flight)
    }

    /// Every view uses the same origin, including during The Stillness.
    pub fn reframe(&mut self, options: &Options, world: &World, limit: u32) -> Result<()> {
        let next = self.shot.moment + options.at;
        if next != self.shot.time {
            self.steer_to(world, next, options.stats)?;
        }
        if !options.hold_shot {
            self.rewind = None;
        }
        [self.shot.width, self.shot.height] = options.layout()?.size;
        self.shot.limit = limit;
        self.shot.locked = options.locked;
        self.framing = options.framing;
        Ok(())
    }

    pub fn steering_tick(&self) -> u64 {
        self.bank.as_ref().map_or(0, crate::live::Bank::tick)
    }

    pub fn instances(&self) -> &[u8] {
        self.bank
            .as_ref()
            .map_or(&[], |bank| bank.instances.as_slice())
    }
}

#[cfg(test)]
mod tests;
