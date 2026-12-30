use super::*;

#[test]
fn replaying_a_snapshot_mark_recovers_the_submitted_pose() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &[
            "--natural",
            "--moment",
            "383600",
            "--at",
            "9.033333333333333",
        ][..],
        &["--cue", "still", "--at", "8.1"],
        &["--cue", "still", "--at", "8.116666666666667"],
        &["--natural", "--moment", "165900", "--at", "0.001"],
        &["--cue", "narrows", "--at", "116"],
        &["--natural", "--moment", "9999999800.5", "--at", "0.5"],
        &["--gentle", "--moment", "31", "--at", "0"],
    ] {
        let mut options = Options::try_parse_from(
            [
                "fjord",
                "watch",
                "--paused",
                "--speed",
                "37",
                "--flock",
                "16",
                "--weather",
                "cycle",
                "--weather-minute",
                "240",
                "--from-launch",
                "--ready",
                "--snapshot",
                "--snapshot-mark",
            ]
            .into_iter()
            .chain(flags.iter().copied()),
        )
        .unwrap();
        options.check().unwrap();
        let mut visit = Flight::new(&options, &world, 8192).unwrap();
        options.task = Task::Still;
        options.size = Some([1280, 720]);
        options.snapshot_mark = false;
        options.snapshot = false;
        options.ready = false;
        options.paused = false;
        let start = options.at;
        let mut frames = 0;
        for keys in ["", ".", "cd↓", "..", "c", ".............", "d↑."] {
            for key in keys.chars() {
                assert!(visit.control(&world, key).unwrap());
                frames += u32::from(key == '.');
            }
            let mark = visit.snapshot_mark().unwrap();
            assert!((mark.mark.seconds - start - f64::from(frames) / 30.).abs() < 1e-10);
            options.at = mark.mark.seconds;
            options.locked = mark.fixed;
            options.dim = mark.dim;
            options.speed = mark.speed;
            let mut fresh = Flight::new(&options, &world, 8192).unwrap();
            let a = visit.picture([1280, 720], 0.);
            let b = fresh.capture(&options, 0, 0);
            assert_eq!(a.time, b.time, "{flags:?}, {keys}");
            let shown = visit.scene(&world, &a).unwrap();
            let replay = fresh.scene(&world, &b).unwrap();
            assert!(shown.common == replay.common, "{flags:?}, {keys}");
            assert!(visit.instances() == fresh.instances(), "{flags:?}, {keys}");
        }
    }
}

#[test]
fn the_picture_loses_its_mark_when_the_flight_cannot_be_replayed() {
    use winit::keyboard::{Key, NamedKey};
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let opts = Options::try_parse_from([
        "fjord",
        "watch",
        "--moment",
        "691",
        "--weather",
        "fair",
        "--paused",
        "--ready",
        "--snapshot",
        "--snapshot-mark",
    ])
    .unwrap();
    for key in ['0', 'n', 'm', 'g', '[', ']'] {
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        assert!(visit.snapshot_mark().is_some());
        assert!(visit.control(&world, key).unwrap());
        if !visit.paused {
            assert!(visit.control(&world, ' ').unwrap());
        }
        assert!(visit.control(&world, '.').unwrap());
        assert!(visit.snapshot_mark().is_none(), "{key}");
    }
    let mut visit = Flight::new(&opts, &world, 8192).unwrap();
    visit.crop = visit
        .crop
        .adjust(&Key::Named(NamedKey::PageUp), false)
        .unwrap();
    assert!(visit.snapshot_mark().is_none());
    visit.control(&world, 'c').unwrap();
    let marked = serde_json::to_value(visit.snapshot_mark()).unwrap();
    assert_eq!(
        marked,
        serde_json::json!({
            "mark":"0:00:00", "fixed":true, "dim":false, "speed":100, "framing":[125,50,50]
        })
    );
    visit.framing = Some(crate::framing::Framing::try_from([150, 20, 80]).unwrap());
    assert!(visit.snapshot_mark().is_none());
    visit.crop = Default::default();
    assert_eq!(visit.snapshot_mark().unwrap().framing, visit.framing);
}

#[test]
fn paused_steps_follow_world_frames_through_a_hold_and_batched_input() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &[
            "--natural",
            "--moment",
            "383600",
            "--at",
            "9.033333333333333",
        ][..],
        &["--cue", "still", "--at", "8.1"],
        &["--cue", "still", "--at", "16.9"],
        &["--natural", "--moment", "9999999800.5", "--at", "0.5"],
        &["--gentle", "--moment", "31", "--at", "0"],
    ] {
        let mut options = Options::try_parse_from(
            [
                "fjord",
                "watch",
                "--paused",
                "--speed",
                "37",
                "--flock",
                "16",
                "--weather",
                "cycle",
                "--weather-minute",
                "240",
                "--from-launch",
            ]
            .into_iter()
            .chain(flags.iter().copied()),
        )
        .unwrap();
        options.check().unwrap();
        let mut visit = Flight::new(&options, &world, 8192).unwrap();
        options.task = Task::Record;
        let mut film = Flight::new(&options, &world, 8192).unwrap();
        let start = film.shot.time;
        let mut sampled = 0;
        // Some sets of keys span more ticks than a running visit would
        // catch up after a stall. Every deliberate step must be kept.
        for frame in [0, 1, 3, 19, 41] {
            for _ in sampled..frame {
                assert!(visit.control(&world, '.').unwrap());
            }
            sampled = frame;
            let now = start + f64::from(frame) / 30.;
            assert!(visit.paused && visit.elapsed() == 0.);
            assert_eq!(visit.shot.time, now);
            let actual = visit
                .scene(&world, &visit.picture([1280, 720], 0.))
                .unwrap();
            let expected = film.scene(&world, &film.frame([1280, 720], now)).unwrap();
            assert_eq!(actual.common, expected.common, "{flags:?}, frame {frame}");
            assert_eq!(visit.steering_tick(), film.steering_tick());
            assert!(
                visit.instances() == film.instances(),
                "{flags:?}, frame {frame}"
            );
        }
        assert!(visit.control(&world, ']').unwrap());
        let seek = visit.shot.time;
        assert!(visit.control(&world, '.').unwrap());
        assert_eq!(visit.shot.time, seek + 1. / 30.);
        assert!(visit.control(&world, ' ').unwrap());
        assert!(!visit.control(&world, '.').unwrap());
        assert!(!visit.paused);
    }
}

#[test]
fn changing_comfort_during_a_paused_stillness_keeps_every_pose() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = Options::try_parse_from([
        "fjord", "watch", "--flock", "128", "--cue", "still", "--at", "10.1", "--paused",
    ])
    .unwrap();
    let mut flight = Flight::new(&options, &world, 8192).unwrap();
    let picture = |flight: &mut Flight| {
        assert!(flight.paused);
        let shot = flight.picture([1920, 1080], flight.elapsed());
        flight.scene(&world, &shot).unwrap();
        assert!(!flight.instances().is_empty());
        (flight.steering_tick(), flight.instances().to_vec())
    };
    let (tick, poses) = picture(&mut flight);
    for key in ['n', 'n', 'm', 'm', 'c', 'c', '↓', '↑'] {
        assert!(flight.handle(key));
        let (now, current) = picture(&mut flight);
        assert_eq!(now, tick, "clock advanced on {key}");
        assert!(poses == current, "steering moved on {key}");
    }
}
