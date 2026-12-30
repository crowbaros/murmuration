use super::*;

#[test]
fn cycle_and_persistent_returns_share_the_weather_and_the_first_flock() {
    use fjord::weather::WeatherState;
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = |args: &[&str]| {
        Options::try_parse_from(
            [
                "fjord",
                "watch",
                "--paused",
                "--flock",
                "128",
                "--seed",
                "9801",
                "--moment",
                "383600",
                "--natural",
            ]
            .into_iter()
            .chain(args.iter().copied()),
        )
        .unwrap()
    };
    let state = options(&["--state", "private"]);
    let first = |flight: &mut Flight| {
        let picture = flight.picture([1920, 1080], 0.);
        let scene = flight.scene(&world, &picture).unwrap();
        (scene.common, flight.instances().to_vec())
    };
    let mut launches = vec![];
    for minute in [0, 150, 240] {
        let mut weather = WeatherState::climate(9801, 0);
        weather.catch_up_ms(minute * 60_000);
        let mut live = Flight::visit(&state, &world, 8192, Some(weather.sample())).unwrap();
        let expected = first(&mut live);
        let cycle = options(&[
            "--weather",
            "cycle",
            "--weather-minute",
            &minute.to_string(),
        ]);
        let mut flight = Flight::new(&cycle, &world, 8192).unwrap();
        let seen = first(&mut flight);
        assert_eq!(seen.0, expected.0);
        assert!(seen.1 == expected.1);
        assert!(!seen.1.is_empty());
        launches.push(seen.0["uGather"][0].as_f64().unwrap());
        // A front can pass while the inlet is paused. Keep the flock.
        let mut later = weather.clone();
        later.catch_up_ms(240 * 60_000);
        live.weather = Some(later.sample());
        let next = first(&mut live);
        assert!(next.1 == seen.1);
        assert_ne!(next.0["uLight"], seen.0["uLight"]);
    }
    assert_eq!(launches[0], launches[1]);
    assert!((launches[0] - launches[2]).abs() > 20.);
}

#[test]
fn a_cycle_keeps_the_same_weather_when_the_air_clock_changes() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = Options::try_parse_from([
        "fjord",
        "watch",
        "--weather",
        "cycle",
        "--weather-minute",
        "160",
        "--cue",
        "still",
        "--at",
        "8.1",
        "--paused",
        "--flock",
        "16",
    ])
    .unwrap();
    let mut flight = Flight::new(&options, &world, 8192).unwrap();
    let sample = |flight: &mut Flight| {
        let request = flight.picture([1280, 720], 0.);
        let scene = flight.scene(&world, &request).unwrap();
        (
            scene.air_time,
            scene.common["uLight"][2].clone(),
            scene.common["uCoast"][0].clone(),
        )
    };
    let (held, rain, runoff) = sample(&mut flight);
    assert_ne!(held, flight.shot.time);
    for key in ['c', 'c', 'n', 'n', 'm', 'm', 'g'] {
        assert!(flight.control(&world, key).unwrap());
        let (air, new_rain, new_runoff) = sample(&mut flight);
        assert_eq!(new_rain, rain, "rain after {key}, from {held} to {air}");
        assert_eq!(new_runoff, runoff, "runoff after {key}");
    }
    let mut narrows = options;
    narrows.cue = Some("narrows".into());
    narrows.at = 116.;
    let mut flight = Flight::new(&narrows, &world, 8192).unwrap();
    let moving = sample(&mut flight);
    assert!(flight.control(&world, 'c').unwrap());
    // The camera can slow down here without retiming the air.
    assert_eq!(sample(&mut flight), moving);
    assert!(flight.control(&world, 'c').unwrap());
    assert_eq!(sample(&mut flight), moving);
}

#[test]
fn a_cycle_can_seek_without_restarting_when_the_light_changes() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = Options::try_parse_from([
        "fjord",
        "watch",
        "--weather",
        "cycle",
        "--weather-minute",
        "160",
        "--sky",
        "fjord",
        "--moment",
        "5376900",
        "--speed",
        "63",
        "--paused",
    ])
    .unwrap();
    options.check().unwrap();
    let mut flight = Flight::new(&options, &world, 8192).unwrap();
    let light = |flight: &mut Flight| {
        let request = flight.picture([1280, 720], 0.);
        let scene = flight.scene(&world, &request).unwrap();
        (
            scene.common["uLight"][2].clone(),
            scene.common["uCoast"][0].clone(),
        )
    };
    let start = light(&mut flight);
    assert!(flight.handle(']'));
    assert_eq!(flight.shot.time, 5376900. + 30. * 0.63);
    assert_ne!(light(&mut flight), start);
    assert!(flight.handle('['));
    assert_eq!(light(&mut flight), start);
    assert!(flight.handle('m'));
    assert!(flight.handle(']'));
    assert_eq!(flight.shot.time, 5376900. + 30. * 0.48);
    let later = light(&mut flight);
    assert_ne!(later, start);
    assert!(flight.handle('m'));
    let key = *flight
        .schedule
        .cues
        .iter()
        .find(|(_, name)| *name == "great")
        .unwrap()
        .0;
    assert!(flight.handle(key));
    flight.paused = true;
    assert_eq!(light(&mut flight), later);
    // Return to the inlet clock during a scheduled Stillness. Sampling
    // the machine's actual time made this check depend on the programme.
    assert!(flight.direct('0', || 166_355.).unwrap());
    assert_ne!(
        world.scene(&flight.shot).unwrap().air_time,
        flight.shot.time
    );
    assert_eq!(light(&mut flight), later);
}

#[test]
fn a_cycle_samples_intervening_wind_at_every_tick_even_across_a_front() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &["--natural"][..],
        &["--locked", "--natural"],
        &["--cue", "still"],
    ] {
        let parse = || {
            Options::try_parse_from(
                [
                    "fjord",
                    "record",
                    "--fps",
                    "2",
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    "160",
                    "--flock",
                    "16",
                    "--seed",
                    "9801",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .unwrap()
        };
        let opts = parse();
        let mut full = Flight::new(&opts, &world, 8192).unwrap();
        for frame in 0..=124 {
            let shot = full.capture(&opts, frame, 0);
            let scene = full.scene(&world, &shot).unwrap();
            if !matches!(frame, 19 | 39 | 119 | 120 | 124) {
                continue;
            }
            let mut still = parse();
            still.at = f64::from(frame) / 2.;
            still.from_launch = true;
            still.task = Task::Still;
            let mut check = Flight::new(&still, &world, 8192).unwrap();
            let request = check.capture(&still, 0, 0);
            let sampled = check.scene(&world, &request).unwrap();
            assert_eq!(sampled.common, scene.common);
            assert_eq!(full.steering_tick(), check.steering_tick());
            assert!(full.instances() == check.instances(), "{flags:?}, {frame}");
        }
    }
}
