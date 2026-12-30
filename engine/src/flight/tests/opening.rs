use super::*;

#[test]
fn idle_openings_over_the_outer_coast_get_one_passing_flock() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let render = |moment: &str, size: &str, elapsed: f64, flags: &[&str]| {
        let opts = Options::try_parse_from(
            ["fjord", "record", "--moment", moment, "--size", size]
                .into_iter()
                .chain(flags.iter().copied()),
        )
        .unwrap();
        opts.check().unwrap();
        let mut flight = Flight::new(&opts, &world, 8192).unwrap();
        let shot = flight.picture([flight.shot.width, flight.shot.height], elapsed);
        let scene = flight.scene(&world, &shot).unwrap();
        (scene.common, scene.flocks, flight.instances().to_vec())
    };
    let ordinary = ["--natural", "--flock", "64"];
    let idle = ["--natural", "--flock", "64", "--idle"];
    let hd = "1920x1080";
    for coast in ["209076", "237860", "250453"] {
        let mut passage = None;
        for size in [hd, "1080x1920", "3840x1080"] {
            let control = render(coast, size, 8., &ordinary);
            let (camera, mut bands, steering) = render(coast, size, 8., &idle);
            assert_eq!(camera, control.0);
            assert_eq!(steering, control.2);
            assert_eq!(bands.len(), control.1.len() + 1, "empty shore at {coast}");
            let birds = bands.remove(bands.len() - 2);
            assert_eq!(bands, control.1);
            assert_eq!(birds["uWind"][1], 0);
            assert!(birds["number"].as_u64().unwrap() <= 1500);
            if let Some(before) = passage.replace(birds.clone()) {
                assert_eq!(birds, before, "the birds followed the screen shape");
            }
        }
        let mut earlier = passage.unwrap();
        let later = render(coast, hd, 10., &idle).1;
        let later = &later[later.len() - 2];
        let age = |v: &serde_json::Value| v["uBand"][0].as_f64().unwrap();
        assert!((age(later) - age(&earlier) - 2.).abs() < 1e-6);
        earlier["uBand"][0] = later["uBand"][0].clone();
        assert_eq!(&earlier, later);
        assert_eq!(
            render(coast, hd, 120., &idle),
            render(coast, hd, 120., &ordinary)
        );
    }
    for moment in ["165900", "174895", "212674", "228865", "246855", "383600"] {
        assert_eq!(
            render(moment, hd, 8., &idle),
            render(moment, hd, 8., &ordinary)
        );
    }
    for args in [
        vec!["--natural"],
        vec!["--flock", "64", "--locked"],
        vec!["--flock", "64", "--gentle"],
        vec!["--flock", "64", "--cue", "great"],
        vec!["--flock", "64", "--sky", "fjord"],
    ] {
        let mut flags = args.clone();
        flags.push("--idle");
        assert_eq!(
            render("209076", hd, 8., &flags),
            render("209076", hd, 8., &args)
        );
    }
}

#[test]
fn idle_openings_apply_on_a_desktop_but_never_rewrite_a_replay() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut desktop = Options::try_parse_from(["fjord", "watch", "--desktop-v1"]).unwrap();
    desktop.idle = true;
    desktop.flock = 2048;
    let has_crossing = |options: &Options| {
        Flight::with_clock(options, &world, 8192, None, || 209_076.)
            .unwrap()
            .arrival
            .is_some()
    };
    assert!(has_crossing(&desktop));
    desktop.gentle = true;
    assert!(!has_crossing(&desktop));

    let opts = Options::try_parse_from([
        "fjord",
        "scene",
        "--moment",
        "209076",
        "--flock",
        "2048",
        "--weather",
        "mist",
    ])
    .unwrap();
    let scene = crate::opening::Opening::new(&opts, "test", &world.schedule().unwrap()).unwrap();
    let mut replay =
        Options::try_parse_from(["fjord", "watch", "--idle", "--replay", "flight.json"]).unwrap();
    scene.restore(&mut replay).unwrap();
    replay.check().unwrap();
    assert_eq!(replay.flock, 2048);
    assert!(!has_crossing(&replay));
}

#[test]
fn watch_from_launch_opens_on_the_recorded_birds_then_resumes_live_limits() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &["--moment", "383600", "--natural", "--at", "19.5"][..],
        &[
            "--moment",
            "165900",
            "--locked",
            "--at",
            "9.033333333333333",
        ],
        &["--cue", "still", "--at", "9.6"],
        &["--cue", "still", "--at", "18.4"],
        &["--gentle", "--moment", "31232400.25", "--at", "8.125"],
        &[
            "--natural",
            "--moment",
            "9999999800.5",
            "--at",
            "17.0166666667",
        ],
    ] {
        let mut options = Options::try_parse_from(
            [
                "fjord",
                "record",
                "--flock",
                "16",
                "--weather",
                "cycle",
                "--weather-minute",
                "240",
                "--speed",
                "37",
                "--from-launch",
            ]
            .into_iter()
            .chain(flags.iter().copied()),
        )
        .unwrap();
        let mut reference = Flight::new(&options, &world, 8192).unwrap();
        options.task = Task::Watch;
        options.paused = true;
        options.ready = true;
        let mut visit = Flight::new(&options, &world, 8192).unwrap();
        assert!(visit.paused);
        assert_eq!(visit.elapsed(), 0.);
        for step in [0, 0, 1, 2, 3, 4, 5] {
            let elapsed = f64::from(step) / 30.;
            let compare = |flight: &mut Flight| {
                let shot = flight.picture([1280, 720], elapsed);
                let scene = flight.scene(&world, &shot).unwrap();
                assert!(!flight.instances().is_empty());
                (flight.steering_tick(), scene.common, scene.flocks)
            };
            assert_eq!(compare(&mut reference), compare(&mut visit), "{flags:?}");
            assert!(
                visit.instances() == reference.instances(),
                "{flags:?} at {elapsed}"
            );
        }
        let previous = visit.steering_tick();
        assert!(visit.handle(' '));
        let shot = visit.picture([1280, 720], 60.);
        visit.scene(&world, &shot).unwrap();
        assert_eq!(
            visit.steering_tick() - previous,
            u64::from(fjord::flock::MAX_STEPS)
        );
    }
}

#[test]
fn clock_offsets_still_allow_a_fresh_launch_and_a_flock_free_study() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for task in ["watch", "still", "record", "bench", "track"] {
        let mut opts = Options::try_parse_from([
            "fjord", task, "--moment", "691", "--at", "812", "--flock", "16",
        ])
        .unwrap();
        let mut flight = Flight::new(&opts, &world, 8192).unwrap();
        let shot = flight.picture([1920, 1080], 0.);
        flight.scene(&world, &shot).unwrap();
        assert_eq!(shot.time, 1503.);
        assert_eq!(flight.steering_tick(), 0);
        assert!(!flight.instances().is_empty());
        if matches!(opts.task, Task::Still | Task::Record | Task::Track) {
            opts.flock = 0;
            opts.at = 19.5;
            let mut sample = |from_launch| {
                opts.from_launch = from_launch;
                let mut flight = Flight::new(&opts, &world, 8192).unwrap();
                let shot = flight.picture([1920, 1080], 0.);
                let scene = flight.scene(&world, &shot).unwrap();
                assert!(flight.instances().is_empty());
                (scene.common, scene.flocks, scene.cast)
            };
            assert_eq!(sample(false), sample(true));
        }
    }
}

#[test]
fn desktop_returns_can_start_on_either_shore_of_the_same_world() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut desktop = Options::try_parse_from(["fjord", "watch", "--desktop-v1"]).unwrap();
    desktop.natural = true;
    desktop.flock = 2048;
    let visit = |options: &Options, now| {
        let mut flight = Flight::with_clock(options, &world, 8192, None, || now).unwrap();
        let picture = flight.picture([1920, 1080], 0.);
        assert_eq!(picture.seed, 9801);
        let scene = flight.scene(&world, &picture).unwrap();
        assert!(!flight.instances().is_empty());
        (
            scene.common["uGather"][0].as_f64().unwrap(),
            flight.instances().to_vec(),
        )
    };
    let (west, first) = visit(&desktop, 383_600.);
    let (east, later) = visit(&desktop, 383_720.);
    assert!(
        (west - east).abs() > 20.,
        "the two banks began at {west} and {east} m"
    );
    assert!(first != later);
    assert!(first == visit(&desktop, 383_639.9).1);
    desktop.gentle = true;
    desktop.locked = true;
    assert!(first == visit(&desktop, 383_600.).1);

    let preview =
        Options::try_parse_from(["fjord", "watch", "--flock", "2048", "--natural"]).unwrap();
    assert!(visit(&preview, 383_600.).1 == visit(&preview, 383_720.).1);
}

#[test]
fn an_open_desktop_flight_keeps_its_bank_across_the_minute() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut desktop = Options::try_parse_from(["fjord", "watch", "--desktop-v1"]).unwrap();
    desktop.natural = true;
    desktop.flock = 1024;
    let mut flight = Flight::with_clock(&desktop, &world, 8192, None, || 383_639.95).unwrap();
    let mut sample = |elapsed| {
        let picture = flight.picture([1920, 1080], elapsed);
        let scene = flight.scene(&world, &picture).unwrap();
        scene.flocks.last().unwrap()["uSeed"][0].as_u64().unwrap()
    };
    assert_eq!(sample(0.), 9801 + 6393);
    assert_eq!(sample(0.1), 9801 + 6393);
    assert_eq!(flight.steering_tick(), 6);
}
