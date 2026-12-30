//! Choose the shot for a live picture or a recorded frame, and mark the
//! pictures that can be replayed.
use super::Flight;
use crate::{mark::SnapshotMark, options::Options, world::Shot};

impl Flight {
    pub(super) fn frame(&self, [width, height]: [u32; 2], time: f64) -> Shot {
        let wall = if self.shot.locked || self.shot.reduced {
            self.framing.and_then(|f| f.wall([width, height]))
        } else {
            None
        };
        Shot {
            width,
            height,
            wall,
            time,
            ..self.shot.clone()
        }
    }

    pub fn picture(&self, size: [u32; 2], elapsed: f64) -> Shot {
        let mut picture = self.frame(size, self.time(elapsed));
        picture.wall = self.crop.wall(size, picture.wall);
        picture
    }

    pub fn snapshot_mark(&self) -> Option<SnapshotMark> {
        if !self.paused {
            return None;
        }
        let mark = self.stepped_mark()?;
        mark.check(self.shot.moment, self.calendar).ok()?;
        let fixed = self.shot.locked || self.shot.reduced;
        let framing = if self.crop == crate::crop::Crop::default() {
            self.framing.filter(|_| fixed)
        } else if fixed && self.framing.is_none() {
            Some(self.crop.framing()?)
        } else {
            // A moving crop or a second zoom inside an existing frame
            // cannot be reproduced by a single fixed camera.
            return None;
        };
        Some(SnapshotMark {
            mark,
            fixed,
            framing,
            dim: self.shot.dim,
            speed: self.speed,
        })
    }

    pub fn capture(&self, options: &Options, frame: u32, tap: u32) -> Shot {
        self.exposure(options, frame, options.exposure_offset(tap))
    }

    pub(super) fn exposure(&self, options: &Options, frame: u32, offset: f64) -> Shot {
        // A live trace already includes the pace of the flight. Apply speed
        // only to elapsed recording time, never twice to a world offset.
        let time = if !options.sample_at.is_empty() {
            self.shot.time + options.sample_at[frame as usize]
        } else {
            let (origin, start) = if options.from_launch {
                (options.replay_time.unwrap_or(self.shot.moment), options.at)
            } else {
                (self.shot.time, 0.)
            };
            // A mark uses 1/6000 s units. Subdivide each by the frame
            // rate so every playback speed adds a whole number of ticks.
            // Divide once before adding the inlet clock, as at launch.
            let speed = self.speed();
            let ticks = f64::from(crate::mark::TICKS);
            let hz = ticks * f64::from(options.fps);
            let advance = f64::from(frame) * (ticks / 1000.) * f64::from(speed.permille());
            let first = (start * hz).round();
            let elapsed = if first / hz == start {
                (first + advance) / hz
            } else {
                // --at can specify a time between ticks. Keep it exact.
                start + advance / hz
            };
            origin + (elapsed + speed.rate() * offset)
        };
        self.frame([self.shot.width, self.shot.height], time)
    }
}
