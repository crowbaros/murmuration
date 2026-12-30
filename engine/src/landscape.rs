//! The snow and vegetation follow the same day across every view of the inlet.
use crate::world::{Scene, Shot};
use clap::ValueEnum;
use serde::Serialize;

#[derive(Clone, Copy, Debug, PartialEq, Eq, ValueEnum, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum Season {
    #[value(help = "Follow the date and hemisphere of the calendar sky")]
    Calendar,
    Winter,
    Spring,
    Summer,
    Autumn,
}

impl Season {
    /// The coast lags the solstices. Peak winter falls near 1 February.
    /// Use a continuous mean Gregorian year, including before the epoch.
    fn weights(self, seconds: f64, southern: bool) -> [f32; 4] {
        let phase = match self {
            Self::Winter => 0.,
            Self::Spring => 1.,
            Self::Summer => 2.,
            Self::Autumn => 3.,
            Self::Calendar => {
                let days = seconds / 86400. - 31.;
                4. * days / 365.2425 + if southern { 2. } else { 0. }
            }
        };
        let start = phase.floor();
        let index = (start as i64).rem_euclid(4) as usize;
        let t = phase - start;
        let next = (t * t * (3. - 2. * t)) as f32;
        let mut weights = [0.; 4];
        weights[index] = 1. - next;
        weights[(index + 1) % 4] = next;
        weights
    }
}

pub struct Landscape {
    season: Season,
    southern: bool,
    date: f64,
}

impl Landscape {
    pub fn new(season: Season, southern: bool, date: f64) -> Self {
        Self {
            season,
            southern,
            date,
        }
    }

    pub fn apply(&mut self, shot: &Shot, scene: &mut Scene) {
        // A directed cue can jump to a different light. Keep the land as
        // it was when we left the calendar, until we return to the sky.
        if shot.cue.is_none() {
            self.date = shot.time;
        }
        let weights = self.season.weights(self.date, self.southern);
        scene.common["uSeason"] = weights.into();
        // Snow stores some of a winter front. Melt joins the river in
        // spring. The falls, spray and optional sound all read this sample.
        // Leave the persistent weather and the steering wind alone.
        let runoff = &mut scene.common["uCoast"][0];
        if let Some(wet) = runoff.as_f64() {
            let [winter, spring, ..] = weights.map(f64::from);
            let change = (1. - wet) * (0.39 * spring - 0.49 * winter * wet);
            *runoff = (wet + change).into();
        }
    }
}

#[cfg(test)]
mod tests;
