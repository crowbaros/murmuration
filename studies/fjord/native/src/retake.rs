//! One private, line-oriented pipe for new views of an already steered instant.
//! An export may change the projection or start a clip, never change the world.
use crate::{
    framing::Framing,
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
            held.reframe(&options, 8192).unwrap();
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
