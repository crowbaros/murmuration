use crate::{flight::Flight, opening::Opening, options::Options, world::World};
use clap::Parser;
use serde_json::{Value, json};

fn flight(world: &World, flags: &[&str], soft: bool) -> Flight {
    let mut args = Options::try_parse_from(
        ["fjord", "record", "--flock", "32", "--weather", "changing"]
            .into_iter()
            .chain(flags.iter().copied()),
    )
    .unwrap();
    args.soft_light = soft;
    args.check().unwrap();
    Flight::new(&args, world, 8192).unwrap()
}

#[test]
fn the_slow_shadow_follows_the_spiral_without_changing_the_flight() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &["--cue", "eclipse"][..],
        &["--moment", "3283.755", "--locked"],
    ] {
        let [mut original, mut soft] = [false, true].map(|flag| flight(&world, flags, flag));
        let mut previous: Option<[f64; 2]> = None;
        let mut maximum = [0_f64; 2];
        for i in 0..=80 {
            let shot = soft.picture([1920, 1080], f64::from(i) / 4.);
            let a = original.scene(&world, &shot).unwrap();
            let mut b = soft.scene(&world, &shot).unwrap();
            assert_eq!(original.instances(), soft.instances());
            assert_eq!(a.flocks, b.flocks);
            assert_eq!(a.cast, b.cast);
            let before = a.common["uOrbit"][3].as_f64().unwrap();
            let after = b.common["uOrbit"][3].as_f64().unwrap();
            let rays =
                |sky: &Value, shadow| sky["uBeam"][2].as_f64().unwrap() / (1. - 0.72 * shadow);
            assert!((rays(&a.common, before) - rays(&b.common, after)).abs() < 1e-12);
            assert!(after >= before && after <= 1.);
            if i == 42 {
                assert_eq!((before, after), (1., 1.));
            }
            let current = [before, after];
            if let Some(last) = previous {
                for (j, old) in last.into_iter().enumerate() {
                    maximum[j] = maximum[j].max((current[j] - old).abs());
                }
            }
            previous = Some(current);
            b.common["uBeam"][2] = a.common["uBeam"][2].clone();
            b.common["uOrbit"][3] = a.common["uOrbit"][3].clone();
            assert_eq!(a.common, b.common);
        }
        assert!(maximum[0] > 0.05 && maximum[1] < 0.21 * maximum[0]);
    }
}

#[test]
fn the_passage_keeps_its_corridor_and_the_moonlit_glints() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for (flags, day) in [
        (&["--cue", "passage", "--moment", "691"][..], true),
        (
            &[
                "--cue", "passage", "--moment", "691", "--locked", "--speed", "50",
            ],
            true,
        ),
        (&["--moment", "165947.379"], false),
        (&["--moment", "165947.379", "--locked"], false),
    ] {
        let [mut original, mut soft] = [false, true].map(|flag| flight(&world, flags, flag));
        let mut lit = 0;
        let mut beam = false;
        let mut previous: Option<[f64; 2]> = None;
        let mut maximum = [0_f64; 2];
        for t in 0..=27 {
            let t = f64::from(t);
            let shot = soft.picture([1920, 1080], t / soft.speed().rate());
            let a = original.scene(&world, &shot).unwrap();
            let mut b = soft.scene(&world, &shot).unwrap();
            assert_eq!(a.air_time, b.air_time);
            assert_eq!(original.instances(), soft.instances());
            assert_eq!(a.flocks, b.flocks);
            let shaft = &a.common["uShaft"];
            let light = shaft[1].as_f64().unwrap();
            beam |= light > 0.;
            if !day {
                assert_eq!(a.common, b.common);
                assert_eq!(a.cast, b.cast);
                continue;
            }
            let shadow = shaft[0].as_f64().unwrap();
            let after = b.common["uShaft"][0].as_f64().unwrap();
            assert!((0. ..=1.).contains(&after));
            let current = [shadow, after];
            if let Some(last) = previous {
                for (j, old) in last.into_iter().enumerate() {
                    maximum[j] = maximum[j].max((current[j] - old).abs());
                }
            }
            previous = Some(current);
            assert_eq!(b.common["uShaft"][1].as_f64().unwrap(), 0.5 * light);
            b.common["uShaft"][0] = shaft[0].clone();
            b.common["uShaft"][1] = shaft[1].clone();
            assert_eq!(a.common, b.common);
            for (normal, changed) in a.cast.iter().zip(&mut b.cast) {
                if normal["uPassing"][2] != changed["uPassing"][2] {
                    assert_eq!(normal["uPassing"][0], 1);
                    let warm = normal["uPassing"][2].as_f64().unwrap();
                    let cool = changed["uPassing"][2].as_f64().unwrap();
                    assert_eq!(cool, warm * (1. - 0.5 * shadow));
                    changed["uPassing"][2] = normal["uPassing"][2].clone();
                    lit += 1;
                }
            }
            assert_eq!(a.cast, b.cast);
        }
        assert!(beam);
        if day {
            assert!(maximum[0] > 0.2 && maximum[1] <= 0.15);
        }
        assert_eq!(lit > 0, day);
    }
}

#[test]
fn twilight_blends_the_daylight_and_moonlit_passages() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let mut flight = flight(&world, &["--cue", "passage"], false);
    let shot = flight.picture([1920, 1080], 9.6);
    for (night, weight) in [(0.32, 1.), (0.4625, 0.896484375), (0.605, 0.5), (0.89, 0.)] {
        let mut scene = flight.scene(&world, &shot).unwrap();
        scene.common["uLight"][1] = night.into();
        for (time, opening) in [(-10., 0.), (-5., 0.75), (0., 1.), (6.05, 0.75), (12.1, 0.)] {
            scene.common["uShaft"] = json!([opening, 1, time, 0.7]);
            super::apply(&mut scene);
            let shaft = &scene.common["uShaft"];
            let expected = if opening == 0.75 {
                0.75 - 0.25 * weight
            } else {
                opening
            };
            assert!((shaft[0].as_f64().unwrap() - expected).abs() < 1e-12);
            assert!((shaft[1].as_f64().unwrap() - (1. - 0.5 * weight)).abs() < 1e-12);
            assert_eq!(shaft[2], time);
            assert_eq!(shaft[3], 0.7);
        }
    }
}

#[test]
fn ordinary_light_and_unrelated_or_excluded_spectacles_pass_through() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    for flags in [
        &["--moment", "3283.755", "--natural"][..],
        &["--moment", "3283.755", "--exclude", "eclipse"],
        &["--moment", "165947.379", "--gentle"],
        &["--moment", "165947.379", "--exclude", "passage"],
        &["--cue", "great"],
        &["--cue", "awakening"],
    ] {
        let [mut original, mut soft] = [false, true].map(|flag| flight(&world, flags, flag));
        let shot = soft.picture([1920, 1080], 9.6);
        let a = original.scene(&world, &shot).unwrap();
        let b = soft.scene(&world, &shot).unwrap();
        assert_eq!(a.common, b.common);
        assert_eq!(a.flocks, b.flocks);
        assert_eq!(a.cast, b.cast);
        assert_eq!(original.instances(), soft.instances());
    }
}

#[test]
fn replay_respects_either_request_for_softer_light() {
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let schedule = world.schedule().unwrap();
    let decode = |v: &Value| Opening::decode(&serde_json::to_vec(v).unwrap(), "pack");
    for saved in [false, true] {
        let mut options = Options::try_parse_from([
            "fjord",
            "scene",
            "--weather",
            "fair",
            "--cue",
            "eclipse",
            "--dim",
            "--season",
            "winter",
            "--highlights",
            "61",
        ])
        .unwrap();
        options.soft_light = saved;
        let value =
            serde_json::to_value(Opening::new(&options, "pack", &schedule).unwrap()).unwrap();
        assert_eq!(value.get("soft_light").is_some(), saved);
        for local in [false, true] {
            let mut replay = Options::try_parse_from(["fjord", "watch"]).unwrap();
            replay.soft_light = local;
            decode(&value).unwrap().restore(&mut replay).unwrap();
            replay.check().unwrap();
            assert_eq!(replay.soft_light, local || saved);
            assert!(replay.dim);
            assert_eq!(replay.highlights, 61.try_into().unwrap());
        }
        for invalid in [json!(!saved), json!(null), json!(1), json!("yes")] {
            let mut bad = value.clone();
            bad["soft_light"] = invalid;
            assert!(decode(&bad).is_err());
        }
    }
}

#[test]
fn only_standalone_flights_accept_the_light_choice() {
    let accepts = |args: &[&str]| {
        Options::try_parse_from(
            ["fjord", "--soft-light"]
                .into_iter()
                .chain(args.iter().copied()),
        )
        .is_ok_and(|opts| opts.check().is_ok())
    };
    for task in ["watch", "record", "still", "bench", "track"] {
        assert!(accepts(&[task]));
    }
    assert!(accepts(&["scene", "--weather", "fair", "--cue", "passage"]));
    assert!(!accepts(&["inspect"]));
    assert!(!accepts(&["watch", "--bookmarks", "study"]));
    assert!(
        Options::cli()
            .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--soft-light"])
            .is_err()
    );
}
