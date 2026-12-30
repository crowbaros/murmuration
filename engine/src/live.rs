//! One fixed-step bank for the whole panorama. Each view and the trajectory
//! survey read the same interpolated school vertex stream.
use anyhow::{Result, ensure};
use fjord::{
    flock::{BANK_ORIGIN, Bird, Flock, HZ, MAX_STEPS, Wind},
    frame::STEERING_KIND,
    mesh::SCHOOL_STRIDE,
    weather::WeatherSample,
    world::{BankCue, Scene, World},
};
use serde_json::json;
use std::f32::consts::TAU;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Roll {
    previous: f32,
    current: f32,
}

impl Roll {
    fn step(&mut self, a: &Bird, b: &Bird) {
        let [x, y, z] = a.velocity;
        let [u, v, w] = b.velocity;
        let hz = HZ as f32;
        let lateral = ((u - x) * y - (v - y) * x) * hz / (x * x + y * y).sqrt();
        let vertical = (9.81 + (w - z) * hz).max(5.);
        let target = lateral.atan2(vertical).clamp(-0.97, 0.97);
        // Lean into a sustained turn over about a quarter of a second.
        // A single avoidance impulse cannot flip the wings to the other side.
        let change = (target - self.current) / (1. + 0.22 * hz);
        self.previous = self.current;
        self.current += change.clamp(-3. / hz, 3. / hz);
    }
}

pub struct Bank {
    flock: Flock,
    rolls: Vec<Roll>,
    order: Vec<f32>,
    seed: u32,
    origin: Option<f64>,
    fraction: f64,
    watch: bool,
    report_lead: bool,
    pub instances: Vec<u8>,
}

impl Bank {
    pub fn new(count: u32, seed: u32, watch: bool) -> Result<Option<Self>> {
        if count == 0 {
            return Ok(None);
        }
        let flock = Flock::rising(count as usize, seed.into())?;
        Ok(Some(Self {
            order: launch_order(flock.birds()),
            flock,
            rolls: vec![Roll::default(); count as usize],
            seed,
            origin: None,
            fraction: 0.,
            watch,
            report_lead: false,
            instances: vec![0; count as usize * SCHOOL_STRIDE],
        }))
    }

    pub fn start_at(&mut self, air_time: f64, report_lead: bool) {
        debug_assert!(!self.watch && self.flock.tick() == 0);
        self.origin = Some(air_time);
        self.report_lead = report_lead;
    }

    /// A seek moves the inlet clock. Leave the birds on their present course.
    pub fn reanchor(&mut self) {
        self.origin = None;
    }

    fn advance(&mut self, time: f64, mut wind: impl FnMut(f64) -> Result<Wind>) -> Result<()> {
        ensure!(time.is_finite(), "non-finite steering time");
        let hz = f64::from(HZ);
        let elapsed = self.tick() as f64 + self.fraction;
        let origin = self.origin.get_or_insert(time - elapsed / hz);
        // Count complete ticks from a common origin rather than rounding each
        // frame independently. Snap only the error around an exact boundary.
        let mut ticks = (time - *origin) * hz;
        ensure!(
            ticks.is_finite() && ticks < u64::MAX as f64,
            "steering time is out of range"
        );
        // At the inlet clock limit a single floating-point step can be
        // several microseconds. Repeated frames must keep the exact pose.
        let tolerance = (time.abs().max(origin.abs()) * f64::EPSILON * hz * 4.).max(1e-5);
        if self.flock.tick() != 0 && (ticks - elapsed).abs() <= tolerance {
            return Ok(());
        }
        if (ticks - ticks.round()).abs() <= tolerance {
            ticks = ticks.round();
        }
        if ticks < elapsed - tolerance {
            *origin = time - elapsed / hz;
            return Ok(());
        }
        ticks = ticks.max(elapsed);
        self.fraction = ticks.fract();
        // Keep the next sample ready for interpolation. A suspended client
        // drops the backlog. Offline captures can run as slowly as one fps.
        let needed = (ticks as u64)
            .saturating_add(1)
            .saturating_sub(self.flock.tick());
        let steps = if self.watch {
            needed.min(MAX_STEPS.into())
        } else {
            needed
        };
        *origin += (needed - steps) as f64 / hz;
        let report = std::mem::take(&mut self.report_lead);
        for step in 0..steps {
            if report && step % 30 == 0 {
                eprintln!("lead={step} total={steps}");
            }
            let sample = *origin + self.flock.tick() as f64 / hz;
            self.flock.step(wind(sample)?);
            for (id, roll) in self.rolls.iter_mut().enumerate() {
                roll.step(&self.flock.previous()[id], &self.flock.birds()[id]);
            }
        }
        if report && steps > 0 {
            eprintln!("lead={steps} total={steps}");
        }
        Ok(())
    }

    pub fn tick(&self) -> u64 {
        self.flock.tick().saturating_sub(1)
    }

    pub fn append(
        &mut self,
        scene: &mut Scene,
        world: &World,
        weather: Option<WeatherSample>,
    ) -> Result<()> {
        self.advance(scene.air_time, |t| world.inlet_wind(t, weather))?;
        // Keep steering through a formation or The Last Bird, omitting
        // uploads, draw calls and survey records together while hidden.
        if scene.bank.fade >= 1. || scene.common["uSilence"] == 1 {
            self.instances.clear();
            return Ok(());
        }
        let count = self.flock.birds().len();
        self.instances.resize(count * SCHOOL_STRIDE, 0);
        let mut sum = [0_f64; 3];
        for (id, ((a, b), dst)) in self
            .flock
            .previous()
            .iter()
            .zip(self.flock.birds())
            .zip(self.instances.as_chunks_mut::<SCHOOL_STRIDE>().0)
            .enumerate()
        {
            let position = instance(
                dst,
                self.seed ^ id as u32,
                a,
                b,
                self.rolls[id],
                (scene.bank, self.order[id]),
                self.fraction as f32,
            );
            for i in 0..3 {
                sum[i] += f64::from(position[i]);
            }
        }
        // A common bearing for the approaching Great Crow. Including
        // fading birds keeps it steady as the last few leave the sky.
        let [x, y, z] = sum.map(|s| s / count as f64);
        scene.common["uGather"] = json!([x, y, z, count]);
        let age = (self.tick() as f64 + self.fraction) / f64::from(HZ);
        scene.flocks.push(json!({
            "number":count,
            "uWind":[0,STEERING_KIND,0,1], "uFlow":[0,0,0,0], "uShape":[0,0,0,0],
            "uBand":[age,0,0,0], "uSeed":[self.seed,0,0,1]
        }));
        Ok(())
    }
}

// Keep a travelling edge along the original ribbon, even when it doubles
// back. Depth, height and a little individual variation soften that edge.
// Rank once at launch so the same cue works after a seek and across panels.
fn launch_order(birds: &[Bird]) -> Vec<f32> {
    let mut lanes = birds
        .iter()
        .enumerate()
        .map(|(id, bird)| {
            let [x, y, z] = bird.position;
            let along = x * bird.velocity[0].signum() + 0.4 * y - 1.4 * z + 2. * bird.wing_phase;
            (id, along)
        })
        .collect::<Vec<_>>();
    lanes.sort_unstable_by(|a, b| b.1.total_cmp(&a.1));
    let mut order = vec![0.; birds.len()];
    for (rank, (id, _)) in lanes.into_iter().enumerate() {
        // Leave a few early and late birds on either side of the main flight.
        let lane = (2. * rank as f32 + 1.) / birds.len() as f32 - 1.;
        order[id] = 0.5 + lane * (0.29 + 0.21 * lane * lane);
    }
    order
}

fn visibility(cue: BankCue, order: f32, [x, _, z]: [f32; 3]) -> f32 {
    if cue.fade == 0. {
        return 1.;
    }
    let (rank, width) = if cue.approach != 0. {
        // Clear the lower edge and the side nearest the incoming wing
        // first. At 20 m/s even a bird flying up the diagonal cannot
        // overtake this sweep and reappear during the six-second approach.
        let across = (0.5 + (cue.approach * x + z - 70.) / 96.).clamp(0., 1.);
        (0.65 * order + 0.35 * across, 0.125)
    } else {
        // Each bird takes 1.12 seconds of the fourteen-second cue.
        (if cue.returning { 1. - order } else { order }, 0.08)
    };
    let t = ((cue.fade - rank * (1. - width)) / width).clamp(0., 1.);
    1. - t * t * (3. - 2. * t)
}

// Reuse the native school's five short vectors and one full-precision key.
// Variation, velocity, phase, roll and visibility fit the short attributes. Keep
// metres in the key so the two halves of a panorama agree at subpixel scale.
fn instance(
    dst: &mut [u8],
    mut key: u32,
    a: &Bird,
    b: &Bird,
    roll: Roll,
    (cue, order): (BankCue, f32),
    f: f32,
) -> [f32; 3] {
    let lerp = |a: f32, b: f32| a + (b - a) * f;
    let mut attributes = [0i16; 20];
    let mut metres = BANK_ORIGIN;
    for i in 0..3 {
        key = key.wrapping_mul(747_796_405).wrapping_add(2_891_336_453);
        attributes[i] = (key >> 17) as i16;
        attributes[4 + i] = (1024. * lerp(a.velocity[i], b.velocity[i])).round() as i16;
        metres[i] += lerp(a.position[i], b.position[i]);
    }
    let beat = a.wing_phase + (b.wing_phase - a.wing_phase).rem_euclid(TAU) * f;
    attributes[7] = (beat.rem_euclid(TAU) * 4096.).round() as i16;
    attributes[8] = (lerp(roll.previous, roll.current) * 32767.).round() as i16;
    attributes[9] = (visibility(cue, order, metres) * 32767.).round() as i16;
    dst[..40].copy_from_slice(bytemuck::cast_slice(&attributes));
    dst[40..].copy_from_slice(bytemuck::cast_slice(&metres));
    metres
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bank(watch: bool) -> Bank {
        Bank::new(64, 9801, watch).unwrap().unwrap()
    }

    #[test]
    fn the_approaching_wing_follows_all_interpolated_birds_even_as_they_fade() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut bank = bank(false);
        bank.advance(0., |_| Ok(Wind::default())).unwrap();
        let mut scene: Scene = serde_json::from_value(json!({
            "common": {"uSilence": 0}, "cast": [], "flocks": [], "framed": false,
            "air_time": 0.5 / f64::from(HZ),
            "bank": {"fade": 0.5, "returning": false, "approach": 1}
        }))
        .unwrap();
        bank.append(&mut scene, &world, None).unwrap();
        assert_eq!(bank.fraction, 0.5);
        let gather = &scene.common["uGather"];
        assert_eq!(gather[3], 64);
        for i in 0..3 {
            let mean = bank
                .instances
                .as_chunks::<SCHOOL_STRIDE>()
                .0
                .iter()
                .map(|dst| f64::from(bytemuck::pod_read_unaligned::<[f32; 3]>(&dst[40..])[i]))
                .sum::<f64>()
                / 64.;
            assert!((gather[i].as_f64().unwrap() - mean).abs() < 1e-4);
        }
    }

    #[test]
    fn a_weather_preset_follows_the_inlet_gust_at_each_tick() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let fly = |start: f64, fps: u32| {
            let mut bank = bank(false);
            for frame in 0..=fps {
                let mut scene: Scene = serde_json::from_value(json!({
                    "common": {"uSilence": 0}, "cast": [], "flocks": [], "framed": false,
                    "air_time": start + f64::from(frame) / f64::from(fps)
                }))
                .unwrap();
                bank.append(
                    &mut scene,
                    &world,
                    Some(crate::season::Front::Rain.sample()),
                )
                .unwrap();
            }
            bank.flock.previous()[0]
        };
        assert_ne!(fly(0., 30), fly(137.3, 30));
        assert_eq!(fly(70., 1), fly(70., 144));
    }

    #[test]
    fn a_formation_passes_through_the_flock_in_groups() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut bank = bank(false);
        let mut visibility = |fade: f32, returning: bool| {
            // Hold the clock so only the formation cue can change the instance.
            let mut scene: Scene = serde_json::from_value(json!({
                "common": {"uSilence": 0}, "cast": [], "flocks": [], "framed": false,
                "bank": {"fade": fade, "returning": returning, "approach": 0}
            }))
            .unwrap();
            bank.append(&mut scene, &world, None).unwrap();
            bank.instances
                .as_chunks::<SCHOOL_STRIDE>()
                .0
                .iter()
                .map(|bytes| bytemuck::pod_read_unaligned::<[i16; 20]>(&bytes[..40])[9])
                .collect::<Vec<_>>()
        };
        let full = visibility(0., false);
        let leaving = visibility(0.5, false);
        assert!(leaving.iter().filter(|&&v| v == i16::MAX).count() >= 24);
        assert!(leaving.iter().filter(|&&v| v == 0).count() >= 24);
        assert!(leaving.iter().any(|&v| (1..i16::MAX).contains(&v)));
        assert_eq!(full, vec![i16::MAX; 64]);
        assert!(visibility(1., false).is_empty());
        let returning = visibility(0.5, true);
        assert_eq!(returning.len(), leaving.len());
        for (&a, b) in leaving.iter().zip(returning) {
            assert!((i32::from(a) + i32::from(b) - 32767).abs() <= 1);
        }
        assert_eq!(visibility(0., true), full);
        assert_eq!(visibility(0.5, false), leaving);
    }

    #[test]
    fn leaders_leave_and_return_first_without_a_jump() {
        for sign in [1., -1.] {
            let row = [20., 0., -20.].map(|x| Bird {
                position: [x * sign, 0., 70.],
                velocity: [12. * sign, 0., 0.],
                wing_phase: 1.,
            });
            let order = launch_order(&row);
            assert!(order[0] < order[1] && order[1] < order[2]);
            for rank in order {
                let mut previous = 1.;
                for tick in 0..=14 * HZ {
                    let progress = tick as f32 / (14 * HZ) as f32;
                    let cue = BankCue {
                        fade: progress,
                        ..Default::default()
                    };
                    let back_cue = BankCue {
                        fade: 1. - progress,
                        returning: true,
                        ..cue
                    };
                    let left = visibility(cue, rank, [0.; 3]);
                    let back = visibility(back_cue, rank, [0.; 3]);
                    assert!((0.0..0.023).contains(&(previous - left)));
                    assert!((left + back - 1.).abs() < 0.00001);
                    previous = left;
                }
                assert_eq!(previous, 0.);
            }
        }
    }

    #[test]
    fn birds_cannot_outfly_the_approaching_wing() {
        for approach in [-1., 1.] {
            let mut cue = BankCue {
                fade: 0.5,
                approach,
                ..BankCue::default()
            };
            assert_eq!(visibility(cue, 0.5, [-32. * approach, 545., 70.]), 0.);
            assert_eq!(visibility(cue, 0.5, [32. * approach, 545., 70.]), 1.);
            assert_eq!(visibility(cue, 0.5, [0., 545., 42.]), 0.);
            assert_eq!(visibility(cue, 0.5, [0., 545., 98.]), 1.);
            for rank in [0., 0.25, 0.5, 0.75, 1.] {
                let mut last = 1.;
                for tick in 0..=6 * HZ {
                    cue.fade = tick as f32 / (6 * HZ) as f32;
                    let travel = (cue.fade - 0.5)
                        * 6.
                        * fjord::flock::MAX_SPEED
                        * std::f32::consts::FRAC_1_SQRT_2;
                    let visible = visibility(cue, rank, [approach * travel, 545., 70. + travel]);
                    assert!((0.0..0.06).contains(&(last - visible)));
                    last = visible;
                }
                assert_eq!(last, 0.);
            }
        }
    }

    #[test]
    fn a_bird_rolls_into_a_turn_and_recovers_without_snapping() {
        let straight = Bird {
            position: [0., 0., 70.],
            velocity: [12., 0., 0.],
            wing_phase: 0.,
        };
        let sideways = Bird {
            velocity: [12., 0.25, 0.],
            ..straight
        };
        let mut roll = Roll::default();
        // A sustained turn, one avoidance impulse to the other side,
        // then level flight. Even a full correction takes several ticks.
        for tick in 0..120 {
            let before = roll.current;
            match tick {
                0..60 => roll.step(&straight, &sideways),
                60 => roll.step(&sideways, &straight),
                _ => roll.step(&straight, &straight),
            }
            assert_eq!(roll.previous, before);
            assert!((roll.current - before).abs().to_degrees() <= 3.);
            if tick == 60 {
                assert!(roll.current < -0.8);
            }
        }
        assert!(roll.current.abs() < 0.02);
    }

    #[test]
    fn identical_tick_wind_and_poses_across_capture_rates() {
        let replay = |fps: u32| {
            let mut bank = bank(false);
            let mut times = vec![];
            for frame in 0..=fps {
                bank.advance(31_232_400.25 + f64::from(frame) / f64::from(fps), |t| {
                    times.push(t);
                    Ok([t.sin() as f32, 0., 0.].into())
                })
                .unwrap();
            }
            assert_eq!(bank.flock.tick(), 61);
            assert_eq!(bank.fraction, 0.);
            (
                times,
                bank.flock.previous().to_vec(),
                bank.flock.birds().to_vec(),
                bank.rolls,
            )
        };
        let reference = replay(60);
        for rate in [1, 24, 30, 120, 144, 360] {
            assert_eq!(replay(rate), reference);
        }
    }

    #[test]
    fn extreme_inlet_times_preserve_boundaries_and_paused_subframes() {
        for start in [9_999_999_999., 19_999_999_998., -19_999_999_998.] {
            let mut bank = bank(false);
            let still = |_| Ok(Wind::default());
            bank.advance(start, still).unwrap();
            for n in 1..=60 {
                bank.advance(start + n as f64 / 60., still).unwrap();
                assert_eq!(bank.tick(), n, "at {start}");
                assert_eq!(bank.fraction, 0.);
            }
            bank.reanchor();
            bank.advance(0., still).unwrap();
            bank.advance(0.025, still).unwrap();
            let paused = (bank.tick(), bank.fraction);
            assert_eq!(paused.0, 61);
            assert!((paused.1 - 0.5).abs() < 1e-12);
            bank.reanchor();
            for _ in 0..3 {
                bank.advance(start, |_| unreachable!()).unwrap();
                assert_eq!((bank.tick(), bank.fraction), paused);
            }
            bank.advance(start + 1. / 120., still).unwrap();
            assert_eq!((bank.tick(), bank.fraction), (62, 0.));
        }
    }

    #[test]
    fn impossible_steering_times_do_not_reach_the_wind_sampler() {
        let mut bank = bank(true);
        bank.advance(0., |_| Ok(Wind::default())).unwrap();
        for t in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, f64::MAX] {
            assert!(bank.advance(t, |_| unreachable!()).is_err());
        }
    }

    #[test]
    fn pause_seek_and_stall_never_replay_a_backlog() {
        let mut bank = bank(true);
        let still = |_| Ok(Wind::default());
        bank.advance(0., still).unwrap();
        bank.advance(0.025, still).unwrap();
        let before = bank.flock.birds().to_vec();
        assert_eq!(bank.fraction, 0.5);
        bank.advance(0.025, |_| unreachable!()).unwrap();
        bank.reanchor();
        bank.advance(1200., |_| unreachable!()).unwrap();
        assert_eq!(bank.flock.birds(), before);
        assert!((bank.fraction - 0.5).abs() < 1e-6);
        let mut samples = vec![];
        bank.advance(1800., |t| {
            samples.push(t);
            still(t)
        })
        .unwrap();
        assert_eq!(samples.len(), 8);
        assert!(samples[0] > 1799.8);
        bank.advance(1800., |_| unreachable!()).unwrap();
        bank.advance(1800. + 1. / 60., still).unwrap();
        assert_eq!(bank.flock.tick(), 11);
    }

    #[test]
    fn the_instance_keeps_position_velocity_bank_and_a_forward_beat() {
        let a = Bird {
            position: [0., 1., 2.],
            velocity: [10., 0., 1.],
            wing_phase: TAU - 0.1,
        };
        let b = Bird {
            position: [1., 3., 2.],
            velocity: [10., 0.25, 1.],
            wing_phase: 0.3,
        };
        let mut bytes = [0; SCHOOL_STRIDE];
        let roll = Roll {
            previous: -0.3,
            current: -0.34,
        };
        instance(&mut bytes, 123, &a, &b, roll, (BankCue::default(), 0.), 0.5);
        let shorts = bytemuck::pod_read_unaligned::<[i16; 20]>(&bytes[..40]);
        let position = bytemuck::pod_read_unaligned::<[f32; 3]>(&bytes[40..]);
        assert_eq!(position, [-63.5, 547., 2.]);
        assert_eq!(&shorts[4..7], &[10240, 128, 1024]);
        assert!((f32::from(shorts[8]) / 32767. + 0.32).abs() < 0.00002);
        assert!((f32::from(shorts[7]) / 4096. - 0.1).abs() < 0.001);
    }

    #[test]
    fn the_launch_stays_bounded_for_every_supported_density() {
        assert!(Bank::new(0, 0, false).unwrap().is_none());
        assert!(Bank::new(8193, 0, true).is_err());
        for count in [1, 30, 1024, 2048, 4096, 8192] {
            for seed in [9801, u32::MAX, 0] {
                let bank = Bank::new(count, seed, false).unwrap().unwrap();
                assert_eq!(bank.instances.len(), SCHOOL_STRIDE * count as usize);
                for b in bank.flock.birds() {
                    assert!(b.position[2] > 0.);
                    assert!(b.position[0].hypot(b.position[1]) < 208.);
                }
            }
        }
    }
}

pub mod pause;
