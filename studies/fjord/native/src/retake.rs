//! One private pipe for views of the same flight, in order from launch.
use crate::{
    framing::Framing,
    mark::Mark,
    options::{Options, Task, parse_size},
};
use anyhow::{Result, anyhow, ensure};
use serde::Deserialize;
use std::{io::BufRead, path::PathBuf};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct View {
    size: String,
    locked: bool,
    framing: Option<Framing>,
    output: PathBuf,
    seconds: Option<u32>,
    #[serde(default, deserialize_with = "Mark::read")]
    advance_to: Option<Mark>,
}

pub fn next(options: &mut Options, input: impl BufRead) -> Result<bool> {
    const LIMIT: u64 = 8192;
    let mut line = Vec::new();
    if input.take(LIMIT + 1).read_until(b'\n', &mut line)? == 0 {
        return Ok(false);
    }
    ensure!(
        line.len() <= LIMIT as usize && line.last() == Some(&b'\n'),
        "expected a complete camera request up to 8 KiB"
    );
    let view: View =
        serde_json::from_slice(&line).map_err(|_| anyhow!("invalid request for a held shot"))?;
    ensure!(view.output.is_absolute(), "choose an absolute local path");
    if let Some(mark) = view.advance_to {
        ensure!(
            mark.seconds > options.at,
            "choose a later time for this flight"
        );
        if let Some(moment) = options.moment {
            mark.check(moment, options.sky.is_some())?;
        }
        options.at = mark.seconds;
    }
    options.size = Some(parse_size(&view.size)?);
    options.locked = view.locked;
    options.framing = view.framing;
    if let Some(seconds) = view.seconds {
        ensure!((1..=30).contains(&seconds), "choose 1 to 30 seconds");
        // A movie advances the bank, so it always ends the session.
        options.hold_shot = false;
        options.task = Task::Record;
        options.fps = 30;
        options.frames = 30 * seconds;
        options.mp4 = Some(view.output);
    } else {
        ensure!(
            view.output
                .extension()
                .is_some_and(|ext| ext.eq_ignore_ascii_case("png")),
            "use a .png destination"
        );
        options.output = view.output;
    }
    options.check()?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{flight::Flight, world::World};
    use clap::Parser;
    use serde_json::{Value, json};

    fn opening() -> Options {
        let opts = Options::try_parse_from([
            "fjord",
            "still",
            "--weather",
            "rain",
            "--hold-shot",
            "--from-launch",
            "--flock",
            "16",
            "--at",
            "1.125",
            "--speed",
            "25",
            "--moment",
            "165900",
        ])
        .unwrap();
        opts.check().unwrap();
        opts
    }

    fn view() -> Value {
        json!({"size":"320x180","locked":true,"framing":[160,60,70],"output":"/picture.png"})
    }

    #[test]
    fn only_complete_bounded_requests_can_move_the_camera() {
        let valid = view().to_string();
        assert!(!next(&mut opening(), &b""[..]).unwrap());
        assert!(next(&mut opening(), valid.as_bytes()).is_err());
        for (len, ok) in [(8191, true), (8192, false)] {
            let line = format!("{valid:<len$}\n");
            assert_eq!(next(&mut opening(), line.as_bytes()).is_ok(), ok);
        }
        for (key, value) in [
            ("at", json!(0)),
            ("seed", json!(12)),
            ("moment", json!("now")),
            ("pack", json!("other")),
            ("location", json!("private")),
            ("weather", json!("mist")),
            ("size", json!("0x180")),
            ("size", json!("9000x9000")),
            ("locked", json!(false)),
            ("framing", json!([201, 60, 70])),
            ("output", json!("relative.png")),
            ("output", json!("/movie.mp4")),
            ("seconds", json!(2)),
        ] {
            let mut invalid = view();
            invalid[key] = value;
            let line = format!("{invalid}\n");
            let err = next(&mut opening(), line.as_bytes()).unwrap_err();
            assert!(!format!("{err:#}").contains("private"));
        }
        for seconds in [0, 31] {
            let mut invalid = view();
            invalid["seconds"] = seconds.into();
            invalid["output"] = "/movie.mp4".into();
            assert!(next(&mut opening(), format!("{invalid}\n").as_bytes()).is_err());
        }
    }

    #[test]
    fn only_later_world_times_can_extend_an_approach() {
        let line = |when: Value| {
            let mut request = view();
            request["advance_to"] = when;
            format!("{request}\n")
        };
        for when in [
            json!("0:01.124"),
            json!("0:01.125"),
            json!("20:00:01"),
            json!("0:01:30"),
            json!("2"),
            json!(2),
            json!(null),
        ] {
            assert!(
                next(&mut opening(), line(when.clone()).as_bytes()).is_err(),
                "{when}"
            );
        }
        let mut opts = opening();
        for (when, at) in [
            ("0:01.126", 1.126),
            ("0:01:04", 34. / 30.),
            ("17:40:09", 1060.3),
            ("20:00", 1200.),
        ] {
            assert!(next(&mut opts, line(json!(when)).as_bytes()).unwrap());
            assert_eq!(opts.at, at);
        }
        let mut end = opening();
        end.sky = Some(crate::sky::Sky::Fjord);
        end.moment = Some(crate::options::CALENDAR.end - 2.);
        assert!(next(&mut end, line(json!("0:02")).as_bytes()).is_err());
    }

    #[test]
    fn later_views_match_separate_approaches_through_a_hold_and_a_front() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for cue in [None, Some("still"), Some("narrows")] {
            let mut options = opening();
            options.cue = cue.map(String::from);
            options.weather = Some(crate::options::Weather::Cycle);
            options.weather_minute = Some(160);
            options.moment = if cue.is_some() { None } else { Some(165900.) };
            let mut held = Flight::new(&options, &world, 8192).unwrap();
            let first = held.capture(&options, 0, 0);
            held.scene(&world, &first).unwrap();
            for (i, when) in ["0:08:03", "0:09.1", "0:09:04", "0:19.5", "1:00", "1:56:01"]
                .iter()
                .enumerate()
            {
                let mut request = view();
                request["advance_to"] = json!(when);
                if i % 2 == 1 {
                    request["locked"] = json!(false);
                    request.as_object_mut().unwrap().remove("framing");
                }
                if i == 5 {
                    request["seconds"] = json!(1);
                    request["output"] = json!("/clip.mp4");
                }
                assert!(next(&mut options, format!("{request}\n").as_bytes()).unwrap());
                held.reframe(&options, &world, 8192).unwrap();
                let mut fresh = Flight::new(&options, &world, 8192).unwrap();
                for frame in 0..options.frame_count() {
                    let a = held.capture(&options, frame, 0);
                    let b = fresh.capture(&options, frame, 0);
                    assert_eq!(a.time, b.time);
                    let live = held.scene(&world, &a).unwrap();
                    let replay = fresh.scene(&world, &b).unwrap();
                    assert_eq!(live.air_time, replay.air_time);
                    assert_eq!(live.common, replay.common);
                    assert_eq!(held.steering_tick(), fresh.steering_tick());
                    assert!(
                        held.instances() == fresh.instances(),
                        "{cue:?} {when} frame {frame}"
                    );
                }
            }
        }
    }

    #[test]
    fn the_same_bank_survives_two_cameras_and_matches_a_fresh_clip() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut options = opening();
        let mut held = Flight::new(&options, &world, 8192).unwrap();
        let picture = held.capture(&options, 0, 0);
        held.scene(&world, &picture).unwrap();
        let tick = held.steering_tick();
        assert!(tick > 0);
        let requests = format!(
            "{}\n{}\n{}\n",
            view(),
            json!({"size":"1080x1920","locked":false,"output":"/portrait.png"}),
            json!({"size":"1920x1080","locked":true,"framing":[175,12,72],
                "seconds":1,"output":"/clip.mp4"})
        );
        let mut pipe = requests.as_bytes();
        for i in 0..3 {
            assert!(next(&mut options, &mut pipe).unwrap());
            held.reframe(&options, &world, 8192).unwrap();
            assert_eq!(held.steering_tick(), tick);
            let mut fresh = Flight::new(&options, &world, 8192).unwrap();
            assert_eq!(options.hold_shot, i != 2);
            assert_eq!(options.frame_count(), if i == 2 { 30 } else { 1 });
            for frame in 0..options.frame_count() {
                let a = held.capture(&options, frame, 0);
                let b = fresh.capture(&options, frame, 0);
                assert_eq!(
                    serde_json::to_value(&a).unwrap(),
                    serde_json::to_value(&b).unwrap()
                );
                held.scene(&world, &a).unwrap();
                fresh.scene(&world, &b).unwrap();
                assert_eq!(held.steering_tick(), fresh.steering_tick());
                assert!(!held.instances().is_empty());
                assert_eq!(held.instances(), fresh.instances());
            }
        }
        assert!(pipe.is_empty());
        assert_eq!(options.fps, 30);
        assert!(held.steering_tick() > tick);
    }
}
