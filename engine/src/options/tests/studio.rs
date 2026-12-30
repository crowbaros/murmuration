use super::*;

#[test]
fn a_time_mark_is_only_for_explicit_scene_work() {
    assert!(Options::try_parse_from(["fjord", "watch", "--at-mark"]).is_err());
    for flags in [
        &["--mark", "0:09:01"][..],
        &["--replay", "turn.json", "--at-mark"],
    ] {
        assert!(
            Options::cli()
                .try_get_matches_from(
                    ["fjord", "watch", "--desktop-v1"]
                        .into_iter()
                        .chain(flags.iter().copied())
                )
                .is_err()
        );
    }
}

#[test]
fn hold_shot_keeps_one_replayable_flock_without_taking_over_a_private_pipe() {
    let accepts = |task, flags: &[&str]| {
        Options::try_parse_from(
            [
                "fjord",
                task,
                "--hold-shot",
                "--from-launch",
                "--at",
                "19.5",
            ]
            .into_iter()
            .chain(flags.iter().copied()),
        )
        .is_ok_and(|opts| opts.check().is_ok())
    };
    assert!(accepts("still", &["--flock", "2048", "--sky", "fjord"]));
    let paused = [
        "--paused",
        "--ready",
        "--snapshot",
        "--snapshot-mark",
        "--moment",
        "691",
        "--weather",
        "fair",
        "--flock",
        "2048",
    ];
    assert!(accepts("watch", &paused));
    let live = Options::try_parse_from(
        ["fjord", "watch", "--hold-shot"]
            .into_iter()
            .chain(paused.into_iter().skip(1)),
    )
    .unwrap();
    live.check().unwrap();
    assert!(!live.from_launch && !live.paused);
    let still =
        Options::try_parse_from(["fjord", "still", "--hold-shot", "--flock", "16"]).unwrap();
    assert!(still.check().is_err());
    for flag in ["--paused", "--snapshot", "--snapshot-mark", "--ready"] {
        let missing = paused
            .into_iter()
            .filter(|&s| s != flag)
            .collect::<Vec<_>>();
        assert!(!accepts("watch", &missing), "{flag}");
    }
    assert!(!accepts("watch", &paused[..8]));
    for flags in [
        &["--sky", "local"][..],
        &["--idle"],
        &["--desktop-v1"],
        &["--panels", "320x180+0+0", "--span"],
    ] {
        assert!(!accepts("watch", &[&paused[..], flags].concat()));
    }
    for task in ["watch", "record", "bench", "scene", "track", "inspect"] {
        assert!(!accepts(task, &["--flock", "2048"]));
    }
    assert!(!accepts("still", &[]));
    for flags in [
        &["--idle"][..],
        &["--exposures", "3"],
        &["--sky", "local"],
        &["--panels", "320x180+0+0"],
        &["--portrait-area", "320x180+0+0"],
    ] {
        let extra = [&["--flock", "2048"][..], flags].concat();
        assert!(!accepts("still", &extra));
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--hold-shot"])
            .is_err()
    );
}

#[test]
fn held_clip_is_a_short_studio_mp4_with_a_private_request_pipe() {
    let accepts = |flags: &[&str]| {
        Options::try_parse_from(
            [
                "fjord",
                "record",
                "--hold-shot",
                "--from-launch",
                "--flock",
                "16",
            ]
            .into_iter()
            .chain(flags.iter().copied()),
        )
        .is_ok_and(|opts| opts.check().is_ok())
    };
    let clip = ["--mp4", "preview.mp4", "--fps", "30"];
    assert!(accepts(&clip));
    assert!(accepts(&[&clip[..], &["--frames", "900"]].concat()));
    for extra in [
        &["--frames", "901"][..],
        &["--sky", "local"],
        &["--exposures", "2"],
        &["--idle"],
        &["--panels", "640x360+0+0"],
    ] {
        assert!(!accepts(&[&clip[..], extra].concat()), "{extra:?}");
    }
    assert!(!accepts(&["--fps", "30"]));
    let fast = ["--mp4", "preview.mp4", "--fps", "60"];
    assert!(accepts(&[&fast[..], &["--frames", "1800"]].concat()));
    assert!(!accepts(&[&fast[..], &["--frames", "1801"]].concat()));
    for fps in ["24", "48", "120"] {
        assert!(!accepts(&["--mp4", "preview.mp4", "--fps", fps]));
    }
    assert_eq!(
        Options::studio_info()["held_clip_fps"],
        serde_json::json!([30, 60])
    );
    assert_eq!(Options::studio_info()["held_clip"], true);
}

#[test]
fn studio_can_check_the_player_without_starting_a_visit() {
    let info = Options::studio_info();
    assert_eq!(info["max_lead_seconds"], 1200);
    for name in [
        "--from-launch",
        "--follow-power",
        "--ignore-pointer-motion",
        "--hold-shot",
        "--soft-light",
        "--spectacle-times",
    ] {
        assert!(
            info["options"]
                .as_array()
                .unwrap()
                .iter()
                .any(|s| s == name)
        );
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--studio-info"])
            .is_ok()
    );
    for flag in [
        "--desktop-v1",
        "watch",
        "scene",
        "--list-screens",
        "--stats",
    ] {
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--studio-info", flag])
                .is_err()
        );
    }
}

#[test]
fn spectacle_times_never_launch_a_window_or_request_a_private_sky() {
    let check = |extra: &[&str]| {
        Options::try_parse_from(["fjord"].into_iter().chain(extra.iter().copied()).chain([
            "--spectacle-times",
            "--weather",
            "mist",
            "--moment",
            "165900",
        ]))
        .is_ok_and(|o| o.check().is_ok())
    };
    assert!(check(&["scene", "--sky", "fjord"]));
    for task in ["watch", "record", "still", "track", "bench", "inspect"] {
        assert!(!check(&[task]));
    }
    assert!(!check(&["scene", "--cue", "passage"]));
    assert!(!check(&["scene", "--sky", "local"]));
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--spectacle-times"])
            .is_err()
    );
}

#[test]
fn watch_from_launch_is_a_paused_visit_without_a_live_checkpoint() {
    let accepts = |args: &[&str]| {
        Options::try_parse_from(
            ["fjord", "watch", "--from-launch", "--paused"]
                .into_iter()
                .chain(args.iter().copied()),
        )
        .is_ok_and(|opts| opts.check().is_ok())
    };
    assert!(accepts(&[
        "--at",
        "1200",
        "--flock",
        "2048",
        "--ready",
        "--snapshot"
    ]));
    assert!(accepts(&[
        "--replay",
        "visit.json",
        "--at",
        "19.5",
        "--mirror"
    ]));
    assert!(accepts(&["--at", "0", "--speed", "25", "--gentle"]));
    assert!(!accepts(&["--idle"]));
    assert!(!accepts(&["--state", "inlet"]));
    assert!(!accepts(&["--at", "-0.5"]));
    assert!(!accepts(&["--at", "1200.01"]));
    assert_eq!(Options::studio_info()["watch_from_launch"], true);
    assert_eq!(Options::studio_info()["paused_step_fps"], 30);
    assert_eq!(Options::studio_info()["paused_half_steps"], true);
    assert_eq!(Options::studio_info()["mark_subframes"], 200);
    assert_eq!(Options::studio_info()["paused_back_frames"], 30);
    assert_eq!(Options::studio_info()["paused_history_keys"], true);
    assert_eq!(Options::studio_info()["held_rewind"], true);
}

#[test]
fn a_snapshot_mark_needs_an_explicit_replayable_opening() {
    let accepts = |args: &[&str]| {
        Options::try_parse_from(
            [
                "fjord",
                "watch",
                "--snapshot-mark",
                "--ready",
                "--snapshot",
                "--paused",
            ]
            .into_iter()
            .chain(args.iter().copied()),
        )
        .is_ok_and(|o| o.check().is_ok())
    };
    assert!(accepts(&["--moment", "0", "--weather", "clearing"]));
    assert!(accepts(&[
        "--cue",
        "still",
        "--weather",
        "fair",
        "--from-launch",
        "--at",
        "9.1"
    ]));
    assert!(accepts(&[
        "--sky",
        "fjord",
        "--moment",
        "36",
        "--weather",
        "changing"
    ]));
    for args in [
        &["--weather", "rain"][..],
        &["--moment", "36"],
        &["--moment", "36", "--weather", "mist", "--at", "5"],
        &["--moment", "36", "--weather", "mist", "--sky", "local"],
        &[
            "--moment",
            "36",
            "--weather",
            "mist",
            "--bookmarks",
            "shots",
        ],
        &["--moment", "36", "--state", "weather"],
        &["--sky", "fjord", "--weather", "changing"],
        &["--moment", "36", "--weather", "fair", "--idle"],
    ] {
        assert!(!accepts(args), "{args:?}");
    }
    let args = [
        "fjord",
        "watch",
        "--ready",
        "--snapshot",
        "--snapshot-mark",
        "--paused",
        "--weather",
        "rain",
        "--moment",
        "0",
    ];
    let moving =
        Options::try_parse_from(args.into_iter().filter(|arg| *arg != "--paused")).unwrap();
    moving.check().unwrap();
    assert_eq!(Options::studio_info()["pause_after_playback"], true);
    for flag in ["--ready", "--snapshot"] {
        assert!(
            !Options::try_parse_from(args.into_iter().filter(|arg| *arg != flag))
                .is_ok_and(|o| o.check().is_ok()),
            "{flag}"
        );
    }
    assert!(
        Options::cli()
            .try_get_matches_from(args.into_iter().chain(["--desktop-v1"]))
            .is_err()
    );
}
