use super::Flight;
use crate::speed::Speed;
use std::time::Instant;

impl Flight {
    pub fn elapsed(&self) -> f64 {
        self.elapsed_at(Instant::now(), false)
    }

    pub(super) fn elapsed_at(&self, now: Instant, pausing: bool) -> f64 {
        if self.paused {
            return 0.;
        }
        let elapsed = (now - self.start).as_secs_f64();
        match &self.rewind {
            Some(history) => {
                history.playback(elapsed, self.shot.time, self.speed().rate(), pausing)
            }
            None => elapsed,
        }
    }

    pub fn speed(&self) -> Speed {
        self.speed.for_view(self.shot.reduced)
    }

    pub fn time(&self, elapsed: f64) -> f64 {
        self.shot.time + self.speed().rate() * elapsed
    }

    pub(super) fn anchor(&mut self) {
        self.shot.time = self.time(self.elapsed());
        self.start = Instant::now();
    }
}

// Gentle has its own inlet clock. A speed limit only stretches elapsed
// time, so a slower visit opens under the very same light.
pub(super) fn automatic_clock(now: f64, gentle: bool) -> f64 {
    now * Speed::default().for_view(gentle).rate()
}
