use super::*;

#[test]
fn slowing_a_flight_keeps_its_opening_and_scales_elapsed_time_only() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let now = 165900.;
    for (speed, travel, gentle) in [("25", 2.5, 2.5), ("65", 6.5, 4.8), ("100", 10., 4.8)] {
        let options =
            Options::try_parse_from(["fjord", "watch", "--paused", "--speed", speed]).unwrap();
        options.check().unwrap();
        let mut flight = Flight::with_clock(&options, &world, 8192, None, || now).unwrap();
        assert_eq!(flight.time(0.), now);
        assert_eq!(flight.time(10.), now + travel);
        assert!(!flight.shot.locked && !flight.shot.natural && !flight.shot.reduced);
        assert!(flight.handle(']'));
        assert_eq!(flight.time(0.), now + 3. * travel);
        assert!(flight.handle('['));
        assert!(flight.handle('m'));
        assert_eq!(flight.time(0.), now);
        assert_eq!(flight.time(10.), now + gentle);
        assert!(flight.handle('m'));
        assert_eq!(flight.time(10.), now + travel);
    }
}

#[test]
fn live_speed_keys_hold_the_clock_and_respect_both_limits() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = Options::try_parse_from([
        "fjord", "watch", "--paused", "--moment", "31", "--speed", "83",
    ])
    .unwrap();
    let mut flight = Flight::new(&options, &world, 8192).unwrap();
    for (key, expected) in [
        ('↑', 83),
        ('↓', 75),
        ('↓', 50),
        ('↓', 25),
        ('↓', 25),
        ('↑', 50),
        ('↑', 75),
        ('↑', 83),
        ('↑', 83),
        ('m', 48),
        ('↑', 48),
        ('↓', 25),
        ('↑', 48),
        ('m', 83),
    ] {
        flight.handle(key);
        assert!(flight.paused);
        assert_eq!(flight.time(0.), 31.);
        assert_eq!(flight.time(100.), 31. + f64::from(expected), "key {key}");
    }
}

#[test]
fn excluded_cues_and_their_shortcuts_leave_the_clock_and_flight_alone() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = Options::try_parse_from([
        "fjord",
        "watch",
        "--cue",
        "encounter",
        "--paused",
        "--moment",
        "165900",
        "--exclude",
        "great,passage,awakening,last,still,leviathan,inversion,plume",
    ])
    .unwrap();
    options.check().unwrap();
    let mut flight = Flight::new(&options, &world, 8192).unwrap();
    assert!(flight.shot.cue.is_none());
    for key in "1gpo456btkiv".chars() {
        assert!(!flight.handle(key), "key {key}");
        assert!(flight.paused && flight.shot.cue.is_none());
        assert_eq!(flight.shot.time, 165900.);
    }
    for key in ['n', 'm', 'n', 'm'] {
        assert!(flight.handle(key));
        assert!(!flight.handle('p'));
    }
    assert!(flight.handle('e'));
    assert_eq!(flight.shot.cue.as_deref(), Some("eclipse"));
    assert!(!flight.handle('p'));
    assert_eq!(flight.shot.cue.as_deref(), Some("eclipse"));
    assert!(flight.handle('w'));
}

#[test]
fn excluding_the_stillness_releases_the_steering_clock_without_losing_the_passage() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let run = |args: &[&str]| {
        let options = Options::try_parse_from(
            ["fjord", "record", "--moment", "166355", "--flock", "64"]
                .into_iter()
                .chain(args.iter().copied()),
        )
        .unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        let mut clocks = vec![];
        for frame in 0..=180 {
            let request = flight.capture(&options, frame, 0);
            let scene = flight.scene(&world, &request).unwrap();
            clocks.push(scene.air_time);
        }
        (clocks, flight.instances().to_vec())
    };
    let skipped = run(&["--exclude", "still"]);
    assert_eq!(skipped, run(&["--natural"]));
    assert_ne!(skipped.0, run(&["--exclude", "passage"]).0);
    let options = Options::try_parse_from([
        "fjord",
        "record",
        "--moment",
        "165900",
        "--at",
        "57",
        "--exclude",
        "still",
    ])
    .unwrap();
    let flight = Flight::new(&options, &world, 8192).unwrap();
    let scene = world.scene(&flight.shot).unwrap();
    assert!(scene.common["uShaft"][1].as_f64().unwrap() > 0.1);
}

#[test]
fn calendar_launches_share_a_date_across_paces_and_return_to_the_current_sky() {
    let world = World::from_tracks(&vec![0; 246348])
        .unwrap()
        .with_observer(crate::sky::FJORD);
    let now = 5_376_900.;
    for task in ["watch", "still", "record", "track", "bench"] {
        for gentle in [true, false] {
            let mut options =
                Options::try_parse_from(["fjord", task, "--sky", "fjord", "--weather", "fair"])
                    .unwrap();
            options.gentle = gentle;
            let mut flight = Flight::with_clock(&options, &world, 8192, None, || now).unwrap();
            assert_eq!(flight.time(0.), now);
            assert_eq!(flight.time(10.), now + if gentle { 4.8 } else { 10. });
            let shot = flight.picture([1920, 1080], 0.);
            let scene = flight.scene(&world, &shot).unwrap();
            assert!((scene.common["uMoon"][0].as_f64().unwrap() - 0.255).abs() < 0.001);
            assert!(scene.common["uLunarLight"][2].as_f64().unwrap() > 0.98);
            assert_eq!(scene.common["uLight"][2], 0);
            assert!(flight.handle('e'));
            assert!(
                world
                    .scene(&flight.shot)
                    .unwrap()
                    .common
                    .get("uPole")
                    .is_none()
            );
            let start = epoch();
            assert!(flight.handle('0'));
            assert!((start..=epoch()).contains(&flight.time(0.)));
            assert!(
                world
                    .scene(&flight.shot)
                    .unwrap()
                    .common
                    .get("uPole")
                    .is_some()
            );
        }
    }
}
