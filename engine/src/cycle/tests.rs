use super::*;
use crate::weather::WorldState;

#[test]
fn every_minute_matches_a_real_return_from_the_same_absence() {
    const START: i64 = 1_789_120_500_000;
    for seed in [0, 9801, u32::MAX] {
        let first = WorldState::new("fjord", "pack", seed, START)
            .unwrap()
            .checkpoint();
        let cycle = Cycle::new(seed, 0, 691.);
        let guide = forecast(seed);
        assert_eq!(guide.len(), 721);
        for minute in 0..=720 {
            let now = START + 60_000 * i64::from(minute);
            let (state, work) = WorldState::resume(&first, "fjord", "pack", now).unwrap();
            assert!(!work.rebased);
            assert_eq!(state.weather().current(), guide[minute as usize]);
            let return_at = Cycle::new(seed, minute, 691.);
            for dt in [0, 1, 30 * STEP_HZ, 60 * STEP_HZ - 1] {
                let time = 691. + dt as f64 / STEP_HZ as f64;
                let mut reference = state.weather().clone();
                reference.advance_steps(dt);
                assert_eq!(cycle.at(time + f64::from(minute) * 60.), reference.sample());
                assert_eq!(return_at.at(time), reference.sample());
            }
        }
    }
}

#[test]
fn wind_samples_and_clock_changes_do_not_introduce_time_drift() {
    for moment in [-9.99e9, -60., 0., 380_600.25, 9.99e9] {
        let mut cycle = Cycle::new(9801, 150, moment);
        for offset in [1199.9, 240., 5., 0., 5., 240., -60., -9001., 0.] {
            let mut reference = WeatherState::climate(9801, 0);
            reference.catch_up_ms(((9000. + offset) * 1000.) as i64);
            assert_eq!(cycle.at(moment + offset), reference.sample());
        }
        let weather = cycle.at(moment + 413.);
        cycle.shift(691. - (moment + 413.));
        assert_eq!(cycle.at(691.), weather);
    }
}

#[test]
fn a_storm_can_pass_during_an_absence_and_change_the_first_crossing() {
    let cycle = Cycle::new(9801, 0, 0.);
    let dry = cycle.at(0.);
    let storm = cycle.at(150. * 60.);
    let after = cycle.at(240. * 60.);
    assert!(dry.rain == 0. && dry.wetness == 0.);
    assert!(storm.rain > 0.9 && storm.cover > 0.75);
    assert!(after.rain < 0.01 && after.wetness > 0.4 && after.cover < 0.4);
    // The two six-digit seeds each open seventeen consecutive routes on one shore.
    for seed in [0, 2, 9801, 1251, 222_330, 360_919, u32::MAX - 1, u32::MAX] {
        assert_eq!(departure(seed, dry).unwrap(), seed);
        assert_eq!(departure(seed, storm).unwrap(), seed);
        let next = departure(seed, after).unwrap();
        let heads_west = |seed: u32| {
            Flock::rising(96, seed.into())
                .unwrap()
                .birds()
                .iter()
                .all(|bird| bird.velocity[0] < 0.)
        };
        assert_ne!(heads_west(seed), heads_west(next));
    }
}

#[test]
fn a_late_frame_never_treats_the_flight_as_part_of_a_long_absence() {
    for seed in [307, 9801, u32::MAX] {
        let cycle = Cycle::new(seed, 720, 0.);
        let mut resumed = WeatherState::climate(seed, 0);
        resumed.catch_up_ms(720 * 60_000);
        for seconds in [5400, 1200, 61, 0, -60, 1200, 5400] {
            let mut watch = resumed.clone();
            if seconds < 0 {
                watch = WeatherState::climate(seed, 0);
                watch.catch_up_ms(719 * 60_000);
            } else {
                watch.advance_steps(seconds as u64 * STEP_HZ);
            }
            assert_eq!(
                cycle.at(f64::from(seconds)),
                watch.sample(),
                "seed={seed}, time={seconds}"
            );
        }
    }
}
