use super::*;
use crate::{flight::Flight, options::Options, world::World};
use clap::Parser;

#[test]
fn seasons_blend_across_new_year_and_reverse_only_for_a_southern_date() {
    let year = 365.2425 * 86400.;
    let february = 31. * 86400.;
    for (i, held) in [
        Season::Winter,
        Season::Spring,
        Season::Summer,
        Season::Autumn,
    ]
    .iter()
    .enumerate()
    {
        let date = february + i as f64 * year * 0.25;
        let mut expected = [0.; 4];
        expected[i] = 1.;
        assert_eq!(held.weights(0., true), expected);
        assert_eq!(held.weights(year, false), expected);
        assert_eq!(Season::Calendar.weights(date, false), expected);
        assert_eq!(Season::Calendar.weights(date - year, false), expected);
        assert_eq!(Season::Calendar.weights(date - year * 0.5, true), expected);
    }
    for day in -732..732 {
        let t = day as f64 * 86400.;
        let a = Season::Calendar.weights(t - 1., false);
        let b = Season::Calendar.weights(t + 1., false);
        let c = Season::Calendar.weights(t, true);
        assert_eq!(a.iter().sum::<f32>(), 1.);
        for i in 0..4 {
            assert!((a[i] - b[i]).abs() < 1e-6);
            assert!((a[i] - c[(i + 2) % 4]).abs() < 1e-6);
        }
    }
}

#[test]
fn the_date_moves_with_the_sky_and_holds_during_a_directed_cue() {
    let options = Options::try_parse_from([
        "fjord", "--sky", "local", "--season", "calendar", "--moment", "2678400",
    ])
    .unwrap();
    let world = World::from_tracks(&vec![0; 246348])
        .unwrap()
        .with_observer([-62., -6.]);
    let mut visit = Flight::new(&options, &world, 8192).unwrap();
    let sample = |visit: &mut Flight, elapsed| {
        let shot = visit.picture([1280, 720], elapsed);
        visit.scene(&world, &shot).unwrap().common["uSeason"].clone()
    };
    assert_eq!(sample(&mut visit, 0.), serde_json::json!([0., 0., 1., 0.]));
    let april = sample(&mut visit, 77. * 86400.);
    assert!(april[3].as_f64().unwrap() > 0.9);
    assert!(visit.handle('e'));
    assert_eq!(sample(&mut visit, 8.), april);
    assert!(visit.handle('0'));
    visit.shot.time = 2678400.;
    assert_eq!(sample(&mut visit, 0.), serde_json::json!([0., 0., 1., 0.]));
}

#[test]
fn storage_and_melt_change_the_river_without_rewriting_the_wind_or_weather() {
    use crate::season::Front;
    let world = World::from_tracks(&vec![0; 246348]).unwrap();
    let opts = Options::try_parse_from([
        "fjord", "watch", "--state", "weather", "--flock", "32", "--moment", "691", "--season",
        "spring",
    ])
    .unwrap();
    opts.check().unwrap();
    let mut spring = Flight::new(&opts, &world, 8192).unwrap();
    let mut plain = Flight::new(
        &Options {
            season: None,
            ..opts
        },
        &world,
        8192,
    )
    .unwrap();
    for (n, front) in [Front::Fair, Front::Mist, Front::Rain, Front::Clearing]
        .into_iter()
        .enumerate()
    {
        let weather = front.sample();
        for flight in [&mut plain, &mut spring] {
            flight.weather = Some(weather);
        }
        let picture = plain.picture([1280, 720], n as f64 * 0.1);
        let original = plain.scene(&world, &picture).unwrap();
        let mut wet = spring.scene(&world, &picture).unwrap();
        assert_eq!(weather.wetness, spring.weather.unwrap().wetness);
        assert_eq!(wet.air_time, original.air_time);
        assert_eq!(wet.flocks, original.flocks);
        assert_eq!(spring.instances(), plain.instances());
        assert!(wet.common["uCoast"][0].as_f64().unwrap() > weather.wetness.into());
        wet.common["uCoast"][0] = original.common["uCoast"][0].clone();
        wet.common.as_object_mut().unwrap().remove("uSeason");
        assert_eq!(wet.common, original.common);
    }
    let picture = plain.picture([1280, 720], 0.5);
    let mut scene = plain.scene(&world, &picture).unwrap();
    for season in [
        Season::Winter,
        Season::Spring,
        Season::Summer,
        Season::Autumn,
        Season::Calendar,
    ] {
        let mut land = Landscape::new(season, false, picture.time);
        let mut previous = -1.;
        for step in 0..=100 {
            let wet = step as f64 / 100.;
            scene.common["uCoast"][0] = wet.into();
            land.apply(&picture, &mut scene);
            let adjusted = scene.common["uCoast"][0].as_f64().unwrap();
            assert!((0.0..=1.0).contains(&adjusted));
            assert!(adjusted > previous);
            match season {
                Season::Winter => assert!(adjusted <= wet),
                Season::Spring => assert!(adjusted >= wet),
                Season::Summer | Season::Autumn => assert_eq!(adjusted, wet),
                Season::Calendar => (),
            }
            previous = adjusted;
        }
    }
}

#[test]
fn seeking_with_a_slow_shutter_recovers_the_same_season_sky_and_flock() {
    let world = World::from_tracks(&vec![0; 246348])
        .unwrap()
        .with_observer(crate::sky::FJORD);
    let options = Options::try_parse_from([
        "fjord",
        "record",
        "--moment",
        "6325167",
        "--sky",
        "fjord",
        "--season",
        "calendar",
        "--weather",
        "changing",
        "--fps",
        "30",
        "--speed",
        "50",
        "--exposures",
        "3",
        "--flock",
        "32",
    ])
    .unwrap();
    options.check().unwrap();
    let mut live = Flight::new(&options, &world, 8192).unwrap();
    for frame in 0..30 {
        let shot = live.capture(&options, frame, 0);
        live.scene(&world, &shot).unwrap();
    }
    let originals: Vec<_> = (0..3)
        .map(|tap| {
            let shot = live.capture(&options, 30, tap);
            let scene = live.scene(&world, &shot).unwrap();
            assert_eq!(
                scene.common["uSeason"],
                serde_json::json!(Season::Calendar.weights(shot.time, false))
            );
            (scene.common, live.instances().to_vec())
        })
        .collect();
    let seek = Options {
        at: 0.5,
        from_launch: true,
        ..options
    };
    seek.check().unwrap();
    let mut jumped = Flight::new(&seek, &world, 8192).unwrap();
    for (tap, (common, flock)) in originals.into_iter().enumerate() {
        let shot = jumped.capture(&seek, 0, tap as u32);
        assert_eq!(jumped.scene(&world, &shot).unwrap().common, common);
        assert_eq!(jumped.instances(), flock);
    }
}
