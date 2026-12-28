//! A private export session can return to an earlier point in its approach.
//! Index poses on air time, since The Stillness can hold the same pose over
//! many different times on the film.
use crate::{
    live::{Bank, pause::Pose},
    options::MAX_LEAD_SECONDS,
};
use fjord::flock::{HZ, MAX_STEPS};

struct Stop {
    time: f64,
    pose: Pose,
}

#[derive(Default)]
pub(super) struct Rewind {
    minutes: Vec<Stop>,
    nearby: Option<Stop>,
}

impl Rewind {
    pub(super) fn remember(&mut self, bank: &Bank, time: f64, end: f64) {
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
