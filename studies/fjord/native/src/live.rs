//! One fixed-step bank for the whole panorama. Each view and the trajectory
//! survey read the same interpolated school vertex stream.
use anyhow::{Result, ensure};
use fjord::{
    flock::{Bird, Flock, HZ, MAX_STEPS},
    frame::STEERING_KIND,
    mesh::SCHOOL_STRIDE,
    weather::WeatherSample,
    world::{Scene, World},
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
    seed: u32,
    origin: Option<f64>,
    fraction: f64,
    watch: bool,
    pub instances: Vec<u8>,
}

impl Bank {
    pub fn new(count: u32, seed: u32, watch: bool) -> Result<Option<Self>> {
        if count == 0 {
            return Ok(None);
        }
        let flock = Flock::rising(count as usize, seed.into())?;
        Ok(Some(Self {
            flock,
            rolls: vec![Roll::default(); count as usize],
            seed,
            origin: None,
            fraction: 0.,
            watch,
            instances: vec![0; count as usize * SCHOOL_STRIDE],
        }))
    }

    /// A seek moves the inlet clock. Leave the birds on their present course.
    pub fn reanchor(&mut self) {
        self.origin = None;
    }

    fn advance(&mut self, time: f64, mut wind: impl FnMut(f64) -> Result<[f32; 3]>) -> Result<()> {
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
        for _ in 0..steps {
            let sample = *origin + self.flock.tick() as f64 / hz;
            self.flock.step(wind(sample)?);
            for (id, roll) in self.rolls.iter_mut().enumerate() {
                roll.step(&self.flock.previous()[id], &self.flock.birds()[id]);
            }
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
        // Fronts supply a wind heading. The original inlet instead uses its
        // gust curve for the crosswind at each simulation tick.
        self.advance(scene.air_time, |t| match weather {
            Some(air) => {
                let (y, x) = air.heading.sin_cos();
                Ok([2. * air.wind * x, 2. * air.wind * y, 0.])
            }
            None => world.wind(t),
        })?;
        // Keep steering through a formation or The Last Bird, omitting
        // uploads, draw calls and survey records together while hidden.
        if scene.bank_fade >= 1. {
            self.instances.clear();
            return Ok(());
        }
        self.instances
            .resize(self.flock.birds().len() * SCHOOL_STRIDE, 0);
        for (id, ((a, b), dst)) in self
            .flock
            .previous()
            .iter()
            .zip(self.flock.birds())
            .zip(self.instances.as_chunks_mut::<SCHOOL_STRIDE>().0)
            .enumerate()
        {
            instance(
                dst,
                self.seed ^ id as u32,
                a,
                b,
                self.rolls[id],
                self.fraction as f32,
            );
        }
        let age = (self.tick() as f64 + self.fraction) / f64::from(HZ);
        scene.flocks.push(json!({
            "number":self.flock.birds().len(),
            "uSilence":scene.bank_fade,
            "uWind":[0,STEERING_KIND,0,1], "uFlow":[0,0,0,0], "uShape":[0,0,0,0],
            "uBand":[age,0,0,0], "uSeed":[self.seed,0,0,1]
        }));
        Ok(())
    }
}

// Reuse the native school's five short vectors and one full-precision key.
// Variation, velocity, phase and roll fit the short attributes. Keep
// metres in the key so the two halves of a panorama agree at subpixel scale.
fn instance(dst: &mut [u8], mut key: u32, a: &Bird, b: &Bird, roll: Roll, f: f32) {
    let lerp = |a: f32, b: f32| a + (b - a) * f;
    let mut attributes = [0i16; 20];
    let mut metres = [-64f32, 545., 0.];
    for i in 0..3 {
        key = key.wrapping_mul(747_796_405).wrapping_add(2_891_336_453);
        attributes[i] = (key >> 17) as i16;
        attributes[4 + i] = (1024. * lerp(a.velocity[i], b.velocity[i])).round() as i16;
        metres[i] += lerp(a.position[i], b.position[i]);
    }
    let beat = a.wing_phase + (b.wing_phase - a.wing_phase).rem_euclid(TAU) * f;
    attributes[7] = (beat.rem_euclid(TAU) * 4096.).round() as i16;
    attributes[8] = (lerp(roll.previous, roll.current) * 32767.).round() as i16;
    dst[..40].copy_from_slice(bytemuck::cast_slice(&attributes));
    dst[40..].copy_from_slice(bytemuck::cast_slice(&metres));
}

#[cfg(test)]
mod tests {
    use super::*;

    fn bank(watch: bool) -> Bank {
        Bank::new(64, 9801, watch).unwrap().unwrap()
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
                    Ok([t.sin() as f32, 0., 0.])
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
            let still = |_| Ok([0.; 3]);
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
        bank.advance(0., |_| Ok([0.; 3])).unwrap();
        for t in [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, f64::MAX] {
            assert!(bank.advance(t, |_| unreachable!()).is_err());
        }
    }

    #[test]
    fn pause_seek_and_stall_never_replay_a_backlog() {
        let mut bank = bank(true);
        let still = |_| Ok([0.; 3]);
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
        instance(&mut bytes, 123, &a, &b, roll, 0.5);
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
