//! A paused visit or a private export can return to an earlier pose.
//! Index poses on air time, since The Stillness can hold the same pose over
//! many different times on the film.
use crate::{
    live::{Bank, pause::Pose},
    options::{MAX_LEAD_SECONDS, PAUSED_STEP_FPS},
};
use fjord::flock::{HZ, MAX_STEPS};
use std::{
    collections::VecDeque,
    time::{Duration, Instant},
};

impl super::Flight {
    /// A replayable visit can catch up one world second. A longer absence
    /// acts like a pause for the excess. Move only the flight's anchor,
    /// never a dismissal deadline or an idle or persistent weather clock.
    pub fn redraw_elapsed(&mut self, now: Instant) -> f64 {
        if !self.paused
            && let Some((last, _)) = self.rewind.as_ref().and_then(|r| r.last_picture)
        {
            let limit = (last - self.shot.time + 1.) / self.speed().rate();
            if (now - self.start).as_secs_f64() > limit {
                self.start = now - Duration::from_secs_f64(limit.max(0.));
            }
        }
        self.elapsed_at(now, false)
    }

    // A movie advances the bank at each exposure without moving the
    // editor's time. Keep just the first pose, including interpolation
    // and roll, so the next camera starts on that same clock.
    pub fn clip_start(&self) -> Option<Pose> {
        self.bank.as_ref().map(Bank::pose)
    }

    pub fn restore_clip_start(&mut self, pose: Pose) {
        if let Some(bank) = &mut self.bank {
            bank.restore(pose);
        }
    }
}

struct Stop {
    time: f64,
    pose: Pose,
}

#[derive(Default)]
pub(super) struct Rewind {
    minutes: Vec<Stop>,
    nearby: Option<Stop>,
    recent: VecDeque<(f64, Stop)>,
    recent_only: bool,
    last_picture: Option<(f64, f64)>,
}

impl Rewind {
    pub(super) fn recent_only() -> Self {
        Self {
            recent_only: true,
            ..Self::default()
        }
    }

    pub(super) fn clear_recent(&mut self) {
        self.recent.clear();
        self.last_picture = None;
    }

    /// Advance the entire picture together. Space can reach us before the
    /// next redraw, so use this same bound for both sampling paths.
    pub(super) fn playback(&self, elapsed: f64, start: f64, rate: f64, pausing: bool) -> f64 {
        let Some((last, air)) = self.last_picture else {
            return elapsed;
        };
        // The bank normally advances one tick per 1/60 world second.
        // Around The Stillness the air clock can run up to 1.28× as fast.
        // Leave room for Space to round up to the next whole frame.
        let step = 1. / f64::from(PAUSED_STEP_FPS);
        let mut advance = f64::from(MAX_STEPS) / f64::from(HZ);
        if air != last {
            advance -= step;
        }
        if pausing {
            advance -= step;
        }
        let gap = start + elapsed * rate - last;
        if gap > advance {
            ((last - start + advance) / rate).max(0.)
        } else {
            elapsed
        }
    }

    pub(super) fn oldest_recent(&self) -> Option<f64> {
        self.recent.front().map(|(time, _)| *time)
    }

    pub(super) fn follow(&mut self, bank: &Bank, picture: f64, air: f64) {
        self.last_picture = Some((picture, air));
        self.remember(bank, air, air);
        // Eight samples per world second, with room on either side. Space
        // them on the picture clock even when the steering clock slows.
        if self
            .recent
            .back()
            .is_some_and(|(last, _)| picture < last + 0.125)
        {
            return;
        }
        if self.recent.len() == 10 {
            self.recent.pop_front();
        }
        self.recent.push_back((
            picture,
            Stop {
                time: air,
                pose: bank.pose(),
            },
        ));
    }

    pub(super) fn remember(&mut self, bank: &Bank, time: f64, end: f64) {
        if self.recent_only {
            return;
        }
        // The approach includes the launch pose and advances at most
        // MAX_STEPS ticks at a time. Keep the first pose of each minute,
        // even across multiple short approaches.
        let offset = 60. * self.minutes.len() as f64;
        if offset < MAX_LEAD_SECONDS
            && self
                .minutes
                .first()
                .is_none_or(|start| time >= start.time + offset)
        {
            self.minutes.push(Stop {
                time,
                pose: bank.pose(),
            });
        }
        // Keep one more pose about two seconds before a long approach
        // ends. Nudging a timecode back one frame is the common case.
        let remaining = end - time;
        if remaining >= 2. && remaining < 2. + f64::from(MAX_STEPS) / f64::from(HZ) {
            self.nearby = Some(Stop {
                time,
                pose: bank.pose(),
            });
        }
    }

    /// When the editor jumps ahead again, a pose beyond the current
    /// picture may already be available from the original approach.
    pub(super) fn resume(&self, bank: &mut Bank, start: f64, end: f64) -> f64 {
        let Some(stop) = self
            .minutes
            .iter()
            .chain(&self.nearby)
            .chain(self.recent.iter().map(|(_, stop)| stop))
            .filter(|stop| stop.time <= end)
            .max_by(|a, b| a.time.total_cmp(&b.time))
        else {
            return start;
        };
        if start <= end && start >= stop.time {
            return start;
        }
        bank.restore(stop.pose.clone());
        stop.time
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_running_second_keeps_only_sparse_samples_even_when_the_air_stops() {
        let mut history = Rewind::recent_only();
        let bank = Bank::new(16, 7, true).unwrap().unwrap();
        for tick in 0..1800 {
            let at = f64::from(tick) / 120.;
            history.follow(&bank, at, at.min(12.));
            assert!(history.recent.len() <= 10);
            assert!(history.oldest_recent().unwrap() <= (at - 1.).max(0.));
        }
        assert_eq!(history.recent.len(), 10);
        assert!(history.minutes.is_empty());
        assert!(history.nearby.is_none());
        history.clear_recent();
        assert!(history.oldest_recent().is_none());
    }

    #[test]
    fn the_latest_usable_stop_survives_a_jump_and_the_return() {
        let mut history = Rewind::default();
        let mut bank = Bank::new(16, 7, false).unwrap().unwrap();
        let start = 383600.;
        let end = start + 1060.3;
        for n in 0..8000 {
            let at = start + f64::from(n) * 8. / 60.;
            if at <= end {
                history.remember(&bank, at, end);
            }
        }
        assert_eq!(history.minutes.len(), 18);
        let target = end - 1. / 30.;
        let close = history.resume(&mut bank, end, target);
        assert!((1.9..2.2).contains(&(target - close)));
        let far = history.resume(&mut bank, target, start + 460.);
        assert_eq!(far, start + 420.);
        assert_eq!(history.resume(&mut bank, far, end), close);
        assert_eq!(history.resume(&mut bank, target, end), target);
        assert_eq!(history.resume(&mut bank, end, start), start);
        for n in 0..1500 {
            history.remember(&bank, start + f64::from(n), start + 1500.);
        }
        assert_eq!(history.minutes.len(), 20);
    }
}
