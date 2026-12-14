use crate::{
    frame::{Plan, View},
    options::{Layout, Options, Task, epoch},
    world::{Schedule, Shot, World},
};
use anyhow::{Result, ensure};
use std::time::Instant;

pub struct Flight {
    pub shot: Shot,
    pub detail: crate::quality::Detail,
    schedule: Schedule,
    start: Instant,
    pub paused: bool,
}

impl Flight {
    pub fn new(options: &Options, world: &World, limit: u32) -> Result<Self> {
        let schedule = world.schedule()?;
        let mut moment = if options.task == Task::Watch && options.cue.is_none() {
            epoch() * rate(options.gentle)
        } else {
            691.
        };
        if let Some(cue) = &options.cue {
            ensure!(
                schedule.cues.values().any(|c| c == cue),
                "unknown cue {cue}, choose from {}",
                schedule
                    .cues
                    .values()
                    .cloned()
                    .collect::<Vec<_>>()
                    .join(", ")
            );
            moment = *schedule.light.get(cue).unwrap_or(&moment);
        }
        moment = options.moment.unwrap_or(moment);
        let [width, height] = options.layout()?.size;
        let shot = Shot {
            width,
            height,
            moment,
            time: moment + options.at,
            cue: options.cue.clone(),
            seed: options.seed,
            locked: options.locked,
            natural: options.natural,
            reduced: options.gentle,
            dim: options.dim,
            wall: None,
            limit,
        };
        Ok(Self {
            detail: options.detail,
            shot,
            schedule,
            start: Instant::now(),
            paused: false,
        })
    }

    pub fn elapsed(&self) -> f64 {
        if self.paused {
            0.
        } else {
            self.start.elapsed().as_secs_f64()
        }
    }

    pub fn time(&self, elapsed: f64) -> f64 {
        self.shot.time + rate(self.shot.reduced) * elapsed
    }

    pub fn plan(&self, world: &World, layout: &Layout, elapsed: f64, samples: u32) -> Result<Plan> {
        let views = layout
            .panels
            .iter()
            .copied()
            .enumerate()
            .map(|(i, rect)| View::native(i, rect))
            .collect::<Vec<_>>();
        self.views(world, layout.size, &views, elapsed, samples)
    }

    pub fn views(
        &self,
        world: &World,
        size: [u32; 2],
        views: &[View],
        elapsed: f64,
        samples: u32,
    ) -> Result<Plan> {
        let [width, height] = size;
        let request = Shot {
            width,
            height,
            time: self.time(elapsed),
            ..self.shot.clone()
        };
        let mut scene = world.scene(&request)?;
        self.detail.apply(&mut scene);
        Plan::new(&scene, views, samples, self.shot.limit)
    }

    fn anchor(&mut self) {
        self.shot.time = self.time(self.elapsed());
        self.start = Instant::now();
    }

    pub fn handle(&mut self, key: char) -> bool {
        match key {
            ' ' => {
                self.anchor();
                self.paused = !self.paused;
            }
            'c' => self.shot.locked = !self.shot.locked,
            'm' => {
                self.anchor();
                self.shot.reduced = !self.shot.reduced;
            }
            'n' => self.shot.natural = !self.shot.natural,
            'd' => self.shot.dim = !self.shot.dim,
            '0' => {
                self.shot.cue = None;
                self.shot.time = epoch() * rate(self.shot.reduced);
                self.start = Instant::now();
                self.paused = false;
            }
            _ => {
                let Some(cue) = self.schedule.cues.get(&key) else {
                    return false;
                };
                self.shot.cue = Some(cue.clone());
                self.shot.moment = *self.schedule.light.get(cue).unwrap_or(&691.);
                self.shot.time = self.shot.moment;
                self.start = Instant::now();
                self.paused = false;
            }
        }
        true
    }
}

fn rate(gentle: bool) -> f64 {
    if gentle { 0.48 } else { 1.0 }
}
