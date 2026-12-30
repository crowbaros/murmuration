use super::*;

#[test]
fn speed_stays_bounded_and_out_of_desktop_v1_and_study_bookmarks() {
    let accepts = |args: &[&str]| {
        Options::cli()
            .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
            .is_ok()
    };
    for speed in ["25", "48", "75", "100"] {
        assert!(accepts(&["watch", "--speed", speed]));
        assert!(accepts(&["record", "--speed", speed, "--gentle"]));
        assert!(accepts(&["track", "--speed", speed, "--sample-at", "0,1"]));
        assert!(!accepts(&["watch", "--desktop-v1", "--speed", speed]));
        assert!(!accepts(&[
            "watch",
            "--bookmarks",
            "pins",
            "--speed",
            speed
        ]));
    }
    for speed in ["0", "24", "101", "302", "0.5", "50%", "fast", "-5"] {
        assert!(!accepts(&["watch", "--speed", speed]));
    }
    assert!(
        Options::try_parse_from(["fjord", "inspect", "--speed", "50"])
            .unwrap()
            .check()
            .is_err()
    );
}

#[test]
fn exclusions_are_distinct_spectacles_and_never_desktop_policy() {
    let accepts = |task, names, extra: &[&str]| {
        Options::try_parse_from(
            ["fjord", task, "--exclude", names]
                .into_iter()
                .chain(extra.iter().copied()),
        )
        .is_ok_and(|options| options.check().is_ok())
    };
    let all = "great,eclipse,passage,plume,still,inversion,leviathan,awakening,last";
    for task in ["watch", "still", "record", "track", "bench"] {
        assert!(accepts(task, all, &[]));
        assert!(accepts(task, "passage", &["--gentle", "--natural"]));
    }
    assert!(!accepts("inspect", "passage", &[]));
    assert!(!accepts("watch", "still", &["--bookmarks", "album"]));
    for names in [
        "",
        "Passage",
        "great,great",
        "plume,",
        "last, eclipse",
        "gaze",
        "free",
    ] {
        assert!(!accepts("watch", names, &[]), "{names}");
    }
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--exclude", "last"])
            .is_err()
    );
}

#[test]
fn held_seasons_and_calendar_dates_have_separate_inputs() {
    let accepts = |extra: &[&str]| {
        Options::try_parse_from(["fjord"].into_iter().chain(extra.iter().copied()))
            .is_ok_and(|o| o.check().is_ok())
    };
    for season in ["winter", "summer", "autumn", "spring"] {
        for task in ["watch", "still", "record", "bench", "track"] {
            assert!(accepts(&[task, "--season", season]));
        }
        assert!(accepts(&["--cue", "great", "--season", season]));
        assert!(accepts(&["--sky", "fjord", "--season", season]));
        assert!(!accepts(&["inspect", "--season", season]));
        assert!(!accepts(&["--bookmarks", "file", "--season", season]));
        assert!(!accepts(&["--replay", "file", "--season", season]));
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--season", season])
                .is_err()
        );
    }
    assert!(accepts(&["--season", "calendar", "--sky", "local"]));
    assert!(accepts(&["--season", "calendar", "--sky", "fjord"]));
    assert!(!accepts(&["--season", "calendar", "--moment", "100"]));
    assert!(!accepts(&["--season", "snow"]));
}

#[test]
fn calendar_light_needs_a_valid_opening_and_stays_out_of_idle_sessions() {
    let accepts = |task, sky, extra: &[&str]| {
        Options::try_parse_from(
            ["fjord", task, "--sky", sky]
                .into_iter()
                .chain(extra.iter().copied()),
        )
        .is_ok_and(|o| o.check().is_ok())
    };
    for sky in ["local", "fjord"] {
        for task in ["watch", "still", "record", "track", "bench"] {
            assert!(accepts(task, sky, &[]));
            assert!(accepts(task, sky, &["--moment", "-820540800"]));
            assert!(!accepts(task, sky, &["--moment", "-820540801"]));
            assert!(!accepts(task, sky, &["--moment", "2335219200"]));
            assert!(!accepts(
                task,
                sky,
                &["--moment", "2335219199", "--at", "1"]
            ));
        }
        for extra in [
            &["--cue", "great"][..],
            &["--replay", "scene"],
            &["--bookmarks", "place"],
        ] {
            assert!(!accepts("watch", sky, extra));
        }
        assert!(!accepts("inspect", sky, &[]));
        assert!(!accepts("scene", sky, &["--weather", "fair"]));
        assert_eq!(
            accepts("scene", sky, &["--weather", "fair", "--moment", "5"]),
            sky == "fjord"
        );
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--sky", sky])
                .is_err()
        );
    }
}

#[test]
fn steering_is_explicit_and_never_silently_lost_in_a_bookmark() {
    for task in ["watch", "still", "track", "record", "bench"] {
        let args = Options::try_parse_from(["fjord", task, "--flock", "8192"]).unwrap();
        args.check().unwrap();
        assert_eq!(args.flock, 8192);
    }
    assert_eq!(Options::try_parse_from(["fjord"]).unwrap().flock, 0);
    assert!(
        Options::try_parse_from(["fjord", "inspect", "--flock", "1"])
            .unwrap()
            .check()
            .is_err()
    );
    assert!(Options::try_parse_from(["fjord", "--flock", "8193"]).is_err());
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "--desktop-v1", "--flock", "512"])
            .is_err()
    );
    for option in ["--replay", "--bookmarks"] {
        assert!(Options::try_parse_from(["fjord", "--flock", "512", option, "place"]).is_err());
    }
}

#[test]
fn a_seeded_weather_cycle_has_one_start_and_no_path_to_private_state() {
    use clap::FromArgMatches;
    let accepts = |args: &[&str]| {
        Options::cli()
            .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
            .and_then(|matches| Options::from_arg_matches(&matches))
            .is_ok_and(|options| options.check().is_ok())
    };
    for task in ["watch", "record", "still", "track"] {
        for minute in ["0", "60", "240", "720"] {
            assert!(accepts(&[
                task,
                "--weather",
                "cycle",
                "--weather-minute",
                minute
            ]));
        }
        assert!(!accepts(&[task, "--weather", "cycle"]));
        assert!(!accepts(&[task, "--weather-minute", "240"]));
        for bad in ["-1", "721", "60s", "65536", "4.5"] {
            assert!(!accepts(&[
                task,
                "--weather",
                "cycle",
                "--weather-minute",
                bad
            ]));
        }
        for name in ["mist", "changing", "clearing"] {
            assert!(!accepts(&[
                task,
                "--weather",
                name,
                "--weather-minute",
                "0"
            ]));
        }
    }
    for option in ["--state", "--replay", "--bookmarks"] {
        assert!(!accepts(&[
            "watch",
            "--weather",
            "cycle",
            "--weather-minute",
            "7",
            option,
            "file"
        ]));
    }
    assert!(!accepts(&[
        "watch",
        "--desktop-v1",
        "--weather",
        "cycle",
        "--weather-minute",
        "0"
    ]));
}

#[test]
fn weather_is_explicit_and_persistent_state_belongs_to_a_single_live_world() {
    for task in ["still", "record", "track", "bench", "inspect"] {
        assert!(
            Options::try_parse_from(["fjord", task, "--state", "state"])
                .unwrap()
                .check()
                .is_err()
        );
    }
    for arg in ["--replay", "--bookmarks", "--weather"] {
        assert!(Options::try_parse_from(["fjord", "--state", "state", arg, "mist"]).is_err());
    }
    for task in ["still", "record", "track", "bench", "watch"] {
        assert!(
            Options::try_parse_from(["fjord", task, "--weather", "rain"])
                .unwrap()
                .check()
                .is_ok()
        );
    }
    assert!(
        Options::try_parse_from(["fjord", "--state", "state"])
            .unwrap()
            .check()
            .is_ok()
    );
}
