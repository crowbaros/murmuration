//! Short-lived samples of a rising bank for frame stepping.
use super::{Bird, Flock, STAGGER_ABOVE};

/// Both sides of the interpolation interval. This never leaves the process.
#[derive(Clone)]
pub struct Pose {
    previous: Vec<Bird>,
    current: Vec<Bird>,
    tick: u64,
    phase: u32,
}

impl Flock {
    /// Save a pose for this same rising bank. In a rising bank the next
    /// tick rebuilds the grid and every steering vector from scratch.
    pub fn rising_pose(&self) -> Pose {
        assert!(self.route.is_some() && self.current.len() <= STAGGER_ABOVE);
        Pose {
            previous: self.previous.clone(),
            current: self.current.clone(),
            tick: self.tick,
            phase: self.phase,
        }
    }

    /// Restore a pose on its original bank, keeping the lanes and workers.
    pub fn restore_rising(&mut self, pose: Pose) {
        assert!(self.route.is_some() && self.current.len() == pose.current.len());
        self.previous = pose.previous;
        self.current = pose.current;
        self.tick = pose.tick;
        self.phase = pose.phase;
    }
}
