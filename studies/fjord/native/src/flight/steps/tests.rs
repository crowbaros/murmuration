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
    check_history(false);
}

#[test]
fn one_second_back_after_playing_matches_every_recorded_pose() {
    check_history(true);
}

fn check_history(playing: bool) {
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
        let end = (opts.at * 30.).round() as u32;
        let first = end.saturating_sub(30);
        let start = end.saturating_sub(47);
        if playing {
            opts.at = f64::from(start) / 30.;
            opts.paused = start != 0;
            opts.from_launch = opts.paused;
            opts.hold_shot = opts.paused;
            opts.check().unwrap();
        }
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        opts.task = Task::Record;
        opts.hold_shot = false;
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
        let reference: Vec<_> = (first * 2..=(end + 3) * 2)
            .map(|frame| {
                let time = film.shot.moment + f64::from(frame) / 60.;
                sample(&mut film, time)
            })
            .collect();
        let check_half = |v: &mut Flight, frame: u32| {
            let time = f64::from(frame) / 60.;
            assert!(v.paused && v.elapsed() == 0.);
            assert_eq!(v.snapshot_mark().unwrap().mark.seconds, time);
            assert_eq!(v.shot.time, v.shot.moment + time);
            let pose = sample(v, v.shot.time);
            assert!(
                pose == reference[(frame - first * 2) as usize],
                "{flags:?}, {frame}"
            );
        };
        let check = |v: &mut Flight, frame| check_half(v, frame * 2);
        if playing {
            if visit.paused {
                assert!(visit.control(&world, ' ').unwrap());
            }
            assert!(!visit.paused);
            assert!(visit.snapshot_mark().is_none());
            // Sample between steering ticks and change camera twice as
            // the birds fly. Let the key arrive between pictures, about
            // 3 ms before the next frame.
            for n in 0..(end - start) * 2 {
                if n == 2 || n == 9 {
                    assert!(visit.control(&world, 'c').unwrap());
                }
                let shift = [0., 0.0042, -0.005, 0.0001, -0.002][n as usize % 5];
                let instant = launch + f64::from(start * 2 + n) / 60. + shift;
                sample(&mut visit, instant);
                assert!(visit.snapshot_mark().is_none());
            }
            let press = launch + f64::from(end) / 30. - 0.003;
            assert!(visit.pause_on_frame(&world, press).unwrap());
        }
        check(&mut visit, end);
        assert!(!visit.control(&world, '⏭').unwrap());
        for frame in (first * 2..end * 2).rev() {
            assert!(visit.control(&world, '<').unwrap());
            check_half(&mut visit, frame);
        }
        assert!(!visit.control(&world, '<').unwrap());
        for frame in first * 2 + 1..=end * 2 {
            assert!(visit.control(&world, '>').unwrap());
            check_half(&mut visit, frame);
        }
        // A whole step from an intermediate picture stays between frames.
        for (key, n) in [('<', 1), (',', 3), ('.', 1), ('>', 0)] {
            assert!(visit.control(&world, key).unwrap());
            check_half(&mut visit, end * 2 - n);
        }
        assert!(visit.control(&world, '⏮').unwrap());
        check(&mut visit, first);
        assert!(!visit.control(&world, '⏮').unwrap());
        assert!(visit.control(&world, '.').unwrap());
        check(&mut visit, first + 1);
        assert!(visit.control(&world, '⏭').unwrap());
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
        // The newest pose now lies three steps beyond the first pause.
        // A short opening still stops at frame zero.
        assert!(visit.control(&world, '⏭').unwrap());
        check(&mut visit, end + 3);
        assert!(visit.control(&world, '⏮').unwrap());
        check(&mut visit, (end + 3).saturating_sub(30));
        assert!(visit.control(&world, '⏭').unwrap());
        check(&mut visit, end + 3);
    }
}

#[test]
fn half_steps_keep_a_short_approach_and_do_not_step_before_launch() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for count in ["0", "16"] {
        let mut opts = moving(count);
        opts.at = 151. / 3000.;
        opts.paused = true;
        opts.from_launch = true;
        opts.check().unwrap();
        let mut flight = Flight::new(&opts, &world, 8192).unwrap();
        for (key, ticks) in [(',', 51), ('<', 1), ('>', 51), ('.', 151), ('⏮', 1)] {
            assert!(flight.control(&world, key).unwrap());
            assert_eq!(
                flight.snapshot_mark().unwrap().mark.seconds,
                f64::from(ticks) / 3000.
            );
        }
        for key in ['<', ',', '⏮'] {
            assert!(!flight.control(&world, key).unwrap());
        }
        assert!(flight.control(&world, '⏭').unwrap());
        for i in 0..47 {
            for key in ['>', '.', '<', '>'] {
                assert!(flight.control(&world, key).unwrap());
            }
            let ticks = 151 + (i + 1) * 150;
            assert_eq!(
                flight.snapshot_mark().unwrap().mark.seconds,
                f64::from(ticks) / 3000.
            );
        }
        assert!(flight.control(&world, '⏮').unwrap());
        assert_eq!(
            flight.snapshot_mark().unwrap().mark.seconds,
            (151. + 47. * 150. - 3000.) / 3000.
        );
        assert!(!flight.control(&world, '<').unwrap());
        assert!(flight.control(&world, ' ').unwrap());
        assert!(!flight.control(&world, '>').unwrap());
        assert!(!flight.control(&world, '<').unwrap());
    }
}

#[test]
fn alternating_step_sizes_keep_the_last_second_with_at_most_sixteen_poses() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut opts = moving("16");
    opts.paused = true;
    opts.at = 9. + 1. / 60.;
    opts.from_launch = true;
    opts.check().unwrap();
    let mut flight = Flight::new(&opts, &world, 8192).unwrap();
    let mut newest = 541;
    for n in 0..160 {
        let half = n % 5 < 3;
        let key = if half { '>' } else { '.' };
        newest += if half { 1 } else { 2 };
        assert!(flight.control(&world, key).unwrap());
        assert_eq!(
            flight.snapshot_mark().unwrap().mark.seconds,
            f64::from(newest) / 60.
        );
        let steps = flight.steps.as_ref().unwrap();
        assert!(steps.poses.len() <= 16);
        assert!(steps.poses[0].0 <= steps.oldest);
        if n % 11 == 0 {
            assert!(flight.control(&world, '⏮').unwrap());
            assert_eq!(
                flight.snapshot_mark().unwrap().mark.seconds,
                f64::from(newest - 60) / 60.
            );
            assert!(!flight.control(&world, '<').unwrap());
            assert!(flight.control(&world, '⏭').unwrap());
        }
    }
    for n in (newest - 60..newest).rev() {
        assert!(flight.control(&world, '<').unwrap());
        assert_eq!(
            flight.snapshot_mark().unwrap().mark.seconds,
            f64::from(n) / 60.
        );
    }
}

#[test]
fn jumping_through_the_last_second_never_extends_it_or_carries_it_to_a_new_pause() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for count in ["0", "16"] {
        let mut visit = Flight::new(&moving(count), &world, 8192).unwrap();
        for key in ['⏮', '⏭'] {
            assert!(!visit.control(&world, key).unwrap());
        }
        let start = visit.shot.moment;
        assert!(visit.pause_on_frame(&world, start).unwrap());
        for _ in 0..100 {
            assert!(visit.control(&world, '.').unwrap());
        }
        for _ in 0..3 {
            assert!(visit.control(&world, '⏮').unwrap());
            assert_eq!(visit.shot.time, start + 70. / 30.);
            assert!(!visit.control(&world, ',').unwrap());
            assert!(visit.control(&world, 'c').unwrap());
            assert!(visit.control(&world, '⏭').unwrap());
            assert_eq!(visit.shot.time, start + 100. / 30.);
            assert!(!visit.control(&world, '⏭').unwrap());
        }
        assert!(visit.control(&world, ',').unwrap());
        assert!(visit.control(&world, ' ').unwrap());
        let resumed = visit.shot.time;
        assert!(visit.pause_on_frame(&world, resumed).unwrap());
        assert!(!visit.control(&world, '⏭').unwrap());
        assert!(!visit.control(&world, '⏮').unwrap());
        assert_eq!(visit.shot.time, resumed);
        assert!(visit.control(&world, '.').unwrap());
        assert!(visit.control(&world, '⏮').unwrap());
        assert!(visit.control(&world, 'n').unwrap());
        assert!(!visit.control(&world, '⏭').unwrap());
        assert!(visit.snapshot_mark().is_none());
    }
}

fn moving(flock: &str) -> Options {
    let options = Options::try_parse_from([
        "fjord",
        "watch",
        "--moment",
        "691",
        "--weather",
        "fair",
        "--ready",
        "--snapshot",
        "--snapshot-mark",
        "--flock",
        flock,
    ])
    .unwrap();
    options.check().unwrap();
    options
}

#[test]
fn a_brief_stall_keeps_the_original_flight_and_the_last_second() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for (gap, pause_during_recovery) in [(250, false), (250, true), (674, false), (750, true)] {
        let opts = moving("16");
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        let at = |v: &Flight, ms, pausing| {
            let elapsed = v.elapsed_at(v.start + std::time::Duration::from_millis(ms), pausing);
            v.picture([1280, 720], elapsed)
        };
        let mut film = Flight::new(
            &Options {
                task: Task::Record,
                snapshot_mark: false,
                snapshot: false,
                ready: false,
                ..opts
            },
            &world,
            8192,
        )
        .unwrap();
        film.scene(&world, &film.shot.clone()).unwrap();
        let mut previous = visit.shot.time;
        // Stop redraws, leaving the clock running so we can check the
        // delay is recovered and the original poses survive a rewind.
        let resume = 1300 + gap;
        let end = 2190;
        for ms in (0..=1300)
            .step_by(20)
            .chain((resume..end).step_by(20))
            .chain([end])
        {
            let picture = at(&visit, ms, false);
            let tick = visit.steering_tick();
            visit.scene(&world, &picture).unwrap();
            assert!(visit.steering_tick() - tick <= u64::from(MAX_STEPS));
            assert!(picture.time > previous || ms == 0);
            previous = picture.time;
            if ms <= 1300 || ms == end {
                assert_eq!(picture.time, visit.shot.moment + ms as f64 / 1000.);
            }
            if ms == resume && pause_during_recovery {
                break;
            }
        }
        let press = at(
            &visit,
            if pause_during_recovery {
                resume + 1
            } else {
                end + 1
            },
            true,
        );
        assert!(visit.pause_on_frame(&world, press.time).unwrap());
        let stop = visit.snapshot_mark().expect("a short stall lost the mark");
        assert!(visit.shot.time >= previous);
        if !pause_during_recovery {
            assert_eq!(stop.mark.seconds, 2.2);
        }
        for _ in 0..PAUSED_BACK_FRAMES {
            assert!(visit.control(&world, ',').unwrap());
        }
        for i in 0..=PAUSED_BACK_FRAMES {
            if i > 0 {
                assert!(visit.control(&world, '.').unwrap());
            }
            let shot = visit.shot.clone();
            let live = visit.scene(&world, &shot).unwrap();
            let original = film.scene(&world, &shot).unwrap();
            assert_eq!(live.common, original.common);
            assert_eq!(live.flocks, original.flocks);
            assert_eq!(visit.steering_tick(), film.steering_tick());
            assert!(visit.instances() == film.instances());
        }
        assert_eq!(visit.snapshot_mark().unwrap().mark, stop.mark);
    }
}

#[test]
fn a_late_callback_keeps_the_bank_even_across_a_long_absence() {
    use std::time::Duration;

    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for (gap_ms, expected_ms) in [(674, 674), (750, 750), (300_000, 1000)] {
        let mut visit = Flight::new(&moving("16"), &world, 8192).unwrap();
        let resumed = visit.start + Duration::from_millis(gap_ms);
        for frame in 0..=30 {
            let now = resumed + Duration::from_millis(frame * 20);
            let elapsed = visit.redraw_elapsed(now);
            let picture = visit.picture([1280, 720], elapsed);
            let tick = visit.steering_tick();
            visit.scene(&world, &picture).unwrap();
            assert!(visit.steering_tick() - tick <= u64::from(MAX_STEPS));
            assert!(
                visit.mark_origin.is_some(),
                "lost the bank after {gap_ms} ms"
            );
            if frame == 30 {
                assert_eq!(
                    picture.time,
                    visit.shot.moment + (expected_ms + 600) as f64 / 1000.
                );
                assert!(visit.pause_on_frame(&world, picture.time).unwrap());
            }
        }
        let paused = visit.snapshot_mark().unwrap().mark;
        for _ in 0..PAUSED_BACK_FRAMES {
            assert!(visit.control(&world, ',').unwrap());
        }
        let earlier = visit.snapshot_mark().unwrap().mark;
        assert_eq!(earlier, Mark::stepped(paused.seconds, -30).unwrap());
    }
}

#[test]
fn catching_up_on_the_fastest_air_leaves_room_for_the_pause() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let opts = Options::try_parse_from([
        "fjord",
        "watch",
        "--cue",
        "still",
        "--speed",
        "37",
        "--flock",
        "16",
        "--weather",
        "fair",
        "--paused",
        "--at",
        "27.451",
        "--from-launch",
        "--ready",
        "--snapshot",
        "--snapshot-mark",
    ])
    .unwrap();
    opts.check().unwrap();
    let mut visit = Flight::new(&opts, &world, 8192).unwrap();
    assert!(visit.control(&world, ' ').unwrap());
    let first = visit.steering_tick();
    let now = visit.start + std::time::Duration::from_millis(4750);
    let elapsed = visit.redraw_elapsed(now);
    let picture = visit.picture([1280, 720], elapsed);
    visit.scene(&world, &picture).unwrap();
    let drawn = visit.steering_tick();
    assert!((7..=8).contains(&(drawn - first)));
    let press = visit.time(visit.elapsed_at(now, true));
    assert!(visit.pause_on_frame(&world, press).unwrap());
    assert!(visit.steering_tick() - drawn <= u64::from(MAX_STEPS));
    assert!(visit.snapshot_mark().is_some());
}

#[test]
fn only_a_recent_replayable_bank_limits_the_live_clock() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut opts = moving("16");
    for (flock, marked, delay) in [
        (16, false, 250),
        (0, true, 250),
        (16, true, 125),
        (16, false, 501),
        (0, true, 300_000),
    ] {
        opts.flock = flock;
        opts.snapshot_mark = marked;
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        let gap = std::time::Duration::from_millis(delay);
        assert_eq!(visit.redraw_elapsed(visit.start + gap), gap.as_secs_f64());
    }
}

#[test]
fn a_paused_retake_uses_the_requested_detail_despite_a_slow_live_frame() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut visit = Flight::new(&moving("16"), &world, 8192).unwrap();
    visit.detail = Detail::Low;
    assert_eq!(visit.picture_detail(Detail::Full), Detail::Low);
    assert!(
        visit
            .pause_on_frame(&world, visit.shot.moment + 0.05)
            .unwrap()
    );
    assert!(visit.snapshot_mark().is_some());
    for requested in [Detail::Full, Detail::Medium, Detail::Low] {
        assert_eq!(visit.picture_detail(requested), requested);
        assert!(visit.control(&world, '.').unwrap());
    }
    assert!(visit.control(&world, ' ').unwrap());
    assert_eq!(visit.picture_detail(Detail::Full), Detail::Low);
    assert!(visit.control(&world, 'n').unwrap());
    assert!(visit.control(&world, ' ').unwrap());
    assert!(visit.paused && visit.snapshot_mark().is_none());
    assert_eq!(visit.picture_detail(Detail::Full), Detail::Low);
}

#[test]
fn a_lost_steering_interval_leaves_the_picture_without_a_mark() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for dropped_on_pause in [false, true] {
        let mut flight = Flight::new(&moving("16"), &world, 8192).unwrap();
        assert!(flight.rewind.is_some());
        let shot = flight.picture([1280, 720], 1.);
        if dropped_on_pause {
            assert!(flight.pause_on_frame(&world, shot.time).unwrap());
        } else {
            flight.scene(&world, &shot).unwrap();
            assert!(flight.control(&world, ' ').unwrap());
        }
        assert!(flight.paused);
        assert!(flight.rewind.is_none());
        assert!(flight.control(&world, '.').unwrap());
        assert!(flight.snapshot_mark().is_none());
    }
}

#[test]
fn repeated_pauses_keep_distinct_histories_and_only_mark_paused_pictures() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for count in ["0", "16"] {
        let mut flight = Flight::new(&moving(count), &world, 8192).unwrap();
        for frame in 0..12 {
            let offset = f64::from(frame) / 30.;
            let time = flight.shot.moment + offset;
            assert!(flight.snapshot_mark().is_none());
            assert!(!flight.control(&world, ',').unwrap());
            assert!(flight.control(&world, 'c').unwrap());
            assert!(flight.pause_on_frame(&world, time).unwrap());
            assert_eq!(flight.snapshot_mark().unwrap().mark.seconds, offset);
            assert_eq!(flight.control(&world, ',').unwrap(), frame > 0);
            assert!(!flight.control(&world, ',').unwrap());
            if frame > 0 {
                assert!(flight.control(&world, '.').unwrap());
            }
            assert_eq!(flight.snapshot_mark().unwrap().mark.seconds, offset);
            assert!(flight.control(&world, ' ').unwrap());
        }
        assert!(
            !flight
                .pause_on_frame(&world, flight.shot.moment + 1200.001)
                .unwrap()
        );
    }
}

#[test]
fn resuming_between_frames_never_rewinds_before_the_new_start() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for count in ["0", "16"] {
        let mut opts = moving(count);
        opts.at = 0.101;
        opts.paused = true;
        opts.from_launch = true;
        opts.check().unwrap();
        let mut flight = Flight::new(&opts, &world, 8192).unwrap();
        // A step from a millisecond keeps its subframe. A new pause
        // still lands on the first whole frame after the key.
        assert!(flight.control(&world, '.').unwrap());
        assert_eq!(flight.snapshot_mark().unwrap().mark.seconds, 403. / 3000.);
        assert!(flight.control(&world, ' ').unwrap());
        let press = flight.shot.moment + 0.196;
        assert!(flight.pause_on_frame(&world, press).unwrap());
        assert_eq!(flight.snapshot_mark().unwrap().mark.seconds, 0.2);
        assert!(flight.control(&world, ',').unwrap());
        assert_eq!(flight.snapshot_mark().unwrap().mark.seconds, 5. / 30.);
        assert!(!flight.control(&world, ',').unwrap());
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
    for ticks in [203, 103] {
        assert!(visit.control(&world, ',').unwrap());
        assert_eq!(
            visit.snapshot_mark().unwrap().mark.seconds,
            f64::from(ticks) / 3000.
        );
    }
    assert!(visit.control(&world, ',').unwrap());
    assert_eq!(visit.snapshot_mark().unwrap().mark.seconds, 0.001);
    assert!(!visit.control(&world, ',').unwrap());
    for _ in 0..3 {
        assert!(visit.control(&world, '.').unwrap());
    }
    assert_eq!(visit.snapshot_mark().unwrap().mark.seconds, 0.101);
}
