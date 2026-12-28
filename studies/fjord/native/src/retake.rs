//! One private pipe for views of the same flight, timed from launch.
use crate::{
    framing::Framing,
    mark::Mark,
    options::{Options, Task, parse_size},
};
use anyhow::{Result, anyhow, ensure};
use clap::Parser;
use serde::Deserialize;
use std::{io::BufRead, path::PathBuf};

/// A new offline request keeps only the opening and capture choices.
/// Panel names, display measurements, power and sound end with the visit.
pub fn after_picture(
    visit: Options,
    moment: f64,
    picture: crate::mark::SnapshotMark,
) -> Result<Options> {
    Ok(Options {
        pack: visit.pack,
        from_launch: true,
        hold_shot: true,
        moment: Some(moment),
        at: picture.mark.seconds,
        sky: visit.sky,
        season: visit.season,
        weather: visit.weather,
        weather_minute: visit.weather_minute,
        seed: visit.seed,
        flock: visit.flock,
        natural: visit.natural,
        gentle: visit.gentle,
        exclude: visit.exclude,
        cue: visit.cue,
        speed: picture.speed,
        dim: picture.dim,
        highlights: visit.highlights,
        soft_light: visit.soft_light,
        // The first pipe request supplies the camera, output and canvas.
        stats: true,
        ..Options::try_parse_from(["fjord", "still"])?
    })
}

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
    #[serde(default, deserialize_with = "Mark::read")]
    rewind_to: Option<Mark>,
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
    let at = match (view.advance_to, view.rewind_to) {
        (None, None) => None,
        (Some(mark), None) if mark.seconds > options.at => Some(mark),
        (None, Some(mark)) if mark.seconds < options.at => Some(mark),
        _ => anyhow::bail!("choose one later advance or earlier rewind time"),
    };
    if let Some(mark) = at {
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
    fn rewind_takes_one_earlier_mark_on_the_same_flight() {
        let request = |when: Value, later: bool| {
            let mut body = view();
            body["rewind_to"] = when;
            if later {
                body["advance_to"] = json!("0:02");
            }
            format!("{body}\n")
        };
        for when in [
            json!("0:01.125"),
            json!("0:01.126"),
            json!("0:01:30"),
            json!("20:00:01"),
            json!("0:00.0001"),
            json!(0),
            json!(null),
        ] {
            let line = request(when, false);
            assert!(next(&mut opening(), line.as_bytes()).is_err(), "{line}");
        }
        let line = request(json!("0:00:01"), true);
        assert!(next(&mut opening(), line.as_bytes()).is_err());
        let mut options = opening();
        for (when, at) in [("0:01.124", 1.124), ("0:01:03", 1.1), ("0:00", 0.)] {
            let line = request(json!(when), false);
            assert!(next(&mut options, line.as_bytes()).unwrap());
            assert_eq!(options.at, at);
        }
    }

    #[test]
    fn revisiting_a_frame_in_both_directions_matches_a_fresh_approach() {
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
            for (i, (key, when)) in [
                ("advance_to", "0:08:03"),
                ("advance_to", "0:09.1"),
                ("advance_to", "0:09:04"),
                ("advance_to", "0:19.5"),
                ("advance_to", "1:00"),
                ("advance_to", "1:56:01"),
                ("advance_to", "2:06.3"),
                ("rewind_to", "2:06:08"),
                ("rewind_to", "1:00.001"),
                ("rewind_to", "0:59.999"),
                ("advance_to", "2:06.3"),
                ("rewind_to", "0:08:03"),
                ("rewind_to", "0:08:02"),
                ("advance_to", "0:19:15"),
                ("rewind_to", "0:00"),
                ("advance_to", "2:04.1"),
                ("rewind_to", "1:55:01"),
            ]
            .into_iter()
            .enumerate()
            {
                let mut request = view();
                request[key] = json!(when);
                if i % 2 == 1 {
                    request["locked"] = json!(false);
                    request.as_object_mut().unwrap().remove("framing");
                }
                if when == "1:55:01" {
                    request["seconds"] = json!(1);
                    request["output"] = json!("/clip.mp4");
                }
                assert!(next(&mut options, format!("{request}\n").as_bytes()).unwrap());
                held.reframe(&options, &world, 8192).unwrap();
                // Use the uninterrupted one-pass approach as a reference.
                let hold = std::mem::take(&mut options.hold_shot);
                let mut fresh = Flight::new(&options, &world, 8192).unwrap();
                options.hold_shot = hold;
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
    fn a_paused_visit_lends_its_flock_but_no_window_settings_to_the_clip() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for lighting in [
            &["--cue", "still"][..],
            &[
                "--sky", "fjord", "--moment", "5376900", "--season", "calendar",
            ],
        ] {
            let visit = Options::try_parse_from(
                [
                    "fjord",
                    "watch",
                    "--ready",
                    "--paused",
                    "--snapshot",
                    "--snapshot-mark",
                    "--hold-shot",
                    "--from-launch",
                    "--at",
                    "8.1",
                    "--flock",
                    "16",
                    "--seed",
                    "7",
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    "150",
                    "--speed",
                    "37",
                    "--highlights",
                    "61",
                    "--soft-light",
                    "--mirror",
                    "--show-on",
                    "right",
                    "--stop-after",
                    "60",
                    "--adaptive",
                    "--follow-power",
                    "--audio",
                    "--mix",
                    "50,12,85",
                ]
                .into_iter()
                .chain(lighting.iter().copied()),
            )
            .unwrap();
            visit.check().unwrap();
            let mut flight = Flight::new(&visit, &world, 8192).unwrap();
            for key in ['c', 'd', '↓', '.'] {
                flight.control(&world, key).unwrap();
            }
            let shot = flight.picture([1280, 720], 0.);
            flight.scene(&world, &shot).unwrap();
            let mark = flight.snapshot_mark().unwrap();
            let mut options = after_picture(visit, shot.moment, mark).unwrap();
            assert!(!options.snapshot && !options.ready && !options.snapshot_mark);
            assert!(!options.adaptive && !options.follow_power && !options.paused);
            assert!(!options.multi_output() && options.show_on.is_empty());
            assert!(options.stop_after.is_none() && options.mix.is_none() && !options.audio);
            assert_eq!(options.at, 244. / 30.);
            assert_eq!(options.speed.rate(), 0.25);
            assert!(options.dim && options.soft_light && !options.highlights.full());
            flight.finish_stepping();
            let mut earlier = view();
            earlier["rewind_to"] = json!("0:08:03");
            assert!(next(&mut options, format!("{earlier}\n").as_bytes()).unwrap());
            flight.reframe(&options, &world, 8192).unwrap();
            let shot = flight.capture(&options, 0, 0);
            let rewound = flight.scene(&world, &shot).unwrap();
            options.hold_shot = false;
            let mut single = Flight::new(&options, &world, 8192).unwrap();
            options.hold_shot = true;
            let fresh = single.scene(&world, &shot).unwrap();
            assert!(rewound.common == fresh.common);
            assert_eq!(flight.instances(), single.instances());

            let mut request = view();
            request["size"] = json!("1280x720");
            request["seconds"] = json!(1);
            request["output"] = json!("/clip.mp4");
            request["advance_to"] = json!("0:09:01");
            assert!(next(&mut options, format!("{request}\n").as_bytes()).unwrap());
            flight.reframe(&options, &world, 8192).unwrap();
            let mut fresh = Flight::new(&options, &world, 8192).unwrap();
            for frame in 0..30 {
                let a = flight.capture(&options, frame, 0);
                let b = fresh.capture(&options, frame, 0);
                assert_eq!(a.time, b.time);
                let live = flight.scene(&world, &a).unwrap();
                let replay = fresh.scene(&world, &b).unwrap();
                assert_eq!(live.common, replay.common);
                assert_eq!(flight.steering_tick(), fresh.steering_tick());
                assert!(flight.instances() == fresh.instances());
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
