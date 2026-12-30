use super::*;

#[test]
fn clip_mix_is_a_separate_choice_for_one_offline_mp4() {
    let accepts = |extra: &[&str]| {
        let args = [
            "fjord",
            "record",
            "--mp4",
            "film.mp4",
            "--clip-mix",
            "70,40,0",
        ];
        Options::try_parse_from(args.into_iter().chain(extra.iter().copied()))
            .is_ok_and(|o| o.check().is_ok())
    };
    assert!(accepts(&[]));
    assert!(accepts(&[
        "--fps", "30", "--frames", "900", "--speed", "37"
    ]));
    assert!(accepts(&[
        "--fps",
        "24",
        "--frames",
        "24",
        "--exposures",
        "4"
    ]));
    assert!(!accepts(&["--fps", "30", "--frames", "901"]));
    for arg in ["--audio", "--idle"] {
        assert!(!accepts(&[arg]), "{arg}");
    }
    assert!(
        Options::cli()
            .try_get_matches_from([
                "fjord",
                "--desktop-v1",
                "--clip-mix",
                "10,90,30",
                "--mp4",
                "film.mp4"
            ])
            .is_err()
    );
    for bad in ["0,0,0", "3,101,0", "3,4", "0,-1,0", "2,3,4,5"] {
        assert!(
            !Options::try_parse_from(["fjord", "record", "--mp4", "film.mp4", "--clip-mix", bad])
                .is_ok_and(|o| o.check().is_ok())
        );
    }
    for task in [
        "record", "watch", "still", "scene", "bench", "track", "inspect",
    ] {
        assert!(
            !Options::try_parse_from(["fjord", task, "--clip-mix", "10,90,30"])
                .is_ok_and(|o| o.check().is_ok())
        );
    }
    assert_eq!(Options::studio_info()["clip_mix"], true);
}

#[test]
fn idle_openings_can_be_recorded_without_window_controls() {
    let accepts = |task, flags: &[&str]| {
        Options::try_parse_from(
            ["fjord", task, "--idle"]
                .into_iter()
                .chain(flags.iter().copied()),
        )
        .is_ok_and(|opts| opts.check().is_ok())
    };
    assert!(accepts("watch", &[]));
    assert!(accepts(
        "watch",
        &["--ready", "--ignore-pointer-motion", "--stop-after", "15"]
    ));
    assert!(Options::try_parse_from(["fjord", "watch", "--ignore-pointer-motion"]).is_err());
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--ignore-pointer-motion"])
            .is_err()
    );
    for task in ["still", "record", "track"] {
        assert!(accepts(task, &["--flock", "1024", "--moment", "209076"]));
        for switch in [
            "--fullscreen",
            "--audio",
            "--ready",
            "--ignore-pointer-motion",
            "--snapshot",
            "--paused",
        ] {
            assert!(!accepts(task, &[switch]));
        }
    }
    assert!(!accepts(
        "scene",
        &["--moment", "209076", "--weather", "mist"]
    ));
    for task in ["inspect", "bench"] {
        assert!(!accepts(task, &[]));
    }
}

#[test]
fn sparse_samples_always_begin_at_the_first_exposure() {
    let accepts = |task, times, extra: &[&str]| {
        Options::try_parse_from(
            ["fjord", task, "--sample-at", times]
                .into_iter()
                .chain(extra.iter().copied()),
        )
        .is_ok_and(|o| o.check().is_ok())
    };
    for task in [
        "watch", "bench", "still", "inspect", "scene", "track", "record",
    ] {
        assert_eq!(
            accepts(task, "0,0.008,1.3,120,460.5,1060.3,1200", &[]),
            matches!(task, "track" | "record")
        );
    }
    for times in [
        "",
        "3",
        "0,1,1",
        "0,3,1",
        "0,-1",
        "0,1200.01",
        "0,NaN",
        "0,inf",
    ] {
        assert!(!accepts("track", times, &[]));
    }
    for extra in [
        &["--frames", "1"][..],
        &["--fps", "60"],
        &["--exposures", "2"],
        &["--from-launch"],
        &["--mp4", "test.mp4"],
    ] {
        assert!(!accepts("record", "0,1", extra));
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--desktop-v1", "--sample-at", "0,1"])
            .is_err()
    );
}

#[test]
fn only_an_even_recording_can_be_sent_to_an_encoder() {
    let check = |args: &[&str]| {
        Options::try_parse_from(["fjord"].into_iter().chain(args.iter().copied()))
            .is_ok_and(|o| o.check().is_ok())
    };
    for task in ["watch", "bench", "still", "inspect", "scene", "track"] {
        assert!(!check(&[task, "--mp4", "clip.mp4"]));
    }
    assert!(!check(&["record", "--mp4", "clip.png"]));
    assert!(!check(&[
        "record",
        "--mp4",
        "clip.mp4",
        "--output",
        "frame.png"
    ]));
    assert!(!check(&[
        "record", "--mp4", "clip.mp4", "--size", "495x270"
    ]));
    assert!(check(&["record", "--mp4", "clip.MP4"]));
    assert!(check(&["record", "--size", "495x270"]));
    for (size, valid) in [("248x136", true), ("248x135", false)] {
        assert_eq!(
            check(&[
                "record",
                "--mp4",
                "clip.mp4",
                "--size",
                "495x270",
                "--panels",
                "495x270+0+0",
                "--panel-size",
                size
            ]),
            valid
        );
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--desktop-v1", "--mp4", "out.mp4"])
            .is_err()
    );
}

#[test]
fn a_lead_in_is_bounded_and_never_part_of_a_desktop_launch() {
    for task in ["still", "record", "track", "bench", "watch", "inspect"] {
        for offset in [
            "-1",
            "0",
            "19.5",
            "120",
            "120.1",
            "1060.3",
            "1200",
            "1200.01",
            "999999999",
        ] {
            let opts =
                Options::try_parse_from(["fjord", task, "--at", offset, "--from-launch"]).unwrap();
            assert_eq!(
                opts.check().is_ok(),
                matches!(task, "still" | "record" | "track")
                    && matches!(offset, "0" | "19.5" | "120" | "120.1" | "1060.3" | "1200")
            );
        }
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--desktop-v1", "--from-launch"])
            .is_err()
    );
}

#[test]
fn only_stills_and_recordings_can_hold_the_shutter_open() {
    for bad in ["0", "257", "-1"] {
        assert!(Options::try_parse_from(["fjord", "still", "--exposures", bad]).is_err());
    }
    for task in ["watch", "bench", "track", "inspect"] {
        let options = Options::try_parse_from(["fjord", task, "--exposures", "7"]).unwrap();
        assert!(options.check().is_err());
    }
    for task in ["still", "record"] {
        for angle in ["0", "360.001", "NaN", "inf"] {
            let options =
                Options::try_parse_from(["fjord", task, "--exposures", "7", "--shutter", angle])
                    .unwrap();
            assert!(options.check().is_err());
        }
        for count in ["2", "7", "256"] {
            let options =
                Options::try_parse_from(["fjord", task, "--exposures", count, "--shutter", "360"])
                    .unwrap();
            options.check().unwrap();
        }
        let bare = Options::try_parse_from(["fjord", task, "--shutter", "84"]).unwrap();
        assert!(bare.check().is_err());
    }
}

#[test]
fn portraits_are_independent_of_capture_crops() {
    let parse = |task, cue, area| {
        Options::try_parse_from([
            "fjord",
            task,
            "--cue",
            cue,
            "--size",
            "3840x2560",
            "--portrait-area",
            area,
        ])
        .unwrap()
    };
    let area = "2400x1350+1440+100";
    for task in ["still", "record"] {
        for cue in ["profile", "lookout"] {
            let mut opts = parse(task, cue, area);
            opts.check().unwrap();
            opts.panels.push([0, 0, 1440, 2560]);
            opts.panel_size = Some([720, 1280]);
            opts.check().unwrap();
            assert_eq!(opts.portrait_area, Some([1440, 100, 2400, 1350]));
            for invalid in ["2400x1350+1441+100", "2400x1350+0+1211", "1x1+4294967295+0"] {
                assert!(parse(task, cue, invalid).check().is_err());
            }
        }
        let clock = Options::try_parse_from([
            "fjord",
            task,
            "--moment",
            "292.25",
            "--size",
            "3840x2560",
            "--portrait-area",
            area,
        ])
        .unwrap();
        clock.check().unwrap();
        assert_eq!(clock.portrait_area, Some([1440, 100, 2400, 1350]));
        parse(task, "great", area).check().unwrap();
        assert!(parse(task, "great", "2400x1350+1441+100").check().is_err());
    }
    let mut tracking = parse("track", "great", area);
    tracking.panels.push([1440, 0, 2400, 1350]);
    tracking.check().unwrap();
    assert!(
        parse("track", "great", "2400x1350+1441+100")
            .check()
            .is_err()
    );
    tracking.panel_size = Some([1200, 675]);
    assert!(tracking.check().is_err());
    for task in ["watch", "bench", "inspect"] {
        assert!(parse(task, "profile", area).check().is_err());
    }
}

#[test]
fn one_panel_can_have_its_own_capture_resolution() {
    let parse = |task, panels| {
        Options::try_parse_from([
            "fjord",
            task,
            "--size",
            "9728x4096",
            "--panels",
            panels,
            "--panel-size",
            "1440x2560",
        ])
        .unwrap()
    };
    for task in ["still", "record"] {
        let options = parse(task, "2304x4096+7424+0");
        options.check().unwrap();
        let layout = options.layout().unwrap();
        assert_eq!(layout.size, [9728, 4096]);
        assert_eq!(options.panel_size, Some([1440, 2560]));
        assert_eq!(layout.panels, [[7424, 0, 2304, 4096]]);
        assert!(parse(task, "2304x4096+7425+0").check().is_err());
        assert!(
            parse(task, "2304x4096+0+0,2304x4096+7424+0")
                .check()
                .is_err()
        );
    }
    for task in ["watch", "track", "bench", "inspect"] {
        assert!(parse(task, "2304x4096+0+0").check().is_err());
    }
    let missing = Options::try_parse_from(["fjord", "still", "--panel-size", "1440x2560"]).unwrap();
    assert!(missing.check().is_err());
}
