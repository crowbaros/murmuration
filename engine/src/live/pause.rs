//! Keep the interpolation clock and both roll samples with the birds.
use super::{Bank, Roll};
use anyhow::Result;
use fjord::{
    flock::HZ,
    weather::WeatherSample,
    world::{Scene, World},
};

#[derive(Clone)]
pub struct Pose {
    birds: fjord::flock::pause::Pose,
    rolls: Vec<Roll>,
    origin: Option<f64>,
    fraction: f64,
}

impl Bank {
    /// Skipping a backlog or reanchoring changes the first wind sample.
    pub fn origin(&self) -> Option<f64> {
        self.origin
    }

    pub fn pose(&self) -> Pose {
        Pose {
            birds: self.flock.rising_pose(),
            rolls: self.rolls.clone(),
            origin: self.origin,
            fraction: self.fraction,
        }
    }

    /// Paused and recorded frames have an exact exposure time. As the flock
    /// slows into The Stillness, two different frames can be closer than
    /// the live clock's tolerance for a duplicate redraw. Interpolate the
    /// later exposure from its own time on the same pair of steering ticks.
    /// Leave the fraction in place for a seek or camera reanchor.
    /// Return the steps actually performed, including the first look-ahead.
    pub fn expose(
        &mut self,
        scene: &mut Scene,
        world: &World,
        weather: Option<WeatherSample>,
        paused: bool,
    ) -> Result<u64> {
        if (paused || !self.watch)
            && let Some(origin) = self.origin
            && (scene.air_time - origin) * f64::from(HZ) > self.tick() as f64 + self.fraction
        {
            self.fraction = 0.;
        }
        let before = self.flock.tick();
        self.append(scene, world, weather)?;
        Ok(self.flock.tick() - before)
    }

    pub fn restore(&mut self, pose: Pose) {
        self.flock.restore_rising(pose.birds);
        self.rolls = pose.rolls;
        self.origin = pose.origin;
        self.fraction = pose.fraction;
        // Rebuild for the requested camera, light and state of the flock.
        self.instances.clear();
    }
}
