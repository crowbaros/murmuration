//! Apply a key to the flight.
use super::{Flight, clock::automatic_clock};
#[cfg(test)]
use crate::options::epoch;
use crate::world::Shot;
use anyhow::Result;
use std::time::Instant;

impl Flight {
    #[cfg(test)]
    pub fn handle(&mut self, key: char) -> bool {
        self.direct(key, epoch).unwrap()
    }

    pub(super) fn direct(&mut self, key: char, clock: impl FnOnce() -> f64) -> Result<bool> {
        let jump = key == '0' || self.schedule.cues.contains_key(&key);
        // A camera change leaves the air clock alone. Reanchoring a
        // replayable flock here would discard the time since the last draw.
        let redirect = jump || matches!(key, 'n' | 'm') || key == 'c' && self.mark_origin.is_none();
        let old_time = self.time(self.elapsed());
        let before = (redirect && self.cycle.is_some()).then(|| Shot {
            time: old_time,
            ..self.shot.clone()
        });
        match key {
            ' ' => {
                self.anchor();
                self.paused = !self.paused;
            }
            '[' | ']' => {
                let seconds = if key == '[' { -30. } else { 30. };
                self.anchor();
                self.shot.time = self.time(seconds);
            }
            '↑' | '↓' => {
                let changed = self
                    .speed
                    .step(key == '↑', self.speed_limit, self.shot.reduced);
                if changed == self.speed {
                    return Ok(false);
                }
                self.anchor();
                self.speed = changed;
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
                self.shot.time = automatic_clock(clock(), self.shot.reduced && !self.calendar);
                self.start = Instant::now();
                self.paused = false;
            }
            _ => {
                let Some(cue) = self.schedule.cues.get(&key) else {
                    return Ok(false);
                };
                if crate::world::Spectacle::excluded(cue, &self.shot.exclude) {
                    return Ok(false);
                }
                self.shot.cue = Some(cue.clone());
                self.shot.moment = *self.schedule.light.get(cue).unwrap_or(&691.);
                self.shot.time = self.shot.moment;
                self.start = Instant::now();
                self.paused = false;
            }
        }
        // A seek or a change of direction changes the flight's history.
        if !matches!(key, 'c' | 'd' | '↑' | '↓') {
            self.lose_mark();
        }
        if let (Some(before), Some(world)) = (before, &mut self.cycle) {
            // A change of direction can enter or leave The Stillness. Compare
            // the two directions at the instant of the key, before the new
            // shot starts moving. Only a deliberate seek moves the front.
            let after = Shot {
                time: if jump { self.shot.time } else { old_time },
                ..self.shot.clone()
            };
            let previous = world.scene(&before)?.air_time;
            let current = world.scene(&after)?.air_time;
            world.shift_cycle(current - previous);
        }
        if !self.paused {
            self.crop = crate::crop::Crop::default();
        }
        if (redirect || matches!(key, '[' | ']'))
            && let Some(bank) = &mut self.bank
        {
            bank.reanchor();
        }
        Ok(true)
    }
}
