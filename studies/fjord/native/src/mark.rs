//! An optional point of interest in a Studio scene, measured from launch.
//! Keep the timecode notation so that even whole seconds can step by frame.
use crate::options::{MAX_LEAD_SECONDS, PAUSED_STEP_FPS};
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize)]
#[serde(transparent)]
pub struct Mark {
    clock: String,
    #[serde(skip)]
    pub seconds: f64,
}

impl Mark {
    /// A missing field leaves the time alone. An explicit null is invalid.
    pub fn read<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Option<Self>, D::Error> {
        Self::parse(&String::deserialize(input)?)
            .map(Some)
            .map_err(serde::de::Error::custom)
    }

    pub fn parse(clock: &str) -> Result<Self> {
        const FORMAT: &str = "use m:ss, m:ss.sss or m:ss:ff for a scene mark";
        let number = |text: &str, width: std::ops::RangeInclusive<usize>| {
            ensure!(
                width.contains(&text.len()) && text.bytes().all(|b| b.is_ascii_digit()),
                FORMAT
            );
            text.parse::<u32>().context(FORMAT)
        };
        let (minutes, rest) = clock.split_once(':').context(FORMAT)?;
        let minutes = number(minutes, 1..=2)?;
        let whole = |seconds: &str| -> Result<u32> {
            let seconds = number(seconds, 2..=2)?;
            ensure!(seconds < 60, FORMAT);
            Ok(minutes * 60 + seconds)
        };
        // Divide the full count once, as in Studio and the film viewers.
        let seconds = if let Some((s, frames)) = rest.split_once(':') {
            let frames = number(frames, 2..=2)?;
            ensure!(frames < PAUSED_STEP_FPS, "use a frame from 00 through 29");
            f64::from(whole(s)? * PAUSED_STEP_FPS + frames) / f64::from(PAUSED_STEP_FPS)
        } else if let Some((s, suffix)) = rest.split_once('.') {
            let ms = number(suffix, 1..=3)? * 10_u32.pow(3 - suffix.len() as u32);
            f64::from(whole(s)? * 1000 + ms) / 1000.
        } else {
            f64::from(whole(rest)?)
        };
        ensure!(seconds <= MAX_LEAD_SECONDS, "choose a mark up to 20:00");
        Ok(Self {
            clock: clock.to_owned(),
            seconds,
        })
    }

    pub fn check(&self, moment: f64, calendar: bool) -> Result<()> {
        let time = moment + self.seconds;
        ensure!(time.abs() < 1e10, "marked time out of range");
        ensure!(
            !calendar || crate::options::CALENDAR.contains(&time),
            "choose a mark from 2000 through 2099 UTC"
        );
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_mark_keeps_each_world_frame_and_millisecond() {
        for frame in 0..=36_000 {
            let clock = format!("{}:{:02}:{:02}", frame / 1800, frame / 30 % 60, frame % 30);
            let mark = Mark::parse(&clock).unwrap();
            assert_eq!(mark.seconds, f64::from(frame) / 30.);
            assert_eq!(serde_json::to_value(mark).unwrap(), clock);
        }
        for (text, expected) in [
            ("0:00", 0.),
            ("00:00.001", 0.001),
            ("0:19.5", 19.5),
            ("17:40.30", 1060.3),
            ("19:59.999", 1199.999),
            ("20:00", 1200.),
        ] {
            assert_eq!(Mark::parse(text).unwrap().seconds, expected);
        }
        for text in [
            "",
            "NaN",
            "-0:01",
            "1:02 ",
            "+1:23",
            "1:2",
            "1:60",
            "0:00.",
            "1:00.0123",
            "0:00:0",
            "0:00:30",
            "0:00.1:01",
            "0:00:00:00",
            "20:00.001",
            "20:00:01",
            "20:01",
            "000:01",
            "99:59",
            "0:00.-1",
            "0:09:０１",
        ] {
            assert!(Mark::parse(text).is_err(), "{text}");
        }
    }
}
