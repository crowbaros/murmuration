//! One private pipe for views of the same flight, timed from launch.
use crate::{
    framing::Framing,
    mark::Mark,
    options::{CLIP_FPS, Options, Task, parse_size},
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

// Previous launchers send ticks of 1/3000 s on this pipe. Keep that unit.
// New marks that fall between those ticks travel as timecode strings.
fn read_time<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Option<f64>, D::Error> {
    #[derive(Deserialize)]
    #[serde(untagged, deny_unknown_fields)]
    enum Time {
        Clock(String),
        Exposure { ticks: u32 },
    }
    match Time::deserialize(input)? {
        Time::Clock(text) => Mark::parse(&text)
            .map(|mark| Some(mark.seconds))
            .map_err(serde::de::Error::custom),
        Time::Exposure { ticks } => Ok(Some(f64::from(ticks) / 3000.)),
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct View {
    size: String,
    locked: bool,
    framing: Option<Framing>,
    output: PathBuf,
    seconds: Option<u32>,
    fps: Option<u32>,
    clip_mix: Option<[u8; 3]>,
    #[serde(default)]
    keep_clip: bool,
    #[serde(default, deserialize_with = "read_time")]
    advance_to: Option<f64>,
    #[serde(default, deserialize_with = "read_time")]
    rewind_to: Option<f64>,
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
        (Some(time), None) if time > options.at => Some(time),
        (None, Some(time)) if time < options.at => Some(time),
        _ => anyhow::bail!("choose one later advance or earlier rewind time"),
    };
    if let Some(time) = at {
        if let Some(moment) = options.moment {
            Mark::check_at(moment, time, options.sky.is_some())?;
        }
        options.at = time;
    }
    options.size = Some(parse_size(&view.size)?);
    options.locked = view.locked;
    options.framing = view.framing;
    // Replace the previous choice even for a still or a silent retake.
    options.clip_mix = view.clip_mix;
    if let Some(seconds) = view.seconds {
        ensure!((1..=30).contains(&seconds), "choose 1 to 30 seconds");
        let fps = view.fps.unwrap_or(30);
        ensure!(CLIP_FPS.contains(&fps), "choose 30 or 60 fps");
        // A normal recording still ends the session.
        options.hold_shot = view.keep_clip;
        options.task = Task::Record;
        options.fps = fps;
        options.frames = fps * seconds;
        options.mp4 = Some(view.output);
    } else {
        ensure!(
            view.output
                .extension()
                .is_some_and(|ext| ext.eq_ignore_ascii_case("png")),
            "use a .png destination"
        );
        ensure!(!view.keep_clip, "keep_clip needs a movie duration");
        ensure!(view.fps.is_none(), "fps needs a movie duration");
        options.task = Task::Still;
        options.mp4 = None;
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
    fn a_sixty_fps_retake_is_local_to_one_movie() {
        let mut movie = view();
        movie["seconds"] = json!(30);
        movie["output"] = json!("/take.mp4");
        movie["keep_clip"] = json!(true);
        let mut fast = movie.clone();
        fast["fps"] = json!(60);
        fast["clip_mix"] = json!([55, 35, 100]);
        let send = |o: &mut Options, v: &Value| next(o, format!("{v}\n").as_bytes());
        let mut o = opening();
        assert!(send(&mut o, &fast).unwrap());
        assert_eq!((o.fps, o.frames), (60, 1800));
        assert_eq!(o.clip_mix, Some([55, 35, 100]));
        assert!(send(&mut o, &movie).unwrap());
        assert_eq!((o.fps, o.frames), (30, 900));
        assert!(o.clip_mix.is_none());
        let mut still = view();
        still["fps"] = json!(60);
        assert!(send(&mut opening(), &still).is_err());
        for fps in [json!(0), json!(31), json!(120), json!("60"), json!(true)] {
            fast["fps"] = fps;
            assert!(send(&mut opening(), &fast).is_err());
        }
    }

    #[test]
    fn clip_mix_requires_a_short_movie_and_never_carries_over() {
        let mut movie = view();
        movie["seconds"] = json!(1);
        movie["keep_clip"] = json!(true);
        movie["output"] = json!("/take.mp4");
        let mut audible = movie.clone();
        audible["clip_mix"] = json!([100, 15, 0]);
        let send = |o: &mut Options, v: &Value| next(o, format!("{v}\n").as_bytes());
        let mut o = opening();
        for following in [movie.clone(), view()] {
            assert!(send(&mut o, &audible).unwrap());
            assert_eq!(o.clip_mix, Some([100, 15, 0]));
            assert!(o.hold_shot && !o.audio && o.mix.is_none());
            assert!(send(&mut o, &following).unwrap());
            assert!(o.clip_mix.is_none());
        }
        let mut still = view();
        still["clip_mix"] = json!([10, 20, 30]);
        assert!(send(&mut opening(), &still).is_err());
        for levels in [
            json!([0, 0, 0]),
            json!([101, 15, 0]),
            json!([1, -1, 2]),
            json!([10, 20]),
            json!([1, true, 0]),
            json!("10,20,30"),
        ] {
            movie["clip_mix"] = levels;
            assert!(send(&mut opening(), &movie).is_err());
        }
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
    fn held_clip_can_return_to_a_still_then_finish_with_another_movie() {
        let mut opts = opening();
        let mut movie = view();
        movie["output"] = json!("/preview.mp4");
        movie["seconds"] = json!(12);
        movie["keep_clip"] = json!(true);
        let send = |opts: &mut Options, request: &Value| {
            next(opts, format!("{request}\n").as_bytes()).unwrap()
        };
        assert!(send(&mut opts, &movie));
        assert!(opts.hold_shot);
        assert_eq!(
            (opts.task, opts.fps, opts.frame_count()),
            (Task::Record, 30, 360)
        );
        let mut picture = view();
        picture["advance_to"] = json!({"ticks": 3400});
        assert!(send(&mut opts, &picture));
        assert!(opts.hold_shot && opts.mp4.is_none());
        assert_eq!((opts.task, opts.frame_count()), (Task::Still, 1));
        assert_eq!(opts.at, 3400. / 3000.);
        picture["advance_to"] = json!({"ticks": 3425});
        assert!(send(&mut opts, &picture));
        assert_eq!(opts.at, 3425. / 3000.);
        movie.as_object_mut().unwrap().remove("keep_clip");
        movie["rewind_to"] = json!({"ticks": 3376});
        assert!(send(&mut opts, &movie));
        assert_eq!(opts.at, 3376. / 3000.);
        assert!(!opts.hold_shot);
        assert_eq!(opts.task, Task::Record);
    }

    #[test]
    fn held_clip_does_not_accept_an_ambiguous_or_unbounded_exposure() {
        for (key, value) in [
            ("keep_clip", json!(true)),
            ("advance_to", json!({"ticks": 3375})),
            ("advance_to", json!({"ticks": 3600001})),
            ("advance_to", json!({"ticks": 3425.5})),
            ("advance_to", json!({"ticks": 3425, "at": 0})),
            ("rewind_to", json!({"ticks": 3425})),
            ("rewind_to", json!({"ticks": -1})),
            ("rewind_to", json!({"ticks": null})),
        ] {
            let mut invalid = view();
            invalid[key] = value;
            let line = format!("{invalid}\n");
            assert!(next(&mut opening(), line.as_bytes()).is_err(), "{line}");
        }
        let mut end = opening();
        end.sky = Some(crate::sky::Sky::Fjord);
        end.moment = Some(crate::options::CALENDAR.end - 2.);
        let mut picture = view();
        picture["advance_to"] = json!({"ticks": 6001});
        assert!(next(&mut end, format!("{picture}\n").as_bytes()).is_err());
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
    fn held_clip_keeps_the_first_pose_for_both_neighbours_and_another_camera() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for (cue, start, speed, fps) in [
            (None, 19.5, 100, 30_u32),
            (None, 19.501, 37, 30),
            (Some("still"), 8., 25, 30),
            (None, 19.501, 37, 60),
            (Some("still"), 8., 25, 60),
            (None, 117037. / 6000., 100, 60),
        ] {
            let mut opts = opening();
            opts.at = start;
            opts.speed = speed.try_into().unwrap();
            opts.cue = cue.map(String::from);
            if cue.is_some() {
                opts.moment = None;
            }
            let mut film = Flight::new(&opts, &world, 8192).unwrap();
            let mut request = view();
            request["fps"] = json!(fps);
            request["seconds"] = json!(1);
            request["keep_clip"] = json!(true);
            request["output"] = json!("/preview.mp4");
            next(&mut opts, format!("{request}\n").as_bytes()).unwrap();
            film.reframe(&opts, &world, 8192).unwrap();
            let first = film.capture(&opts, 0, 0);
            film.scene(&world, &first).unwrap();
            let pose = film.clip_start().unwrap();
            let mut frames = vec![(first.time, film.steering_tick(), film.instances().to_vec())];
            for frame in 1..fps {
                let shot = film.capture(&opts, frame, 0);
                film.scene(&world, &shot).unwrap();
                frames.push((shot.time, film.steering_tick(), film.instances().to_vec()));
            }
            film.restore_clip_start(pose);
            for index in [0, fps - 1, 1, fps / 2, fps / 2 - 1, 0] {
                let mut picture = view();
                let ticks = (start * 6000.).round() as u32 + index * u32::from(speed) * (60 / fps);
                let at = f64::from(ticks) / 6000.;
                if at != opts.at {
                    let field = if at > opts.at {
                        "advance_to"
                    } else {
                        "rewind_to"
                    };
                    picture[field] = if fps == 30 {
                        json!({"ticks":ticks / 2})
                    } else {
                        json!(Mark::stepped(at, 0).unwrap())
                    };
                }
                next(&mut opts, format!("{picture}\n").as_bytes()).unwrap();
                film.reframe(&opts, &world, 8192).unwrap();
                let shot = film.capture(&opts, 0, 0);
                film.scene(&world, &shot).unwrap();
                let (time, tick, instances) = &frames[index as usize];
                assert_eq!(shot.time, *time);
                assert_eq!(film.steering_tick(), *tick);
                assert!(
                    film.instances() == instances,
                    "speed {speed}, frame {index}"
                );
            }
            let other = json!({"size":"640x360","locked":false,"output":"/moving.png"});
            next(&mut opts, format!("{other}\n").as_bytes()).unwrap();
            film.reframe(&opts, &world, 8192).unwrap();
            opts.hold_shot = false;
            let mut fresh = Flight::new(&opts, &world, 8192).unwrap();
            let a = film.capture(&opts, 0, 0);
            let b = fresh.capture(&opts, 0, 0);
            assert_eq!(a.time, b.time);
            let held = film.scene(&world, &a).unwrap();
            let expected = fresh.scene(&world, &b).unwrap();
            assert_eq!(held.common, expected.common);
            assert!(fresh.instances() == film.instances());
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
