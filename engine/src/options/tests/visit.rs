use super::*;

#[test]
fn listing_screens_is_separate_from_playback_and_the_desktop() {
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--list-screens"])
            .is_ok()
    );
    for flag in ["--span", "--stats", "--desktop-v1", "scene", "watch"] {
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--list-screens", flag])
                .is_err()
        );
    }
}

#[test]
fn only_selected_outputs_join_the_flight() {
    let opts = Options::try_parse_from(["fjord", "--span"]).unwrap();
    assert!(opts.selected_output(None) && opts.selected_output(Some("new")));
    for mode in ["--span", "--mirror"] {
        let opts = Options::try_parse_from(["fjord", mode, "--show-on", "A-1,B-2"]).unwrap();
        opts.check().unwrap();
        assert!(opts.selected_output(Some("A-1")) && opts.selected_output(Some("B-2")));
        assert!(!opts.selected_output(Some("A-12")) && !opts.selected_output(None));
    }
    for selection in [
        "a,,b",
        "a,a",
        "a b",
        "a/b",
        "a,b,c,d,e,f,g,h,i",
        &"a".repeat(129),
    ] {
        assert!(
            Options::try_parse_from(["fjord", "--span", "--show-on", selection])
                .unwrap()
                .check()
                .is_err()
        );
    }
    assert!(
        Options::try_parse_from(["fjord", "--show-on", "a"])
            .unwrap()
            .check()
            .is_err()
    );
    for flags in [
        vec!["--desktop-v1"],
        vec!["--span", "--panels", "800x600+0+0"],
    ] {
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--show-on", "a"].into_iter().chain(flags))
                .is_err()
        );
    }
}

#[test]
fn mirrors_are_an_alternative_to_a_span_in_standalone_watch() {
    let parse = |args: &[&str]| {
        Options::cli().try_get_matches_from(
            ["fjord", "watch", "--mirror"]
                .into_iter()
                .chain(args.iter().copied()),
        )
    };
    assert!(parse(&["--size", "1920x1080", "--paused"]).is_ok());
    for flags in [
        vec!["--fullscreen"],
        vec!["--span"],
        vec!["--panels", "800x600+0+0"],
        vec!["--desktop-v1"],
    ] {
        assert!(parse(&flags).is_err());
    }
    for task in ["record", "track", "still", "scene", "inspect", "bench"] {
        let options = Options::try_parse_from(["fjord", task, "--mirror"]).unwrap();
        assert!(options.check().is_err());
    }
}

#[test]
fn only_standalone_visits_can_follow_power() {
    let accepts = |args: &[&str]| {
        Options::try_parse_from(["fjord"].iter().chain(args))
            .is_ok_and(|options| options.check().is_ok())
    };
    assert!(accepts(&[
        "watch",
        "--follow-power",
        "--adaptive",
        "--fps",
        "60"
    ]));
    assert!(accepts(&["--follow-power", "--idle", "--ready", "--span"]));
    assert!(accepts(&["watch", "--follow-power", "--fps", "24"]));
    for task in ["record", "still", "bench", "track", "inspect", "scene"] {
        assert!(!accepts(&[task, "--follow-power"]));
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--follow-power"])
            .is_err()
    );
}

#[test]
fn ready_is_only_for_standalone_launchers() {
    let accepts = |args: &[&str]| {
        Options::try_parse_from(["fjord"].iter().chain(args))
            .is_ok_and(|options| options.check().is_ok())
    };
    assert!(accepts(&["watch", "--ready", "--paused"]));
    assert!(accepts(&["--snapshot", "--ready", "--state", "inlet"]));
    assert!(accepts(&["watch", "--idle", "--ready"]));
    assert!(!accepts(&["watch", "--idle", "--ready", "--snapshot"]));
    for arg in [
        "--stats", "record", "still", "bench", "track", "inspect", "scene",
    ] {
        assert!(!accepts(&[arg, "--ready"]));
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--ready"])
            .is_err()
    );
}

#[test]
fn snapshots_need_a_deliberate_interactive_flight() {
    let accepts = |args: &[&str]| {
        Options::try_parse_from(["fjord"].iter().chain(args))
            .is_ok_and(|options| options.check().is_ok())
    };
    assert!(accepts(&["watch", "--snapshot", "--state", "inlet"]));
    assert!(accepts(&["--snapshot", "--mirror", "--show-on", "A"]));
    assert!(accepts(&["--snapshot", "--sky", "local", "--paused"]));
    assert!(accepts(&["--snapshot", "--replay", "flight.json"]));
    for arg in [
        "--idle", "record", "still", "bench", "track", "inspect", "scene",
    ] {
        assert!(!accepts(&[arg, "--snapshot"]));
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--snapshot"])
            .is_err()
    );
}

#[test]
fn bookmarks_are_explicit_and_only_saved_while_watching() {
    let parse = |args| Options::try_parse_from(args).map(|options| options.check());
    assert!(
        parse(vec!["fjord", "--bookmarks", "shots"])
            .unwrap()
            .is_ok()
    );
    for task in ["still", "record", "track", "bench", "inspect"] {
        assert!(
            parse(vec!["fjord", task, "--bookmarks", "shots"])
                .unwrap()
                .is_err()
        );
    }
    assert!(
        parse(vec!["fjord", "--idle", "--bookmarks", "shots"])
            .unwrap()
            .is_err()
    );
    for task in ["watch", "still", "record"] {
        assert!(
            parse(vec!["fjord", task, "--replay", "wing.json", "--at", "-30"])
                .unwrap()
                .is_ok()
        );
    }
    for task in ["inspect", "track", "bench"] {
        assert!(
            parse(vec!["fjord", task, "--replay", "wing.json"])
                .unwrap()
                .is_err()
        );
    }
    for (name, value) in [
        ("--cue", "great"),
        ("--moment", "100"),
        ("--seed", "1"),
        ("--detail", "low"),
    ] {
        assert!(parse(vec!["fjord", "--replay", "wing.json", name, value]).is_err());
    }
}

#[test]
fn presentation_feedback_has_a_separate_stream() {
    let parse = |path| {
        Options::try_parse_from(["fjord", "--timings", "queue.csv", "--feedback", path])
            .unwrap()
            .check()
    };
    assert!(parse("queue.csv").is_err());
    assert!(parse("feedback.csv").is_ok());
}

#[test]
fn diagnostics_have_their_own_output_file() {
    for args in [
        vec!["--timings", "trace.csv"],
        vec!["--timings", "times.csv", "--feedback", "trace.csv"],
        vec!["--replay", "trace.csv"],
        vec!["--pack", "trace.csv"],
    ] {
        let options = Options::try_parse_from(
            ["fjord", "watch", "--diagnostics", "trace.csv"]
                .into_iter()
                .chain(args),
        )
        .unwrap();
        assert!(options.check().is_err());
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--desktop-v1", "--diagnostics", "trace.csv"])
            .is_err()
    );
}

#[test]
fn only_a_standalone_watch_can_end_on_a_timer() {
    use clap::FromArgMatches;
    let accepts = |args: &[&str]| {
        Options::cli()
            .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
            .and_then(|m| Options::from_arg_matches(&m))
            .is_ok_and(|o| o.check().is_ok())
    };
    assert!(accepts(&["--stop-after", "1", "--paused"]));
    assert!(accepts(&["watch", "--span", "--stop-after", "86400"]));
    assert!(accepts(&["watch", "--idle", "--stop-after", "20"]));
    for value in ["0", "-1", "1.5", "86401"] {
        assert!(!accepts(&["--stop-after", value]));
    }
    for mode in ["still", "record", "bench", "track", "scene", "--desktop-v1"] {
        assert!(!accepts(&[mode, "--stop-after", "20"]), "{mode}");
    }
}

#[test]
fn hold_the_first_picture_only_in_a_window() {
    let args =
        Options::try_parse_from(["fjord", "--paused", "--moment", "91280", "--at", "812.25"])
            .unwrap();
    args.check().unwrap();
    assert!(args.paused);
    assert!(!args.locked);
    assert_eq!(args.moment.unwrap() + args.at, 92092.25);
    for task in ["still", "record", "bench", "track"] {
        let request = Options::try_parse_from(["fjord", task, "--paused"]).unwrap();
        assert!(request.check().is_err());
    }
}
