use super::Flight;
use crate::{
    frame::{Plan, View},
    options::Options,
    world::{Scene, Shot, World},
};
use anyhow::Result;
use std::time::{Duration, Instant};

impl Flight {
    /// The listener follows the near birds, weather and water at the centre
    /// of the shutter. It must never step the distant steering flock.
    pub fn listen(&mut self, world: &World, options: &Options, frame: u32) -> Result<Scene> {
        let picture = self.exposure(options, frame, 0.);
        self.scenery(world, &picture)
    }

    fn scenery(&mut self, world: &World, request: &Shot) -> Result<Scene> {
        let world = self.cycle.as_ref().unwrap_or(world);
        let mut scene = world.scene_with_weather(request, self.weather)?;
        if self.soft_light {
            crate::soft_light::apply(&mut scene);
        }
        if let Some(landscape) = &mut self.landscape {
            landscape.apply(request, &mut scene);
        }
        if let Some(arrival) = &self.arrival {
            arrival.append(&mut scene);
        }
        Ok(scene)
    }

    pub fn scene(&mut self, world: &World, request: &Shot) -> Result<Scene> {
        let mut scene = self.scenery(world, request)?;
        if let Some(bank) = &mut self.bank {
            let world = self.cycle.as_ref().unwrap_or(world);
            let origin = bank.origin();
            let start = self.steering_timing.map(|_| Instant::now());
            let steps = bank.expose(&mut scene, world, self.weather, self.paused)?;
            self.steering_timing = start.map(|start| (start.elapsed(), steps));
            if self.mark_origin.is_some() {
                if origin != bank.origin()
                    || !self.paused
                        && request.time > self.shot.moment + crate::options::MAX_LEAD_SECONDS
                {
                    self.lose_mark();
                } else if !self.paused
                    && let Some(history) = &mut self.rewind
                {
                    history.follow(bank, request.time, scene.air_time);
                }
            }
        }
        Ok(scene)
    }

    pub fn views(
        &mut self,
        world: &World,
        request: &Shot,
        views: &[View],
        samples: u32,
    ) -> Result<(Plan, Scene)> {
        let (plan, scene, _, _) = self.views_timed(world, request, views, samples)?;
        Ok((plan, scene))
    }

    pub fn views_timed(
        &mut self,
        world: &World,
        request: &Shot,
        views: &[View],
        samples: u32,
    ) -> Result<(Plan, Scene, Duration, Duration)> {
        let started = Instant::now();
        let mut scene = self.scene(world, request)?;
        let scene_time = started.elapsed();
        self.detail.apply(&mut scene);
        let planned = Instant::now();
        let plan = Plan::new(&scene, views, self.detail.samples(samples), self.shot.limit)?;
        Ok((plan, scene, scene_time, planned.elapsed()))
    }
}
