use super::*;
use clap::Parser;

#[test]
fn an_exposure_at_the_edge_of_the_stillness_is_independent_of_the_previous_one() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let record = Options::try_parse_from([
        "fjord",
        "record",
        "--cue",
        "still",
        "--flock",
        "16",
        "--weather",
        "cycle",
        "--weather-minute",
        "240",
        "--from-launch",
        "--fps",
        "30",
    ])
    .unwrap();
    record.check().unwrap();
    let mut film = Flight::new(&record, &world, 8192).unwrap();
    let mut previous = None;
    for frame in [0, 241, 242, 243, 244] {
        let shot = film.capture(&record, frame, 0);
        let scene = film.scene(&world, &shot).unwrap();
        if frame == 243 {
            let gap: f64 = scene.air_time - previous.unwrap();
            assert!(gap > 0. && gap * f64::from(fjord::flock::HZ) < 1e-5);
        }
        previous = Some(scene.air_time);
        if frame == 0 {
            continue;
        }
        let still = Options::try_parse_from([
            "fjord",
            "still",
            "--cue",
            "still",
            "--flock",
            "16",
            "--weather",
            "cycle",
            "--weather-minute",
            "240",
            "--from-launch",
            "--at",
            &(f64::from(frame) / 30.).to_string(),
        ])
        .unwrap();
        let mut one = Flight::new(&still, &world, 8192).unwrap();
        let target = one.capture(&still, 0, 0);
        assert_eq!(target.time, shot.time);
        let picture = one.scene(&world, &target).unwrap();
        assert_eq!(
            picture.common["uGather"], scene.common["uGather"],
            "{frame}"
        );
        assert!(picture.common == scene.common);
        assert!(one.instances() == film.instances());
    }
}

#[test]
fn one_second_back_from_a_paused_opening_matches_every_recorded_pose() {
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
        &["--cue", "still", "--at", "17.2", "--locked"],
        &["--gentle", "--moment", "691", "--at", "1.5"],
        &["--natural", "--moment", "9999999800.5", "--at", "0.5"],
        &["--moment", "5376900", "--sky", "fjord", "--at", "1.1"],
    ] {
        let mut opts = Options::try_parse_from(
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
        opts.check().unwrap();
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        let end = (opts.at * 30.).round() as u32;
        let first = end.saturating_sub(30);
        opts.task = Task::Record;
        opts.at = 0.;
        opts.paused = false;
        opts.ready = false;
        opts.snapshot = false;
        opts.snapshot_mark = false;
        opts.check().unwrap();
        let mut film = Flight::new(&opts, &world, 8192).unwrap();
        let sample = |f: &mut Flight, time| {
            let shot = f.frame([1280, 720], time);
            let scene = f.scene(&world, &shot).unwrap();
            (
                f.steering_tick(),
                scene.common,
                scene.flocks,
                f.instances().to_vec(),
            )
        };
        let launch = film.shot.time;
        sample(&mut film, launch);
        let reference: Vec<_> = (first..=end + 3)
            .map(|frame| {
                let time = film.shot.moment + f64::from(frame) / 30.;
                sample(&mut film, time)
            })
            .collect();
        let check = |v: &mut Flight, frame: u32| {
            let time = f64::from(frame) / 30.;
            assert!(v.paused && v.elapsed() == 0.);
            assert_eq!(v.snapshot_mark().unwrap().mark.seconds, time);
            assert_eq!(v.shot.time, v.shot.moment + time);
            let pose = sample(v, v.shot.time);
            assert!(
                pose == reference[(frame - first) as usize],
                "{flags:?}, {frame}"
            );
        };
        check(&mut visit, end);
        for frame in (first..end).rev() {
            assert!(visit.control(&world, ',').unwrap());
            check(&mut visit, frame);
        }
        assert!(!visit.control(&world, ',').unwrap());
        check(&mut visit, first);
        // The keyboard can run ahead of drawing in either direction.
        for _ in first..end + 3 {
            assert!(visit.control(&world, '.').unwrap());
        }
        check(&mut visit, end + 3);
        for _ in 0..3 {
            assert!(visit.control(&world, ',').unwrap());
        }
        check(&mut visit, end);
    }
}

#[test]
fn a_pause_remembers_only_its_own_last_thirty_steps() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for count in ["0", "16"] {
        let opts = Options::try_parse_from([
            "fjord",
            "watch",
            "--paused",
            "--moment",
            "31",
            "--flock",
            count,
            "--at",
            "9",
            "--weather",
            "rain",
        ])
        .unwrap();
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        let start = visit.shot.time;
        assert!(!visit.control(&world, ',').unwrap());
        for _ in 0..37 {
            assert!(visit.control(&world, '.').unwrap());
        }
        for key in ['c', 'd', '↓'] {
            assert!(visit.control(&world, key).unwrap());
        }
        for _ in 0..30 {
            assert!(visit.control(&world, ',').unwrap());
        }
        assert!(visit.shot.locked && visit.shot.dim);
        assert_eq!(visit.shot.time, start + 7. / 30.);
        assert!(!visit.control(&world, ',').unwrap());
        for key in [']', '[', 'm', 'n', ' ', '0', 'g'] {
            assert!(visit.control(&world, '.').unwrap());
            assert!(visit.control(&world, key).unwrap());
            assert!(!visit.control(&world, ',').unwrap(), "{key}");
            if !visit.paused {
                assert!(visit.control(&world, ' ').unwrap());
                assert!(!visit.control(&world, ',').unwrap());
            }
        }
    }
}

#[test]
fn a_flock_free_mark_never_steps_before_launch_or_rounds_a_millisecond() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let options = Options::try_parse_from([
        "fjord",
        "watch",
        "--paused",
        "--moment",
        "691",
        "--weather",
        "fair",
        "--from-launch",
        "--at",
        "0.101",
        "--ready",
        "--snapshot",
        "--snapshot-mark",
    ])
    .unwrap();
    options.check().unwrap();
    let mut visit = Flight::new(&options, &world, 8192).unwrap();
    for _ in 0..2 {
        assert!(visit.control(&world, ',').unwrap());
        assert!(visit.snapshot_mark().is_none());
    }
    assert!(visit.control(&world, ',').unwrap());
    assert_eq!(visit.snapshot_mark().unwrap().mark.seconds, 0.001);
    assert!(!visit.control(&world, ',').unwrap());
    for _ in 0..3 {
        assert!(visit.control(&world, '.').unwrap());
    }
    assert_eq!(visit.snapshot_mark().unwrap().mark.seconds, 0.101);
}
