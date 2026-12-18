//! Fixed-step flight in local, Z-up metres. One flock serves all views.
//!
//! Drive [`Flock::advance`] from the world's monotonic clock, or call
//! [`Flock::step`] once per tick for offline replay. A bird's slice index is
//! its persistent identity in both samples. The grid never reorders birds.
//! Replays on the same build require the same seed, count and per-tick wind.
//!
//! ```
//! use fjord::flock::Flock;
//! use std::time::Duration;
//!
//! let mut flock = Flock::new(256, 9801)?;
//! flock.advance(Duration::from_millis(50), |_| [2., -1., 0.]);
//! assert_eq!(flock.tick(), 3);
//! # Ok::<(), anyhow::Error>(())
//! ```

use anyhow::{Result, ensure};
use rayon::prelude::*;
use std::{array::from_fn, f32::consts::TAU, time::Duration};

/// Allocation ceiling for the two samples, spatial index and steering work space.
pub const MAX_BIRDS: usize = 100_000;
/// Fixed simulation ticks per second, independent of presentation rate.
pub const HZ: u32 = 60;
/// Lower ground speed in metres per second.
pub const MIN_SPEED: f32 = 6.;
/// Upper ground speed in metres per second.
pub const MAX_SPEED: f32 = 20.;
/// Maximum change in velocity in metres per second squared, including turns.
pub const MAX_ACCELERATION: f32 = 18.;
const DT: f32 = 1. / HZ as f32;
const MAX_STEPS: u32 = 8;
const SIGHT: f32 = 4.;
const BUCKET_LIMIT: usize = 16;
const SPACING: f32 = 1.5;
const CRUISE: f32 = 12.;
const ALTITUDE: f32 = 70.;
const INLET_RADIUS: f32 = 220.;

type Vector = [f32; 3];

fn difference(a: Vector, b: Vector) -> Vector {
    from_fn(|i| a[i] - b[i])
}

fn add_scaled(a: Vector, b: Vector, scale: f32) -> Vector {
    from_fn(|i| a[i] + b[i] * scale)
}

fn dot(a: Vector, b: Vector) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}

fn limit(v: Vector, max: f32) -> Vector {
    let squared = dot(v, v);
    if squared > max * max {
        let scale = max / squared.sqrt();
        v.map(|x| x * scale)
    } else {
        v
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bird {
    pub position: [f32; 3],
    /// Ground velocity in metres per second. Its direction gives the heading.
    pub velocity: [f32; 3],
    /// Radians in [0, 2π).
    pub wing_phase: f32,
}

pub struct Flock {
    current: Vec<Bird>,
    previous: Vec<Bird>,
    grid: Grid,
    steering: Vec<Vector>,
    lanes: Vec<Vector>,
    workers: Option<rayon::ThreadPool>,
    tick: u64,
    phase: u32,
}

impl Flock {
    /// Seed a travelling bank with comparable local density at different counts.
    /// An empty flock is valid. Counts above [`MAX_BIRDS`] fail before allocation.
    pub fn new(count: usize, seed: u64) -> Result<Self> {
        ensure!(count <= MAX_BIRDS, "flock exceeds {MAX_BIRDS} birds");
        let threads = std::thread::available_parallelism()
            .map(usize::from)
            .unwrap_or(1)
            .min(12)
            .min(count / 1024);
        let workers = if threads > 1 {
            Some(
                rayon::ThreadPoolBuilder::new()
                    .num_threads(threads)
                    .build()?,
            )
        } else {
            None
        };
        let mut random = SplitMix64(seed);
        let mut width = 1;
        while width * width * width < count {
            width += 1;
        }
        // A jittered lattice gives neighbours stable initial spacing and keeps
        // nearby identities close in memory. Expand horizontally at high counts.
        let layers = width.div_ceil(2).min(24);
        let rows = count.div_ceil(width * layers).max(1);
        let dimensions = [rows, width, layers];
        let current: Vec<_> = (0..count)
            .map(|i| Bird {
                position: {
                    let cell = [i % rows, i / rows % width, i / (rows * width)];
                    let [x, y, z] = from_fn(|axis| {
                        let offset = cell[axis] as f32 - (dimensions[axis] - 1) as f32 * 0.5;
                        offset * 3.25 + random.signed() * 0.85
                    });
                    // A low arch curves the launch bank along the shore.
                    let bow = (x * 0.046).sin();
                    [x, y + 9. * bow, ALTITUDE + z + 7. * bow + 0.18 * y]
                },
                velocity: [
                    CRUISE + random.signed() * 2.,
                    random.signed() * 3.,
                    random.signed() * 1.5,
                ],
                wing_phase: (random.signed() + 1.) * (TAU / 2.),
            })
            .collect();
        Ok(Self {
            workers,
            steering: vec![[0.; 3]; count],
            // Remember a broad lane through the lift. Nearby birds can
            // exchange places and drift across lanes in a gust.
            lanes: current
                .iter()
                .map(|b| difference(b.position, [0., 0., ALTITUDE]))
                .collect(),
            previous: current.clone(),
            current,
            grid: Grid::new(count, width.next_power_of_two().max(4)),
            tick: 0,
            phase: 0,
        })
    }

    /// Largest number of birds indexed in a single bucket in the last tick.
    /// Nearby cells are considered separately. Distant grid aliases can share a bucket.
    pub fn peak_bucket(&self) -> usize {
        self.grid.peak
    }

    /// Number of CPU workers used for the last stage, including serial execution.
    pub fn workers(&self) -> usize {
        self.workers
            .as_ref()
            .map_or(1, rayon::ThreadPool::current_num_threads)
    }

    pub fn tick(&self) -> u64 {
        self.tick
    }

    pub fn birds(&self) -> &[Bird] {
        &self.current
    }

    pub fn previous(&self) -> &[Bird] {
        &self.previous
    }

    /// Fraction from the previous sample to the current one for presentation.
    pub fn fraction(&self) -> f64 {
        f64::from(self.phase) / 1e9
    }

    /// Advance by the time since the last update, returning the tick count run.
    /// Sample wind once per tick, starting at tick zero. After a stall, run at
    /// most eight ticks and keep only the fractional remainder.
    pub fn advance(&mut self, elapsed: Duration, mut wind: impl FnMut(u64) -> [f32; 3]) -> u32 {
        // Accumulate nanoseconds * Hz so 1/60 s never needs rounding.
        let total = u128::from(self.phase) + elapsed.as_nanos() * u128::from(HZ);
        self.phase = (total % 1_000_000_000) as u32;
        let steps = (total / 1_000_000_000).min(u128::from(MAX_STEPS)) as u32;
        for _ in 0..steps {
            self.step(wind(self.tick));
        }
        steps
    }

    /// Integrate one tick. Wind is a world-space velocity in metres per second.
    /// Limit its influence to [`MAX_SPEED`] and treat non-finite samples as calm.
    pub fn step(&mut self, wind: [f32; 3]) {
        let wind = if wind.into_iter().all(f32::is_finite) {
            limit(wind, MAX_SPEED)
        } else {
            [0.; 3]
        };
        self.grid.index(&self.current);
        let seconds = self.tick as f64 / f64::from(HZ);
        let wave = [0.38, -0.31].map(|r| (seconds * r % std::f64::consts::TAU) as f32);
        // Move the feeding ground between the headlands. The birds may
        // leave it in the wind and make their own turns to rejoin the bank.
        let rate = 0.067;
        let orbit = (seconds * rate % (std::f64::consts::TAU * 5.)) as f32;
        let (along, dx) = orbit.sin_cos();
        let (dy, away) = (1.4 * orbit).sin_cos();
        let coast = [152. * along, 63. * (1. - away), ALTITUDE];
        let course = [152. * rate as f32 * dx, 63. * rate as f32 * 1.4 * dy, 0.];
        // At high density, stagger neighbour sampling across three ticks.
        // Even two birds at the speed limit close at most 2 m between
        // samples, leaving the inner 1.5 m avoidance zone inside sight.
        let refresh = self.current.len() <= 8192 || self.tick == 0;
        let lane = (self.tick % 3) as usize;
        let step = |(id, (next, social)): (usize, (&mut Bird, &mut Vector))| {
            if refresh || id % 3 == lane {
                *social = self.grid.neighbours(&self.current, id).steering();
            }
            let bird = self.current[id];
            let [across, depth, height] = self.lanes[id];
            let centre = add_scaled(coast, [across, depth, 0.], 1.);
            let [x, y, _] = difference(centre, bird.position);
            let offset = [x, y, 0.];
            let correction = difference(offset, limit(offset, 15.));
            let target = add_scaled(course, correction, 0.21);
            let [dx, dy, _] = difference(target, bird.velocity);
            let force = add_scaled(*social, limit([dx, dy, 0.], 18.), 0.32);
            let force = add_scaled(force, [0., 0., height], 0.12);
            *next = bird.integrate(force, wind, wave);
        };
        if let Some(pool) = &self.workers {
            pool.install(|| {
                self.previous
                    .par_iter_mut()
                    .zip(self.steering.par_iter_mut())
                    .with_min_len(1024)
                    .enumerate()
                    .for_each(step)
            });
        } else {
            self.previous
                .iter_mut()
                .zip(&mut self.steering)
                .enumerate()
                .for_each(step);
        }
        std::mem::swap(&mut self.previous, &mut self.current);
        self.tick += 1;
    }
}

impl Bird {
    fn integrate(self, social: Vector, wind: Vector, wave: [f32; 2]) -> Self {
        let speed = dot(self.velocity, self.velocity).sqrt();
        let forward = self.velocity.map(|x| x / speed);
        // Relax towards cruising airspeed. Anticipate the edge of the inlet
        // and the water ahead so these turns share the same acceleration limit.
        let target = add_scaled(wind, forward, CRUISE);
        let mut force = add_scaled(social, difference(target, self.velocity), 0.6);
        let [x, y, z] = add_scaled(self.position, self.velocity, 3.);
        let ahead = [x, y, 0.];
        let outside = difference(ahead, limit(ahead, INLET_RADIUS));
        force = add_scaled(force, outside, -0.45);
        // A small lateral bias breaks the symmetry of a directly outward
        // course, where braking alone would pin a bird at minimum speed.
        force = add_scaled(force, [-outside[1], outside[0], 0.], 0.05);
        // Rolling lift lines pass along the shore. All birds in the same
        // parcel of air read the same vertical shear and turning pressure.
        let [x, y, _] = self.position;
        let crest = (x * 0.035 + y * 0.019 + wave[0]).sin();
        let swell = (x * 0.018 - y * 0.048 + wave[1]).sin();
        force[2] += (ALTITUDE + 16. * crest + 11. * swell - z) * 0.14 + (30. - z).max(0.) * 0.8;
        let turn = 1.3 * (swell - 0.65 * crest);
        force = add_scaled(force, [-forward[1], forward[0], 0.], turn);

        // Project the requested change onto the minimum forward speed first.
        // Both the acceleration cap and upper speed cap can then only shorten
        // the change. A final minimum-speed rescale could violate the turn limit.
        let mut change = force.map(|a| a * DT);
        let shortfall = MIN_SPEED - speed - dot(change, forward);
        if shortfall > 0. {
            change = add_scaled(change, forward, shortfall);
        }
        let change = limit(change, MAX_ACCELERATION * DT);
        let velocity = limit(add_scaled(self.velocity, change, 1.), MAX_SPEED);
        let mean = add_scaled(self.velocity, velocity, 1.);
        Self {
            position: add_scaled(self.position, mean, 0.5 * DT),
            velocity,
            wing_phase: (self.wing_phase + speed * 1.7 * DT) % TAU,
        }
    }
}

// Like the offline Fjord steering study, use a flat table of linked lists.
// Power-of-two wrapping hashes distant cells into a bounded table. At least
// four cells per axis keep all 27 probes distinct. The radius test below
// rejects aliases. Insertion and traversal order are fixed, even across runs.
struct Grid {
    side: usize,
    heads: Vec<u32>,
    links: Vec<u32>,
    counts: Vec<u32>,
    peak: usize,
}

const EMPTY: u32 = u32::MAX;

fn cell(position: Vector) -> [i32; 3] {
    position.map(|x| (x / SIGHT).floor() as i32)
}

impl Grid {
    fn new(count: usize, side: usize) -> Self {
        Self {
            side,
            heads: vec![EMPTY; side.pow(3)],
            links: vec![EMPTY; count],
            counts: vec![0; side.pow(3)],
            peak: 0,
        }
    }

    fn slot(&self, xyz: [i32; 3]) -> usize {
        let [x, y, z] = xyz.map(|c| c as usize & (self.side - 1));
        x + self.side * (y + self.side * z)
    }

    fn index(&mut self, birds: &[Bird]) {
        self.heads.fill(EMPTY);
        self.counts.fill(0);
        self.peak = 0;
        for (id, bird) in birds.iter().enumerate() {
            let slot = self.slot(cell(bird.position));
            self.counts[slot] += 1;
            self.peak = self.peak.max(self.counts[slot] as usize);
            self.links[id] = std::mem::replace(&mut self.heads[slot], id as u32);
        }
    }

    fn neighbours(&self, birds: &[Bird], id: usize) -> Neighbours {
        let bird = birds[id];
        let [x, y, z] = cell(bird.position);
        let mut local = Neighbours::default();
        for k in z - 1..=z + 1 {
            for j in y - 1..=y + 1 {
                for i in x - 1..=x + 1 {
                    let mut at = self.heads[self.slot([i, j, k])];
                    for _ in 0..BUCKET_LIMIT {
                        if at == EMPTY {
                            break;
                        }
                        let other = at as usize;
                        if other != id {
                            // Always evaluate in identity order, even for coincident birds.
                            let (a, b, sign) = if other < id {
                                (birds[other], bird, -1.)
                            } else {
                                (bird, birds[other], 1.)
                            };
                            if let Some(pair) = Neighbours::pair(a, b) {
                                local.add(pair, sign);
                            }
                        }
                        at = self.links[other];
                    }
                }
            }
        }
        local
    }
}

#[derive(Clone, Copy, Default)]
struct Neighbours {
    separation: Vector,
    alignment: Vector,
    cohesion: Vector,
    weight: f32,
}

impl Neighbours {
    fn add(&mut self, pair: Self, sign: f32) {
        self.weight += pair.weight;
        self.alignment = add_scaled(self.alignment, pair.alignment, sign);
        self.cohesion = add_scaled(self.cohesion, pair.cohesion, sign);
        self.separation = add_scaled(self.separation, pair.separation, sign);
    }

    fn pair(bird: Bird, other: Bird) -> Option<Self> {
        let offset = difference(other.position, bird.position);
        let squared = dot(offset, offset);
        if squared >= SIGHT * SIGHT {
            return None;
        }
        let weight = 1. - squared / (SIGHT * SIGHT);
        let relative = difference(other.velocity, bird.velocity);
        let mut separation = [0.; 3];
        // Aim away from the closest point of approach over the next quarter
        // second. Use the current distance for parallel or receding birds.
        let closing = -dot(offset, relative);
        let closest = if closing > 0. {
            let time = (closing / dot(relative, relative)).min(0.25);
            add_scaled(offset, relative, time)
        } else {
            offset
        };
        let distance_sq = dot(closest, closest);
        if distance_sq < SPACING * SPACING {
            if distance_sq > 1e-8 {
                let strength = 1. - SPACING / distance_sq.sqrt();
                separation = closest.map(|x| x * strength);
            } else {
                // On a collision course, turn across the line of approach.
                // Coincident parallel birds split by identity.
                let side = [relative[1], -relative[0], 0.];
                let length = dot(side, side).sqrt();
                separation = if length > 1e-5 {
                    side.map(|x| x * (SPACING / length))
                } else {
                    [0., SPACING, 0.]
                };
            }
        }
        Some(Self {
            separation,
            alignment: relative.map(|x| x * weight),
            cohesion: offset.map(|x| x * weight),
            weight,
        })
    }

    fn steering(&self) -> Vector {
        // Smoothly fade the influence of a last, distant neighbour. Close
        // avoidance remains strong even when the whole bank is in range.
        let alignment = self.alignment.map(|v| v * (2. / (2.4 + self.weight)));
        let social = add_scaled(
            limit(alignment, 9.),
            self.cohesion,
            0.75 / (1. + self.weight),
        );
        add_scaled(social, self.separation, 14.)
    }
}

// SplitMix64 with an explicit 24-bit sample conversion, including for seed zero.
struct SplitMix64(u64);

impl SplitMix64 {
    fn signed(&mut self) -> f32 {
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut x = self.0;
        x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        x ^= x >> 31;
        (x >> 40) as f32 * (2. / 16_777_216.) - 1.
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const CALM: Vector = [0.; 3];

    fn length(v: Vector) -> f32 {
        dot(v, v).sqrt()
    }

    fn bird(x: f32, y: f32) -> Bird {
        Bird {
            position: [x, y, ALTITUDE],
            velocity: [CRUISE, 0., 0.],
            wing_phase: 0.,
        }
    }

    #[test]
    fn different_displays_replay_the_same_seed_and_wind() {
        let mut a = Flock::new(32, 0).unwrap();
        let mut b = Flock::new(32, 0).unwrap();
        assert_ne!(a.birds(), Flock::new(32, 1).unwrap().birds());
        assert_eq!(a.previous(), a.birds());
        for (flock, hz) in [(&mut a, 60), (&mut b, 144)] {
            let mut last = Duration::ZERO;
            for frame in 1..=hz {
                let now = Duration::from_secs(frame) / hz as u32;
                flock.advance(now - last, |tick| [0., tick as f32 * 0.1, 0.]);
                last = now;
            }
            assert_eq!(flock.tick(), u64::from(HZ));
            assert_eq!(flock.fraction(), 0.);
        }
        assert_eq!(a.birds(), b.birds());
        assert_eq!(a.previous(), b.previous());
    }

    #[test]
    fn resume_drops_the_backlog_but_keeps_fractional_time() {
        let mut flock = Flock::new(0, 42).unwrap();
        let mut advance = |ms| flock.advance(Duration::from_millis(ms), |_| CALM);
        assert_eq!(advance(10), 0);
        assert_eq!(advance(60_000), MAX_STEPS);
        assert_eq!(advance(1), 0);
        assert_eq!(advance(6), 1);
        assert_eq!(flock.fraction(), 0.02);
        assert_eq!(flock.tick(), u64::from(MAX_STEPS + 1));
    }

    #[test]
    fn invalid_inputs_do_not_allocate_or_poison_the_next_sample() {
        assert!(Flock::new(usize::MAX, 0).is_err());
        let mut a = Flock::new(4, u64::MAX).unwrap();
        let mut b = Flock::new(4, u64::MAX).unwrap();
        for wind in [[f32::NAN, 1., 2.], [0., f32::INFINITY, 2.], CALM] {
            a.step(wind);
            b.step(CALM);
            assert_eq!(a.birds(), b.birds());
        }
    }

    #[test]
    fn grid_matches_all_pairs_across_negative_cells_and_hash_aliases() {
        let mut flock = Flock::new(64, 7).unwrap();
        flock.current[0] = bird(-0.1, -0.1);
        flock.current[1] = bird(0.1, 0.1);
        flock.current[2] = bird(0.1 + SIGHT * flock.grid.side as f32, 0.1);
        let birds = flock.birds().to_vec();
        flock.grid.index(&birds);
        for (i, &bird) in birds.iter().enumerate() {
            let mut all = Neighbours::default();
            for (j, &other) in birds.iter().enumerate() {
                if i != j
                    && let Some(pair) = Neighbours::pair(bird, other)
                {
                    all.add(pair, 1.);
                }
            }
            let actual = flock.grid.neighbours(&birds, i).steering();
            assert!(length(difference(actual, all.steering())) < 1e-4);
        }
    }

    #[test]
    fn staggered_steering_is_identical_on_one_or_more_workers() {
        let mut serial = Flock::new(8193, 7).unwrap();
        serial.workers = None;
        let mut parallel = Flock::new(8193, 7).unwrap();
        parallel.workers = Some(
            rayon::ThreadPoolBuilder::new()
                .num_threads(2)
                .build()
                .unwrap(),
        );
        for step in 0..5 {
            let wind = [1., step as f32 * 0.25, 0.];
            serial.step(wind);
            parallel.step(wind);
            assert_eq!(serial.birds(), parallel.birds());
            assert_eq!(serial.peak_bucket(), parallel.peak_bucket());
            for i in 0..12 {
                if step == 0 || i % 3 == step % 3 {
                    let neighbours = serial.grid.neighbours(serial.previous(), i);
                    assert_eq!(serial.steering[i], neighbours.steering());
                }
            }
        }
    }

    #[test]
    fn a_collapsed_flock_has_bounded_work_and_finite_steering() {
        let mut flock = Flock::new(4096, 42).unwrap();
        flock.current.fill(bird(0., 0.));
        flock.step(CALM);
        assert_eq!(flock.peak_bucket(), 4096);
        assert_eq!(
            flock.grid.neighbours(flock.previous(), 0).weight,
            BUCKET_LIMIT as f32
        );
        for bird in flock.birds() {
            assert!(bird.position.into_iter().all(f32::is_finite));
            assert!(bird.velocity.into_iter().all(f32::is_finite));
        }
    }

    #[test]
    fn close_and_coincident_birds_choose_opposite_sides() {
        for gap in [0., 0.5] {
            let mut flock = Flock::new(2, 42).unwrap();
            flock
                .current
                .copy_from_slice(&[bird(0., gap), bird(0., -gap)]);
            flock.lanes.fill([0.; 3]);
            flock.step(CALM);
            let [a, b] = flock.birds() else {
                unreachable!()
            };
            assert!(a.position[1] > gap && b.position[1] < -gap);
            // Non-coincident birds sample slightly different local winds.
            if gap == 0. {
                assert_eq!(a.velocity[1], -b.velocity[1]);
            } else {
                assert!((a.velocity[1] + b.velocity[1]).abs() < 0.005);
            }
            assert_eq!(flock.previous(), &[bird(0., gap), bird(0., -gap)]);
        }
    }

    #[test]
    fn approaching_birds_steer_aside_before_they_cross() {
        let mut flock = Flock::new(2, 42).unwrap();
        flock.current[0] = bird(-1.9, 0.);
        flock.current[1] = bird(1.9, 0.);
        flock.current[1].velocity[0] = -CRUISE;
        flock.lanes.fill([0.; 3]);
        for _ in 0..12 {
            flock.step(CALM);
            let [a, b] = flock.birds() else {
                unreachable!()
            };
            assert!(a.velocity[1] > 0. && b.velocity[1] < 0.);
            assert!(length(difference(a.position, b.position)) > 0.25);
        }
    }

    #[test]
    fn a_sustained_downdraft_turns_clear_of_the_water() {
        let mut flock = Flock::new(8, 9801).unwrap();
        for _ in 0..1200 {
            flock.step([0., 0., -20.]);
            for b in flock.birds() {
                assert!(b.position[2] > 0.);
            }
        }
    }

    #[test]
    fn a_bird_heading_straight_out_to_sea_turns_back() {
        let mut flock = Flock::new(1, 0).unwrap();
        flock.current[0] = bird(INLET_RADIUS, 0.);
        for _ in 0..600 {
            flock.step(CALM);
            if flock.birds()[0].velocity[0] < 0. {
                return;
            }
        }
        panic!("straight-line braking never became a turn");
    }

    #[test]
    fn cohesion_alignment_and_wind_act_independently() {
        let mut flock = Flock::new(2, 4).unwrap();
        flock.current.copy_from_slice(&[bird(0., 0.), bird(0., 3.)]);
        flock.current[1].velocity[0] += 2.;
        flock.step(CALM);
        let a = flock.birds()[0];
        assert!(a.velocity[1] > 0. && a.velocity[0] > CRUISE);
        flock
            .current
            .copy_from_slice(&[bird(0., 0.), bird(0., SIGHT)]);
        let mut alone = Flock::new(1, 4).unwrap();
        alone.current[0] = bird(0., 0.);
        alone.tick = flock.tick;
        alone.lanes[0] = flock.lanes[0];
        flock.step(CALM);
        alone.step(CALM);
        assert_eq!(flock.birds()[0], alone.birds()[0]);
        flock.step([0., 5., 0.]);
        assert!(flock.birds()[0].velocity[1] > 0.);
    }

    #[test]
    fn wind_and_turns_bound_actual_velocity_changes() {
        let mut flock = Flock::new(32, 42).unwrap();
        flock.current[0] = bird(INLET_RADIUS, 0.);
        flock.current[0].velocity[0] = MAX_SPEED;
        flock.current[1].velocity = [MIN_SPEED, 0., 0.];
        for i in 0..600 {
            let gust = if i % 120 < 60 { 1000. } else { -1000. };
            flock.step([gust, -gust, 0.]);
            for (before, after) in flock.previous().iter().zip(flock.birds()) {
                let speed = length(after.velocity);
                assert!((MIN_SPEED - 1e-5..=MAX_SPEED + 1e-5).contains(&speed));
                let delta = length(difference(after.velocity, before.velocity));
                assert!(delta <= MAX_ACCELERATION * DT + 1e-5);
                assert!(after.position.into_iter().all(f32::is_finite));
                assert!((0.0..TAU).contains(&after.wing_phase));
            }
        }
    }
}
