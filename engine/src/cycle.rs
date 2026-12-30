//! Replay the weather of a first visit followed by time away. No wall clock,
//! checkpoint file or private weather history is needed to direct this flight.
use crate::{
    flock::Flock,
    weather::{STEP_HZ, TICK_STEPS, WeatherSample, WeatherState},
};
use anyhow::Result;

/// A minute-by-minute guide for Studio. Only the seed enters this path.
/// Keep the original 16-bit channels so a readout can be checked against
/// the corresponding whole-minute checkpoint without a rounding tolerance.
pub fn forecast(seed: u32) -> Vec<crate::weather::Weather> {
    let mut state = WeatherState::climate(seed, 0);
    (0..=crate::weather::CATCH_UP_TICKS)
        .map(|_| {
            let front = state.current();
            state.advance_steps(u64::from(TICK_STEPS));
            front
        })
        .collect()
}

/// Choose a feeding run once, before the flock lifts. When rain has eased
/// but the banks are still wet, come from the other side of the inlet.
/// Neither an advancing front nor a camera change may respawn a flying bird.
pub fn departure(seed: u32, front: WeatherSample) -> Result<u32> {
    if front.rain > 0.18 || front.wetness - front.rain < 0.24 {
        return Ok(seed);
    }
    // Only the route seed chooses the direction. A one-bird probe uses the
    // actual launch code without creating worker threads or another big flock.
    let west = |seed: u32| -> Result<bool> {
        Ok(Flock::rising(1, seed.into())?.birds()[0].velocity[0] < 0.)
    };
    let original = west(seed)?;
    for offset in 1..=16 {
        let candidate = seed.wrapping_add(offset);
        if west(candidate)? != original {
            return Ok(candidate);
        }
    }
    // Extremely long runs of equal headings are possible. Route 0
    // starts east, route 1 west. Keep the search bounded at launch.
    Ok(if original { 0 } else { 1 })
}

pub struct Cycle {
    seed: u32,
    start: f64,
    // A seek may be the first request. Finish the absence once so that
    // exposure time can never cause a longer absence and a different front.
    arrival: WeatherState,
}

impl Cycle {
    pub fn new(seed: u32, minutes_away: u16, moment: f64) -> Self {
        let mut arrival = WeatherState::climate(seed, 0);
        arrival.advance_steps(u64::from(minutes_away) * u64::from(TICK_STEPS));
        Self {
            seed,
            start: moment - f64::from(minutes_away) * 60.,
            arrival,
        }
    }

    /// Switching to a directed light changes the inlet clock, not the air.
    pub fn shift(&mut self, jump: f64) {
        self.start += jump;
    }

    pub fn at(&self, time: f64) -> WeatherSample {
        let hz = STEP_HZ as f64;
        let steps = (time - self.start) * hz;
        // A camera or steering tick can lie within a few ulps of a step at
        // the limit of the inlet clock. Snap only around those boundaries.
        let error = (time.abs().max(self.start.abs()) * f64::EPSILON * hz * 4.).max(1e-7);
        let steps = (steps + error) as u64;
        let first = self.arrival.tick() * u64::from(TICK_STEPS);
        let mut sample = if steps < first {
            // Seeking back before launch can reveal earlier weather, but
            // cannot borrow from a visitor's private record.
            WeatherState::climate(self.seed, 0)
        } else {
            self.arrival.clone()
        };
        sample.advance_steps(steps - sample.tick() * u64::from(TICK_STEPS));
        sample.sample()
    }
}

#[cfg(test)]
mod tests;
