use super::*;

#[test]
fn steering_diagnostics_count_only_steps_taken_for_this_picture() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut options = Options::try_parse_from([
        "fjord",
        "watch",
        "--flock",
        "64",
        "--natural",
        "--moment",
        "165900",
    ])
    .unwrap();
    let mut control = Flight::new(&options, &world, 8192).unwrap();
    options.diagnostics = Some("trace.csv".into());
    let mut traced = Flight::new(&options, &world, 8192).unwrap();
    for (tick, steps) in [(0, 1), (0, 0), (1, 1), (4, 3), (64, 8), (64, 0)] {
        let shot = control.picture([1920, 1080], f64::from(tick) / 60.);
        control.scene(&world, &shot).unwrap();
        traced.scene(&world, &shot).unwrap();
        assert!(control.steering_timing.is_none());
        assert_eq!(traced.steering_timing.unwrap().1, steps);
        assert_eq!(control.instances(), traced.instances());
    }
}

#[test]
fn a_clip_keeps_the_exposure_times_of_the_original_recording() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for (fps, speed, gentle, first, taps) in [
        (30, 100, false, 24310, 1),
        (30, 25, false, 55264, 1),
        (30, 37, false, 20700, 1),
        (30, 75, false, 12, 3),
        (30, 37, false, 30000, 3),
        (24, 100, true, 5807, 5),
        (60, 100, false, 61937, 3),
    ] {
        let settings = || {
            let mut options =
                Options::try_parse_from(["fjord", "record", "--moment", "165900"]).unwrap();
            options.fps = fps;
            options.speed = speed.try_into().unwrap();
            options.gentle = gentle;
            options.exposures = taps;
            options
        };
        let options = settings();
        options.check().unwrap();
        let full = Flight::new(&options, &world, 8192).unwrap();
        let mut excerpt = settings();
        excerpt.from_launch = true;
        // Convert a whole frame to a world offset as a single fraction.
        // At 37%, frame 20,700 is exactly 4:15:09.
        excerpt.at = f64::from(first * full.speed().permille()) / f64::from(fps * 1000);
        excerpt.check().unwrap();
        let clip = Flight::new(&excerpt, &world, 8192).unwrap();
        // Rounding twice at frame 205 of The Last Bird changed
        // the blue channel of a pixel in the 1080p recording.
        for i in 0..900 {
            for tap in 0..taps {
                assert_eq!(
                    clip.capture(&excerpt, i, tap).time,
                    full.capture(&options, first + i, tap).time,
                    "start {first}, frame {i}, tap {tap}"
                );
            }
        }
    }
}

#[test]
fn a_clip_can_also_start_between_playback_frames() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut options = Options::try_parse_from([
        "fjord",
        "record",
        "--moment",
        "165900",
        "--fps",
        "30",
        "--speed",
        "37",
        "--at",
        "810.33301234",
    ])
    .unwrap();
    for from_launch in [true, false] {
        options.from_launch = from_launch;
        let clip = Flight::new(&options, &world, 8192).unwrap();
        for i in 0..900 {
            let elapsed = f64::from(i * 37) / 3000.;
            let expected = if from_launch {
                165900. + (810.33301234 + elapsed)
            } else {
                165900. + 810.33301234 + elapsed
            };
            assert_eq!(clip.capture(&options, i, 0).time, expected);
        }
    }
}

#[test]
fn a_slow_recording_matches_the_same_wingbeat_and_unscaled_survey() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let run = |args: &[&str], frames: u32| {
        let options = Options::try_parse_from(
            ["fjord", "record", "--moment", "383600", "--flock", "96"]
                .into_iter()
                .chain(args.iter().copied()),
        )
        .unwrap();
        options.check().unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        for frame in 0..frames {
            let shot = flight.capture(&options, frame, 0);
            flight.scene(&world, &shot).unwrap();
        }
        let shot = flight.capture(&options, frames, 0);
        let scene = flight.scene(&world, &shot).unwrap();
        assert_eq!(shot.time, 383601.);
        assert!(!flight.instances().is_empty());
        (
            scene.common,
            scene.flocks,
            flight.steering_tick(),
            flight.instances().to_vec(),
        )
    };
    let ordinary = run(&[], 60);
    assert_eq!(run(&["--speed", "50"], 120), ordinary);
    assert_eq!(
        run(&["--speed", "25", "--from-launch", "--at", "1"], 0),
        ordinary
    );
    assert_eq!(
        run(&["--speed", "47", "--sample-at", "0,0.23,1"], 2),
        ordinary
    );
}

#[test]
fn a_sparse_survey_follows_the_same_birds_at_the_reported_world_times() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for pace in ["--natural", "--gentle"] {
        let opts = Options::try_parse_from([
            "fjord",
            "track",
            pace,
            "--moment",
            "383600",
            "--at",
            "0.032269614",
            "--flock",
            "32",
            "--weather",
            "clearing",
            "--sample-at",
            "0,0.025,0.034,1.02,5.12,20.14372",
        ])
        .unwrap();
        opts.check().unwrap();
        let mut sparse = Flight::new(&opts, &world, 8192).unwrap();
        let mut full = Flight::new(&opts, &world, 8192).unwrap();
        let mut tick = 0;
        assert_eq!(opts.frame_count(), 6);
        for i in 0..opts.frame_count() {
            let offset = opts.sample_at[i as usize];
            let request = sparse.capture(&opts, i, 0);
            assert_eq!(request.time, 383600.032269614 + offset);
            sparse.scene(&world, &request).unwrap();
            while f64::from(tick) / 60. < offset {
                let shot = full.picture([1920, 1080], f64::from(tick) / 60. / full.speed().rate());
                full.scene(&world, &shot).unwrap();
                tick += 1;
            }
            full.scene(&world, &request).unwrap();
            assert!(!sparse.instances().is_empty());
            assert!(sparse.instances() == full.instances());
        }
    }
}

#[test]
fn a_studio_still_matches_the_continuous_flight_in_both_cameras() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &["--natural"][..],
        &["--natural", "--locked"],
        &["--cue", "still"],
        &["--gentle", "--moment", "31232400.25"],
        &["--exposures", "3", "--shutter", "210"],
        &["--speed", "37", "--exposures", "3", "--shutter", "210"],
        &["--gentle", "--speed", "25", "--moment", "31232400.25"],
    ] {
        let mut opts = Options::try_parse_from(
            [
                "fjord",
                "record",
                "--flock",
                "16",
                "--weather",
                "clearing",
                "--fps",
                "2",
            ]
            .into_iter()
            .chain(flags.iter().copied()),
        )
        .unwrap();
        let mut recording = Flight::new(&opts, &world, 8192).unwrap();
        for frame in 0..=39 {
            let elapsed = f64::from(frame) / f64::from(opts.fps);
            // Compare the launch, a held wingbeat and the returning bank.
            let mut capture = matches!(frame, 0 | 19 | 39).then(|| {
                opts.at = elapsed * recording.speed().rate();
                opts.from_launch = true;
                opts.task = Task::Still;
                Flight::new(&opts, &world, 8192).unwrap()
            });
            for tap in 0..opts.exposures {
                let sample = opts.exposure_offset(tap);
                let shot = recording.picture([1920, 1080], elapsed + sample);
                recording.scene(&world, &shot).unwrap();
                if let Some(still) = &mut capture {
                    let shot = still.picture([1920, 1080], sample);
                    still.scene(&world, &shot).unwrap();
                    assert_eq!(still.steering_tick(), recording.steering_tick());
                    assert!(!still.instances().is_empty());
                    assert!(
                        still.instances() == recording.instances(),
                        "{flags:?}, {elapsed}"
                    );
                }
            }
        }
    }
}
