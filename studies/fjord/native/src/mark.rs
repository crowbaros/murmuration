//! An optional point of interest in a Studio scene, measured from launch.
//! Keep the timecode notation so that even whole seconds can step by frame.
use crate::options::{MAX_LEAD_SECONDS, PAUSED_STEP_FPS};
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(transparent)]
pub struct Mark {
    clock: String,
    #[serde(skip)]
    pub seconds: f64,
}

/// Only the choices that can change while finding a frame. The launcher
/// already has the opening. Never send a clock, checkpoint or panel name.
#[derive(PartialEq, Serialize)]
pub struct SnapshotMark {
    pub mark: Mark,
    pub fixed: bool,
    pub framing: Option<crate::framing::Framing>,
    pub dim: bool,
    pub speed: crate::speed::Speed,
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
        Self::check_at(moment, self.seconds, calendar)
    }

    pub fn check_at(moment: f64, offset: f64, calendar: bool) -> Result<()> {
        let time = moment + offset;
        ensure!(time.abs() < 1e10, "marked time out of range");
        ensure!(
            !calendar || crate::options::CALENDAR.contains(&time),
            "choose a mark from 2000 through 2099 UTC"
        );
        Ok(())
    }

    /// A millisecond and a frame share a grid of 3,000 divisions per
    /// second. A step from a millisecond may land between both notations.
    /// Never round the bird into a neighbouring picture.
    pub fn stepped(start: f64, count: i64) -> Option<Self> {
        let base = (start * 3000.).round() as u32;
        if f64::from(base) / 3000. != start {
            return None;
        }
        let units = base.checked_add_signed(i32::try_from(count).ok()?.checked_mul(100)?)?;
        if f64::from(units) / 3000. > MAX_LEAD_SECONDS {
            return None;
        }
        let minutes = units / 180_000;
        let seconds = units / 3000 % 60;
        let clock = if units.is_multiple_of(100) {
            format!(
                "{minutes}:{seconds:02}:{:02}",
                units / 100 % PAUSED_STEP_FPS
            )
        } else if units.is_multiple_of(3) {
            format!("{minutes}:{seconds:02}.{:03}", units / 3 % 1000)
        } else {
            return None;
        };
        Some(Self {
            clock,
            seconds: f64::from(units) / 3000.,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stepping_never_rounds_an_unrepresentable_mark() {
        for frame in 0_u32..=36_000 {
            let start = f64::from(frame) / 30.;
            let end = Mark::stepped(start, 36_000 - i64::from(frame)).unwrap();
            assert_eq!(end.clock, "20:00:00");
            let zero = Mark::stepped(start, -i64::from(frame)).unwrap();
            assert_eq!(zero.clock, "0:00:00");
            assert!(Mark::stepped(start, -i64::from(frame) - 1).is_none());
            let now = Mark::stepped(start, 0).unwrap();
            assert_eq!(Mark::parse(&now.clock).unwrap().seconds, start);
        }
        assert_eq!(Mark::stepped(0.001, 0).unwrap().clock, "0:00.001");
        assert!(Mark::stepped(0.001, 1).is_none());
        assert!(Mark::stepped(0.001, 2).is_none());
        assert_eq!(Mark::stepped(0.001, 3).unwrap().clock, "0:00.101");
        assert!(Mark::stepped(0.0001, 0).is_none());
        assert!(Mark::stepped(1200., 1).is_none());
        assert!(Mark::stepped(0., i64::MAX).is_none());
        assert!(Mark::stepped(0., i64::MIN).is_none());
        assert!(Mark::stepped(0.101, -1).is_none());
        assert!(Mark::stepped(0.101, -2).is_none());
        assert_eq!(Mark::stepped(0.101, -3).unwrap().clock, "0:00.001");
    }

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
