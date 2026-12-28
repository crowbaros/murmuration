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
pub const MAX_STEPS: u32 = 8;
const SIGHT: f32 = 4.;
pub const STAGGER_ABOVE: usize = 8192;
const BUCKET_LIMIT: usize = 48;
const SPACING: f32 = 1.5;
const RISING_SPACING: f32 = 2.2;
const LOOK_AHEAD: f32 = 0.2;
const CRUISE: f32 = 12.;
const ALTITUDE: f32 = 70.;
const INLET_RADIUS: f32 = 220.;

type Vector = [f32; 3];

/// Position of the rising bank's local origin in inlet metres.
pub const BANK_ORIGIN: Vector = [-64., 545., 0.];

/// The prevailing wind and a moving band of lift in the inlet.
#[derive(Clone, Copy, Default)]
pub struct Wind {
    pub velocity: Vector,
    pub(crate) front: [f32; 4],
}

impl From<Vector> for Wind {
    fn from(velocity: Vector) -> Self {
        Self {
            velocity,
            front: [0.; 4],
        }
    }
}

impl Wind {
    fn over_bank(self, [x, y, z]: Vector) -> Vector {
        let [a, b, d, power] = self.front;
        if power == 0. {
            return self.velocity;
        }
        // The air at the leading edge climbs over a shallow wedge of
        // cooler air. The higher birds meet it a little later.
        let q = a * (x + BANK_ORIGIN[0])
            + b * (y + BANK_ORIGIN[1])
            + d
            + a.abs() * 0.42 * (z - ALTITUDE);
        let up = (1. - 0.55 * q * q).max(0.).powi(2);
        let lee = (1. - 0.38 * (q + 1.61).powi(2)).max(0.).powi(2);
        let push = a.signum() * up;
        let lift = 4.5 * up - 1.7 * lee;
        add_scaled(self.velocity, [1.63 * push, 0., lift], power)
    }
}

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

// Stable differences between birds. Keep these separate from the two
// motion samples and out of the original density trial.
#[derive(Clone, Copy, Default)]
struct Gait {
    pace: f32,
    leeway: f32,
}

// Seed the route separately from the birds so its rhythm and direction
// survive changes in flock density.
struct Route {
    slow: f64,
    fast: f64,
    shore: f64,
    westward: bool,
    crossing: f64,
    descent: f64,
}

impl Route {
    fn new(seed: u64) -> Self {
        let mut random = SplitMix64(seed);
        Self {
            slow: 0.029 + 0.006 * f64::from(random.signed()),
            fast: 0.057 + 0.013 * f64::from(random.signed()),
            shore: 0.021 + 0.005 * f64::from(random.signed()),
            westward: random.signed() < 0.,
            crossing: 0.029 + 0.005 * f64::from(random.signed()),
            descent: (0.039 + 0.008 * f64::from(random.signed()))
                .copysign(f64::from(random.signed())),
        }
    }

    // A westbound launch starts farther out in the open channel, with
    // room to turn before the near headland hides the whole bank.
    fn start(&self) -> f32 {
        if self.westward { 0.32 } else { 0. }
    }

    // Once clear of the first turn, follow the feeding runs farther
    // across the water. The birds lose height as they come closer to shore
    // and can dive at any point in the crossing. Ease the feeding ground
    // onto this longer course over 36 seconds.
    fn forage(&self, seconds: f64, start: f32, coast: &mut Vector, course: &mut Vector) {
        let t = seconds - 48.;
        if t <= 0. {
            return;
        }
        let a = (t / 36.).min(1.) as f32;
        let weight = a * a * (3. - 2. * a);
        let rate = a * (1. - a) / 6.;
        let wave = |frequency: f64| {
            let (value, slope) = (frequency * t).sin_cos();
            (value as f32, (frequency * slope) as f32)
        };
        let (east, dx) = wave(if self.westward {
            -self.crossing
        } else {
            self.crossing
        });
        let (near, dy) = wave(self.shore);
        let (low, dz) = wave(self.descent);
        // Shorten the local turns to leave room for the long crossing.
        // Differentiate both the moving destination and the ease into it.
        let shift = [
            26. + 86. * east - 0.38 * coast[0] - 0.62 * start,
            -72. * near - 0.42 * coast[1],
            -9. - 34. * low - 11. * near,
        ];
        let velocity = [
            86. * dx - 0.38 * course[0],
            -72. * dy - 0.42 * course[1],
            -34. * dz - 11. * dy,
        ];
        *coast = add_scaled(*coast, shift, weight);
        *course = add_scaled(add_scaled(*course, velocity, weight), shift, rate);
    }
}

pub struct Flock {
    current: Vec<Bird>,
    previous: Vec<Bird>,
    grid: Grid,
    steering: Vec<Vector>,
    lanes: Vec<Vector>,
    gaits: Vec<Gait>,
    orbit_scale: f32,
    workers: Option<rayon::ThreadPool>,
    tick: u64,
    phase: u32,
    route: Option<Route>,
}

impl Flock {
    /// Seed a travelling bank with comparable local density at different counts.
    /// An empty flock is valid. Counts above [`MAX_BIRDS`] fail before allocation.
    pub fn new(count: usize, seed: u64) -> Result<Self> {
        Self::seeded(count, seed, false)
    }

    /// Start a loose ribbon lifting off a headland. Keep the lattice used by
    /// the CPU trial available separately for comparisons across densities.
    pub fn rising(count: usize, seed: u64) -> Result<Self> {
        ensure!(
            count <= STAGGER_ABOVE,
            "the rising bank needs a full refresh"
        );
        Self::seeded(count, seed, true)
    }

    fn seeded(count: usize, seed: u64, rising: bool) -> Result<Self> {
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
        let mut current: Vec<_> = (0..count)
            .map(|i| Bird {
                position: {
                    let cell = [i % rows, i / rows % width, i / (rows * width)];
                    let [x, y, z] = from_fn(|axis| {
                        let offset = cell[axis] as f32 - (dimensions[axis] - 1) as f32 * 0.5;
                        offset * 3.25 + random.signed() * 0.85
                    });
                    if rising {
                        // Stagger the leading edge, curl the ribbon with
                        // depth and leave a thinning tail behind the turn.
                        let spread = (rows as f32 * 1.625).max(1.);
                        let along = x / spread;
                        let bow = (along * 3.8 + y * 0.043).sin();
                        let width = 0.38 + 0.46 * (1. - along * along) + 0.19 * bow;
                        let lag = random.signed().max(0.).powi(6);
                        [
                            x * 1.42 + y * 0.73 - 16. * lag + 2.4 * random.signed(),
                            // Keep the bank shallow in camera depth. A broad 3-D volume
                            // projects as separate islands from the low shore camera.
                            0.48 * y + 8. * bow + 0.32 * z + 0.95 * random.signed(),
                            ALTITUDE + z * width + 7. * bow - 0.12 * y + 2. * random.signed()
                                - 6. * lag,
                        ]
                    } else {
                        let bow = (x * 0.046).sin();
                        [x, y + 9. * bow, ALTITUDE + z + 7. * bow + 0.18 * y]
                    }
                },
                velocity: [
                    CRUISE + random.signed() * 2.,
                    random.signed() * if rising { 1.5 } else { 3. },
                    random.signed() * if rising { 0.75 } else { 1.5 },
                ],
                wing_phase: (random.signed() + 1.) * (TAU / 2.),
            })
            .collect();
        let mut previous = current.clone();
        let mut grid = Grid::new(count, width.next_power_of_two().max(4));
        if rising {
            // Curling the launch ribbon can push birds into one another.
            // Relax the starting positions before recording their lanes,
            // without spending flight time or changing any wing phases.
            for round in 0..4 {
                grid.index(&previous, round);
                for (id, bird) in current.iter_mut().enumerate() {
                    let push = grid.neighbours(&previous, id, RISING_SPACING).separation;
                    bird.position = add_scaled(bird.position, limit(push, 2.), 0.4);
                }
                previous.copy_from_slice(&current);
            }
            grid.peak = 0;
            // Once airborne, index the point each bird is approaching.
            // Opposing streams then see one another before they overlap.
            grid.projected = Some(vec![[0.; 3]; count]);
        }
        // Leave room for the entire bank, even at a turn. Shorten the route
        // for a wider bank without changing the speed along the route.
        let radius = current
            .iter()
            .map(|bird| bird.position[0].hypot(bird.position[1]))
            .fold(0., f32::max);
        let orbit_scale = ((INLET_RADIUS - 12. - radius) / 152_f32.hypot(126.)).min(1.);
        ensure!(orbit_scale > 0., "bank exceeds inlet");
        let route = rising.then(|| Route::new(seed));
        let start = route.as_ref().map_or(0., Route::start) * (152. * orbit_scale);
        if route.as_ref().is_some_and(|r| r.westward) {
            for bird in &mut current {
                bird.position[0] = start - bird.position[0];
                bird.velocity[0] = -bird.velocity[0];
            }
            previous.copy_from_slice(&current);
        }
        let gaits = if rising {
            (0..count)
                .map(|_| {
                    // A few slower birds let the others get well ahead
                    // before pulling back into their lane.
                    let lag = random.signed().max(0.).powi(12);
                    Gait {
                        pace: 0.8 * random.signed() - lag,
                        leeway: 18. * lag,
                    }
                })
                .collect()
        } else {
            Vec::new()
        };
        Ok(Self {
            gaits,
            orbit_scale,
            workers,
            steering: vec![[0.; 3]; count],
            // Remember a broad lane through the lift. Nearby birds can
            // exchange places and drift across lanes in a gust.
            lanes: current
                .iter()
                .map(|b| difference(b.position, [start, 0., ALTITUDE]))
                .collect(),
            previous,
            current,
            grid,
            tick: 0,
            phase: 0,
            route,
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

    fn feeding_ground(&self, seconds: f64) -> (Vector, Vector, Option<Turn>) {
        // Move the feeding ground between the headlands. The birds may
        // leave it in the wind and make their own turns to rejoin the bank.
        let base = 0.067 / f64::from(self.orbit_scale);
        let (orbit, rate, shore, drift) = if let Some(route) = &self.route {
            // Leave the first crossing alone. Integrate each change in
            // pace so the position and tangent agree even hours later.
            let elapsed = (seconds - std::f64::consts::PI / base).max(0.);
            let (slow, a) = (elapsed * route.slow).sin_cos();
            let (fast, b) = (elapsed * route.fast).sin_cos();
            let shift = 0.32 * (a - 1.) / route.slow + 0.18 * (1. - b) / route.fast;
            let rate = base * (1. - 0.32 * slow + 0.18 * fast);
            let (rise, offset) = (elapsed * route.shore).sin_cos();
            (
                (seconds + shift) * base,
                rate,
                offset as f32,
                (-rise * route.shore) as f32,
            )
        } else {
            (seconds * base, base, 1., 0.)
        };
        let orbit = (orbit % (std::f64::consts::TAU * 5.)) as f32;
        let (along, dx) = orbit.sin_cos();
        let (dy, away) = (1.4 * orbit).sin_cos();
        let x = 152. * self.orbit_scale;
        let y = 63. * self.orbit_scale;
        // The near side of the point catches the rising flock before the
        // rock can hide the low stream from the shore.
        let (direction, start, bend) = if let Some(route) = &self.route {
            let start = route.start();
            let bend = 0.22 * along.max(0.) + start * (-along).max(0.);
            (if route.westward { -1. } else { 1. }, start, bend)
        } else {
            (1., 0., 0.)
        };
        let mut coast = [
            x * start + direction * x * along * (1. - bend),
            y * (shore - away),
            ALTITUDE,
        ];
        let mut course = [
            direction * x * rate as f32 * dx * (1. - 2. * bend),
            y * rate as f32 * 1.4 * dy + y * drift,
            0.,
        ];
        let turn = self.route.as_ref().map(|route| {
            route.forage(seconds, x * start, &mut coast, &mut course);
            // Follow an ellipse through the bend. Flatten it on longer
            // routes so a small bank can still wheel sharply. The derivative
            // of its heading gives the angular velocity of the lanes.
            let breadth = (0.30 / self.orbit_scale.powi(2)).min(1.);
            let inward = direction * breadth * along;
            let norm = dx.hypot(inward);
            // Smaller banks close ranks at the point. Use sin² so the
            // lanes open smoothly on either crossing. Keep the full
            // width of the crest when all 8,192 birds are in flight.
            let narrow = 1. - self.current.len() as f32 / STAGGER_ABOVE as f32;
            Turn {
                heading: [dx / norm, inward / norm],
                yaw: direction * rate as f32 * breadth / norm.powi(2),
                tuck: narrow * along.powi(2),
                tuck_rate: 2. * narrow * along * dx * rate as f32,
                coast,
                low: ((ALTITUDE - coast[2]) / 53.).clamp(0., 1.),
                side: direction * along,
                outward: (course[1] / (y * 1.4 * rate as f32)).clamp(0., 1.),
            }
        });
        (coast, course, turn)
    }

    /// Integrate one tick in the inlet wind or a uniform velocity in m/s.
    /// Treat non-finite samples as calm.
    pub fn step(&mut self, wind: impl Into<Wind>) {
        let mut air = wind.into();
        let finite = air
            .velocity
            .into_iter()
            .chain(air.front)
            .all(f32::is_finite);
        if finite {
            air.velocity = limit(air.velocity, MAX_SPEED);
        } else {
            air = Wind::default();
        }
        let stagger = self.current.len() > STAGGER_ABOVE;
        self.grid.index(
            &self.current,
            if stagger { self.tick / 3 } else { self.tick },
        );
        let seconds = self.tick as f64 / f64::from(HZ);
        let wave = [0.38, -0.31].map(|r| (seconds * r % std::f64::consts::TAU) as f32);
        let (coast, course, turn) = self.feeding_ground(seconds);
        // At high density, stagger neighbour sampling across three ticks.
        // Even two birds at the speed limit close at most 2 m between
        // samples, leaving the configured avoidance zone inside sight.
        let refresh = !stagger || self.tick == 0;
        // The authored CPU flock benefits from local attraction. The rising
        // bank keeps its broad lanes instead, using only a light attraction
        // so the live stream does not collapse into separate clumps.
        let (spacing, cohesion_gain, lane_radius, lane_gain) = if turn.is_some() {
            (RISING_SPACING, 0.18, 1.5, 0.55)
        } else {
            (SPACING, 0.75, 15., 0.21)
        };
        let stagger_lane = (self.tick % 3) as usize;
        let step = |(id, (next, social)): (usize, (&mut Bird, &mut Vector))| {
            if refresh || id % 3 == stagger_lane {
                *social = self
                    .grid
                    .neighbours(&self.current, id, spacing)
                    .steering(cohesion_gain);
            }
            let bird = self.current[id];
            let gait = self.gaits.get(id).copied().unwrap_or_default();
            let (lane, course) = match &turn {
                Some(turn) => turn.lane(self.lanes[id], gait.pace, course),
                None => (self.lanes[id], course),
            };
            let centre = add_scaled(coast, lane, 1.);
            let [x, y, _] = difference(centre, bird.position);
            let offset = [x, y, 0.];
            let correction = difference(offset, limit(offset, lane_radius + gait.leeway));
            let target = add_scaled(course, correction, lane_gain);
            let [dx, dy, _] = difference(target, bird.velocity);
            let force = add_scaled(*social, limit([dx, dy, 0.], 18.), 0.32);
            let force = add_scaled(force, [0., 0., lane[2] + 3.5 * course[2]], 0.12);
            let wind = air.over_bank(bird.position);
            *next = bird.integrate(force, wind, wave, turn.as_ref(), gait.pace);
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

// The leading edge wheels back over the inlet while the tail is still
// arriving. Rotate each lane's destination and include its tangent velocity
// in the steering request. The birds themselves still have to fly the turn.
struct Turn {
    heading: [f32; 2],
    yaw: f32,
    tuck: f32,
    tuck_rate: f32,
    coast: Vector,
    low: f32,
    side: f32,
    outward: f32,
}

impl Turn {
    // Return a position relative to the feeding ground and the ground
    // velocity in the horizontal plane. Lift sets the rate of climb.
    fn lane(&self, [across, depth, height]: Vector, pace: f32, course: Vector) -> (Vector, Vector) {
        // Faster birds favour a higher line over deeper water. Include
        // the change in both reach and spread in the lane's velocity.
        let reach = 6. - 4. * self.tuck;
        let depth = depth + reach * pace;
        let height = (height + reach * pace) * (1. - 0.30 * self.tuck) * (1. - 0.52 * self.low);
        let spread = 1. - 0.15 * self.tuck;
        let depth_rate = -self.tuck_rate * (0.15 * depth + 4. * pace * spread);
        let depth = depth * spread;

        let [forward, inward] = self.heading;
        // Curl the ribbon around the point. At heading θ the front
        // leads by bend·sin²θ and the tail trails by the same angle.
        // Differentiate that offset too, so the birds fly into the bend.
        let bend = (0.007 * across).clamp(-0.8, 0.8);
        let yaw = self.yaw * (1. + 2. * bend * forward * inward);
        let (s, c) = (bend * inward * inward).sin_cos();
        let (forward, inward) = (forward * c - inward * s, inward * c + forward * s);
        let x = across * forward - depth * inward;
        let y = across * inward + depth * forward;
        let tangent = add_scaled(course, [-y, x, 0.], yaw);
        let velocity = add_scaled(tangent, [-inward, forward, 0.], depth_rate);
        ([x, y, height], velocity)
    }

    // As the birds fly away from shore the outer edge finds the lift
    // first. A sloping boundary divides the rising air from the sheltered
    // route below. Membership follows position, so it can change in a gust.
    fn lift(&self, position: Vector, ripple: f32) -> f32 {
        let [x, y, z] = difference(position, self.coast);
        let exposure = (self.side * (self.side + 0.006 * x) + 0.0015 * y) * self.outward;
        let pressure = ((exposure - 0.34) / 0.48).clamp(0., 1.);
        let branch = ((z + 5. + 0.05 * y + 1.5 * ripple) / 6.).clamp(-1., 1.);
        pressure * pressure * (3. - 2. * pressure) * branch
    }

    // A stream on the far side rides over the sheltered birds. The slope
    // of the lift lets the higher birds hold it a little longer.
    fn updraft(&self, position: Vector, crest: f32) -> f32 {
        let [x, y, z] = difference(position, self.coast);
        let bank = y + 0.23 * x + 0.41 * z + 5. * crest;
        let edge = ((bank - 3.) / 22.).clamp(0., 1.);
        self.low.powi(2) * edge.powi(2) * (3. - 2. * edge)
    }
}

impl Bird {
    fn integrate(
        self,
        social: Vector,
        wind: Vector,
        wave: [f32; 2],
        turn: Option<&Turn>,
        pace: f32,
    ) -> Self {
        let speed = dot(self.velocity, self.velocity).sqrt();
        let forward = self.velocity.map(|x| x / speed);
        // Relax towards cruising airspeed. Anticipate the edge of the inlet
        // and the water ahead so these turns share the same acceleration limit.
        let target = add_scaled(wind, forward, CRUISE + pace);
        let mut force = add_scaled(social, difference(target, self.velocity), 0.6);
        let [x, y, z] = add_scaled(self.position, self.velocity, 3.);
        let ahead = [x, y, 0.];
        // A slow bird can still fly straight out for several seconds
        // while it banks. Reserve two more seconds at minimum speed.
        let margin = if turn.is_some() { 2. * MIN_SPEED } else { 0. };
        let outside = difference(ahead, limit(ahead, INLET_RADIUS - margin));
        force = add_scaled(force, outside, -0.45);
        // Turn towards the nearer tangent. Braking alone would pin a
        // bird on a directly outward course at minimum speed.
        let bias = if turn.is_some() {
            0.3 * (x * self.velocity[1] - y * self.velocity[0]).signum()
        } else {
            0.05
        };
        force = add_scaled(force, [-outside[1], outside[0], 0.], bias);
        // Rolling lift lines pass along the shore. All birds in the same
        // parcel of air read the same vertical shear and turning pressure.
        let [x, y, _] = self.position;
        let crest = (x * 0.035 + y * 0.019 + wave[0]).sin();
        let swell = (x * 0.018 - y * 0.048 + wave[1]).sin();
        let mut level = ALTITUDE + 16. * crest + 11. * swell;
        let mut clearance = 30.;
        let mut beat = speed;
        if let Some(turn) = turn {
            let lift = turn.lift(self.position, crest - swell);
            // The upper stream swings wide. Keep some of the rolling
            // motion in both streams as the air carries them apart.
            force[0] += 1.75 * turn.side * lift;
            level += 19. * lift - 0.45 * lift.abs() * (level - ALTITUDE);
            // Near the inside of a bend, carry the high tail down and
            // out over the inlet before it stalls above the near shore.
            let shelter = ((turn.coast[1] - y) / 32.).clamp(0., 1.) * turn.side.powi(2);
            let high = (self.position[2] - turn.coast[2] - 3.).clamp(0., 20.) * shelter;
            level -= 0.8 * high;
            force[1] += 0.3 * high;
            // The lower line follows the surface of the inlet. Keep
            // the rolling lift but flatten the troughs above the water.
            level = turn.coast[2] + (level - ALTITUDE) * (1. - 0.73 * turn.low);
            level += (39. + 6. * swell) * turn.updraft(self.position, crest);
            // Even at the bottom of a dive, leave at least a second
            // and a half of sinking air in which to pull up.
            clearance = (clearance - 21. * turn.low).max(-1.5 * wind[2]);
            // Work harder into a climb. A dive adds ground speed even as
            // the wings settle into a glide. Keep phase moving forward.
            beat = CRUISE + 0.25 * (speed - CRUISE) + 0.7 * self.velocity[2].clamp(-4., 4.);
            beat *= 1. + 0.13 * pace;
        }
        force[2] += (level - z) * 0.14 + (clearance - z).max(0.) * 0.8;
        let shear = 1.3 * (swell - 0.65 * crest);
        force = add_scaled(force, [-forward[1], forward[0], 0.], shear);

        // A climb or dive cannot substitute for forward flight in a bank.
        // Ease out of the steepest pitches and keep enough horizontal
        // speed to steer round the bend even when the lift is strongest.
        let (axis, along) = if turn.is_some() {
            let [x, y, climb] = self.velocity;
            let horizontal = (x * x + y * y).sqrt();
            force[2] -= 0.75 * climb.signum() * (climb.abs() - 5.).max(0.).powi(2);
            ([x / horizontal, y / horizontal, 0.], horizontal)
        } else {
            (forward, speed)
        };
        // Project the requested change onto the minimum forward speed first.
        // Both the acceleration cap and upper speed cap can then only shorten
        // the change. A final minimum-speed rescale could violate the turn limit.
        let mut change = force.map(|a| a * DT);
        let shortfall = MIN_SPEED - along - dot(change, axis);
        if shortfall > 0. {
            change = add_scaled(change, axis, shortfall);
        }
        let change = limit(change, MAX_ACCELERATION * DT);
        let velocity = limit(add_scaled(self.velocity, change, 1.), MAX_SPEED);
        let mean = add_scaled(self.velocity, velocity, 1.);
        Self {
            position: add_scaled(self.position, mean, 0.5 * DT),
            velocity,
            wing_phase: (self.wing_phase + beat * 1.7 * DT) % TAU,
        }
    }
}

// Power-of-two wrapping keeps the table bounded. At least four cells per
// axis keep all 27 probes distinct. Distance rejects far-away aliases.
struct Grid {
    side: usize,
    ends: Vec<u32>,
    ids: Vec<u32>,
    // In bucket order, parallel to ids. Only the rising flock looks ahead.
    projected: Option<Vec<Vector>>,
    round: u64,
    peak: usize,
}

fn cell(position: Vector) -> [i32; 3] {
    position.map(|x| (x / SIGHT).floor() as i32)
}

impl Grid {
    fn new(count: usize, side: usize) -> Self {
        Self {
            side,
            ends: vec![0; side.pow(3) + 1],
            ids: vec![0; count],
            projected: None,
            round: 0,
            peak: 0,
        }
    }

    fn slot(&self, xyz: [i32; 3]) -> usize {
        let [x, y, z] = xyz.map(|c| c as usize & (self.side - 1));
        x + self.side * (y + self.side * z)
    }

    fn lead(&self) -> f32 {
        if self.projected.is_some() {
            LOOK_AHEAD
        } else {
            0.
        }
    }

    fn project(&self, bird: Bird) -> Vector {
        if self.projected.is_some() {
            add_scaled(bird.position, bird.velocity, LOOK_AHEAD)
        } else {
            bird.position
        }
    }

    fn index(&mut self, birds: &[Bird], round: u64) {
        self.round = round;
        self.ends.fill(0);
        for bird in birds {
            let slot = self.slot(cell(self.project(*bird)));
            self.ends[slot + 1] += 1;
        }
        // Counting sort packs each bucket in identity order. Start offsets
        // become exclusive ends as the second pass fills the slices.
        self.peak = 0;
        let mut total = 0;
        for size in &mut self.ends[1..] {
            self.peak = self.peak.max(*size as usize);
            let count = *size;
            *size = total;
            total += count;
        }
        for (id, bird) in birds.iter().enumerate() {
            let centre = self.project(*bird);
            let slot = self.slot(cell(centre));
            let end = &mut self.ends[slot + 1];
            self.ids[*end as usize] = id as u32;
            if let Some(projected) = &mut self.projected {
                projected[*end as usize] = centre;
            }
            *end += 1;
        }
    }

    fn bucket(&self, xyz: [i32; 3]) -> &[u32] {
        let slot = self.slot(xyz);
        &self.ids[self.ends[slot] as usize..self.ends[slot + 1] as usize]
    }

    fn sample(&self, bucket: &[u32], id: usize, mut visit: impl FnMut(usize)) {
        if bucket.len() <= BUCKET_LIMIT {
            for &other in bucket {
                if other as usize != id {
                    visit(other as usize);
                }
            }
            return;
        }
        // A different offset for each observer, advancing a full window
        // per refresh. A stable crowded cell exposes every identity within
        // ceil(len / BUCKET_LIMIT) refreshes. Self never uses a place.
        let offset = (id as u64).wrapping_mul(0x9e37_79b9);
        let start =
            offset.wrapping_add(self.round.wrapping_mul(BUCKET_LIMIT as u64)) % bucket.len() as u64;
        let (head, tail) = bucket.split_at(start as usize);
        for &other in tail
            .iter()
            .chain(head)
            .filter(|&&n| n as usize != id)
            .take(BUCKET_LIMIT)
        {
            visit(other as usize);
        }
    }

    // Counting sort packs consecutive x cells together. Walk one slice
    // unless the row wraps or a bucket might need a rotating sample.
    // Keep the three cells in the same order on both paths.
    fn visit_row(
        &self,
        [x, y, z]: [i32; 3],
        id: usize,
        centre: Vector,
        mut visit: impl FnMut(usize),
    ) {
        let first = self.slot([x - 1, y, z]);
        let last = self.slot([x + 1, y, z]);
        if first < last && self.peak <= BUCKET_LIMIT {
            let range = self.ends[first] as usize..self.ends[last + 1] as usize;
            let ids = &self.ids[range.clone()];
            if let Some(projected) = &self.projected {
                // Reject distant points before fetching the whole bird. Two
                // separately rounded projections can disagree with relative
                // motion at the boundary. Allow for both birds' travel near
                // the origin. observe() still applies the exact sight test.
                let reach = SIGHT + 2. * MAX_SPEED * LOOK_AHEAD;
                let extent = centre.into_iter().map(f32::abs).fold(reach, f32::max);
                let radius_sq = (SIGHT + 8. * f32::EPSILON * extent).powi(2);
                for (&other, &point) in ids.iter().zip(&projected[range]) {
                    let delta = difference(point, centre);
                    if dot(delta, delta) < radius_sq && other as usize != id {
                        visit(other as usize);
                    }
                }
            } else {
                for &other in ids {
                    if other as usize != id {
                        visit(other as usize);
                    }
                }
            }
        } else {
            for i in x - 1..=x + 1 {
                self.sample(self.bucket([i, y, z]), id, &mut visit);
            }
        }
    }

    fn neighbours(&self, birds: &[Bird], id: usize, spacing: f32) -> Neighbours {
        let bird = birds[id];
        let centre = self.project(bird);
        let [x, y, z] = cell(centre);
        let mut local = Neighbours::default();
        for k in z - 1..=z + 1 {
            for j in y - 1..=y + 1 {
                self.visit_row([x, j, k], id, centre, |other| {
                    local.observe(bird, birds[other], spacing, self.lead(), id < other);
                });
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
    fn observe(&mut self, bird: Bird, other: Bird, spacing: f32, lead: f32, lower_id: bool) {
        let offset = difference(other.position, bird.position);
        let relative = difference(other.velocity, bird.velocity);
        let projected = if lead == 0. {
            offset
        } else {
            add_scaled(offset, relative, lead)
        };
        if dot(projected, projected) >= SIGHT * SIGHT {
            return;
        }
        // A distant bird on a collision course matters for avoidance
        // alone. Keep alignment and attraction local to the present.
        let weight = (1. - dot(offset, offset) / (SIGHT * SIGHT)).max(0.);
        let mut separation = [0.; 3];
        // Check both sides of the projected sample. The original grid
        // uses present positions and a quarter second of prediction.
        let closing = -dot(offset, relative);
        let closest = if closing > 0. {
            let time = (closing / dot(relative, relative)).min((2. * lead).max(0.25));
            add_scaled(offset, relative, time)
        } else {
            offset
        };
        let distance_sq = dot(closest, closest);
        if distance_sq < spacing * spacing {
            if distance_sq > 1e-8 {
                let distance = distance_sq.sqrt();
                let mut strength = 1. - spacing / distance;
                if lead > 0. {
                    // Give the tightest pass priority over several
                    // neighbours brushing the edge of the avoidance zone.
                    strength *= 1. + (spacing - distance).powi(2);
                }
                separation = closest.map(|x| x * strength);
            } else {
                // On a collision course, turn across the line of approach.
                // Coincident parallel birds split by identity.
                let side = [relative[1], -relative[0], 0.];
                let length = dot(side, side).sqrt();
                separation = if length > 1e-5 {
                    side.map(|x| x * (spacing / length))
                } else {
                    [0., if lower_id { spacing } else { -spacing }, 0.]
                };
            }
        }
        self.weight += weight;
        self.separation = add_scaled(self.separation, separation, 1.);
        self.alignment = add_scaled(self.alignment, relative, weight);
        self.cohesion = add_scaled(self.cohesion, offset, weight);
    }

    fn steering(&self, cohesion_gain: f32) -> Vector {
        // Smoothly fade the influence of a last, distant neighbour. Close
        // avoidance remains strong even when the whole bank is in range.
        let alignment = self.alignment.map(|v| v * (2. / (2.4 + self.weight)));
        let social = add_scaled(
            limit(alignment, 9.),
            self.cohesion,
            cohesion_gain / (1. + self.weight),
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
    fn only_the_birds_in_the_passing_front_feel_its_lift() {
        let mut wind = Wind {
            velocity: [1., 0., 0.],
            front: [0.04, 0., 0., 1.],
        };
        let west = [-32., 0., ALTITUDE];
        let east = [32., 0., ALTITUDE];
        wind.front[2] = -0.04 * (BANK_ORIGIN[0] + west[0]);
        assert!(wind.over_bank(west)[2] > 4.);
        assert_eq!(wind.over_bank(east), wind.velocity);
        wind.front[2] -= 0.04 * 32.;
        assert!(wind.over_bank(west)[2] < 0.);
        assert!(wind.over_bank(east)[2] < 0.1);
        wind.front[2] -= 0.04 * 32.;
        assert!(wind.over_bank(east)[2] > 4.);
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
        a.step(Wind {
            velocity: [1., 0., 0.],
            front: [0.04, 0., f32::NAN, 1.],
        });
        b.step(CALM);
        assert_eq!(a.birds(), b.birds());
    }

    #[test]
    fn grid_matches_all_pairs_across_negative_cells_and_hash_aliases() {
        for (mut flock, spacing) in [
            (Flock::new(64, 7).unwrap(), SPACING),
            (Flock::rising(64, 7).unwrap(), RISING_SPACING),
        ] {
            flock.current[0] = bird(-0.1, -0.1);
            flock.current[1] = bird(0.1, 0.1);
            flock.current[2] = bird(0.1 + SIGHT * flock.grid.side as f32, 0.1);
            // These two fall on opposite sides of the grid origin and only
            // share a neighbourhood in the projected search.
            flock.current[3] = bird(-4.1, -4.3);
            flock.current[4] = bird(4.1, -4.2);
            flock.current[4].velocity[0] = -CRUISE;
            let birds = flock.birds().to_vec();
            flock.grid.index(&birds, 0);
            for (i, &bird) in birds.iter().enumerate() {
                let mut all = Neighbours::default();
                for (j, &other) in birds.iter().enumerate() {
                    if i != j {
                        all.observe(bird, other, spacing, flock.grid.lead(), i < j);
                    }
                }
                let actual = flock.grid.neighbours(&birds, i, spacing).steering(0.75);
                assert!(length(difference(actual, all.steering(0.75))) < 1e-4);
            }
        }
    }

    #[test]
    fn a_grid_row_preserves_the_order_and_limit_of_each_bucket() {
        // Exercise both ends of the wrapped grid. The three buckets
        // together can exceed the limit even when each fits by itself.
        for count in [BUCKET_LIMIT, BUCKET_LIMIT + 1] {
            let birds: Vec<_> = (0..4 * count)
                .map(|i| bird((i % 4) as f32 * SIGHT, 0.))
                .collect();
            let mut grid = Grid::new(birds.len(), 4);
            grid.index(&birds, 3);
            for (id, bird) in birds.iter().enumerate() {
                let [x, y, z] = cell(bird.position);
                let mut expected = Vec::new();
                for i in x - 1..=x + 1 {
                    grid.sample(grid.bucket([i, y, z]), id, |other| expected.push(other));
                }
                let mut actual = Vec::new();
                grid.visit_row([x, y, z], id, bird.position, |other| actual.push(other));
                assert_eq!(actual, expected);
            }
        }
    }

    #[test]
    fn a_projected_row_rejects_distant_birds_but_keeps_a_rounded_neighbour() {
        let mut flock = Flock::rising(3, 1).unwrap();
        let mut birds = [bird(132., 0.), bird(135.5, 0.), bird(137.25, 0.)];
        birds[0].velocity[0] = 8.;
        birds[1].velocity[0] = 10.499_999;
        birds[2].velocity[0] = 8.;
        let grid = &mut flock.grid;
        grid.index(&birds, 0);
        let projected = birds.map(|b| grid.project(b));
        // Separately rounded positions put the second bird exactly on the
        // boundary. Its relative motion puts it just inside the radius.
        assert_eq!(projected[1][0] - projected[0][0], SIGHT);
        let mut expected = Neighbours::default();
        expected.observe(birds[0], birds[1], RISING_SPACING, grid.lead(), true);
        assert!(expected.weight > 0.);
        let mut seen = Vec::new();
        grid.visit_row(cell(projected[0]), 0, projected[0], |other| {
            seen.push(other)
        });
        assert_eq!(seen, [1]);
        assert_eq!(
            grid.neighbours(&birds, 0, RISING_SPACING).steering(0.18),
            expected.steering(0.18)
        );
    }

    #[test]
    fn projected_rows_match_individual_buckets_on_every_refresh() {
        for (count, seed) in [(0, 0), (1, 1), (197, 7), (2048, 9801)] {
            let mut flock = Flock::rising(count, seed).unwrap();
            for tick in 0..5 {
                // End with a crowded bucket that needs a rotating sample.
                if count > BUCKET_LIMIT && tick == 4 {
                    flock.current[..=BUCKET_LIMIT].fill(bird(-10., 3.));
                }
                flock.step([-1., 2., 0.]);
                let grid = &flock.grid;
                let birds = flock.previous();
                for (id, &bird) in birds.iter().enumerate() {
                    let [x, y, z] = cell(add_scaled(bird.position, bird.velocity, LOOK_AHEAD));
                    let mut expected = Neighbours::default();
                    for k in z - 1..=z + 1 {
                        for j in y - 1..=y + 1 {
                            for i in x - 1..=x + 1 {
                                grid.sample(grid.bucket([i, j, k]), id, |other| {
                                    expected.observe(
                                        bird,
                                        birds[other],
                                        RISING_SPACING,
                                        LOOK_AHEAD,
                                        id < other,
                                    );
                                });
                            }
                        }
                    }
                    assert_eq!(
                        flock.steering[id].map(f32::to_bits),
                        expected.steering(0.18).map(f32::to_bits)
                    );
                }
            }
        }
    }

    #[test]
    fn a_distant_oncoming_bird_only_influences_avoidance() {
        let a = bird(-4.1, 0.);
        let mut b = bird(4.1, 0.1);
        b.velocity[0] = -CRUISE;
        let mut pair = Neighbours::default();
        pair.observe(a, b, RISING_SPACING, LOOK_AHEAD, true);
        assert_eq!(pair.alignment, CALM);
        assert_eq!(pair.cohesion, CALM);
        assert_eq!(pair.weight, 0.);
        assert!(pair.separation[1] < 0.);
        b.velocity[0] = CRUISE;
        let mut apart = Neighbours::default();
        apart.observe(a, b, RISING_SPACING, LOOK_AHEAD, true);
        assert_eq!(apart.steering(0.18), CALM);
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
                    let neighbours = serial.grid.neighbours(serial.previous(), i, SPACING);
                    assert_eq!(serial.steering[i], neighbours.steering(0.75));
                }
            }
        }
    }

    #[test]
    fn the_widest_bank_keeps_every_lane_target_inside_the_inlet() {
        let flock = Flock::new(MAX_BIRDS, 9801).unwrap();
        for seconds in (0..480).step_by(3) {
            let (coast, _, _) = flock.feeding_ground(seconds as f64);
            for [x, y, _] in &flock.lanes {
                let radius = (coast[0] + x).hypot(coast[1] + y);
                assert!(radius <= INLET_RADIUS, "lane target at {radius:.1} m");
            }
        }
    }

    #[test]
    fn a_crowded_bucket_rotates_past_high_identities() {
        let mut flock = Flock::new(BUCKET_LIMIT * 3, 7).unwrap();
        for _ in 0..3 {
            // Only the lowest identity is near the observer. All the other
            // occupants share its cell, just outside the observer's reach.
            flock.current.fill(bird(3.9, 3.9));
            flock.current[0] = bird(0.2, 0.2);
            let observer = flock.current.len() - 1;
            flock.current[observer] = bird(-0.1, -0.1);
            flock.step(CALM);
            if flock.steering[observer] != CALM {
                return;
            }
        }
        panic!("the lowest identity never participated in avoidance");
    }

    #[test]
    fn stable_overflow_covers_every_other_identity_in_one_rotation() {
        for count in [
            BUCKET_LIMIT + 1,
            BUCKET_LIMIT * 2 - 1,
            BUCKET_LIMIT * 2,
            BUCKET_LIMIT * 2 + 1,
            173,
        ] {
            let birds = vec![bird(0., 0.); count];
            let mut grid = Grid::new(count, 4);
            for observer in 0..count {
                let mut seen = vec![false; count];
                for round in 0..count.div_ceil(BUCKET_LIMIT) {
                    grid.index(&birds, round as u64);
                    let mut visits = 0;
                    grid.sample(
                        grid.bucket(cell(birds[observer].position)),
                        observer,
                        |other| {
                            seen[other] = true;
                            visits += 1;
                        },
                    );
                    assert_eq!(visits, BUCKET_LIMIT);
                }
                assert!(!seen[observer]);
                assert_eq!(seen.iter().filter(|&&x| x).count(), count - 1);
            }
        }
    }

    // Match the uncapped search to actual refreshes. Directed counts include
    // A looking for B and B looking for A when both are due to steer.
    fn close_neighbours(flock: &Flock, step: u32) -> (usize, usize) {
        let grid = &flock.grid;
        let birds = flock.previous();
        let mut close = 0;
        let mut sampled = 0;
        for (id, bird) in birds.iter().enumerate() {
            if birds.len() > STAGGER_ABOVE && id % 3 != step as usize % 3 {
                continue;
            }
            let [x, y, z] = cell(bird.position);
            let near = |other: usize| {
                let d = difference(birds[other].position, bird.position);
                other != id && dot(d, d) < SPACING * SPACING
            };
            for k in z - 1..=z + 1 {
                for j in y - 1..=y + 1 {
                    for i in x - 1..=x + 1 {
                        let bucket = grid.bucket([i, j, k]);
                        close += bucket.iter().filter(|&&n| near(n as usize)).count();
                        grid.sample(bucket, id, |other| sampled += usize::from(near(other)));
                    }
                }
            }
        }
        (close, close - sampled)
    }

    #[test]
    #[ignore = "long CPU trial for the dated clearance and neighbour coverage record"]
    fn measure_clearance_and_neighbour_coverage() {
        println!("birds,wind,seconds,min_z_m,max_z_m,max_radius_m,close,missed");
        for (count, seconds, down) in [
            (2048, 240, false),
            (2048, 120, true),
            (8192, 35, false),
            (8193, 35, false),
            (MAX_BIRDS, 35, false),
        ] {
            let mut flock = Flock::new(count, 9801).unwrap();
            let mut low = f32::MAX;
            let mut high = f32::MIN;
            let mut radius_sq = 0_f32;
            let (mut close, mut missed) = (0, 0);
            for step in 0..seconds * HZ {
                let t = step as f32 / HZ as f32;
                let wind = if down {
                    [0., 0., -20.]
                } else {
                    [1.1 * (t * 0.17).sin(), 1.3 * (t * 0.23).cos(), 0.]
                };
                flock.step(wind);
                for b in flock.birds() {
                    let [x, y, z] = b.position;
                    low = low.min(z);
                    high = high.max(z);
                    radius_sq = radius_sq.max(x * x + y * y);
                }
                let span = if count > STAGGER_ABOVE { 3 } else { 1 };
                if step % HZ >= HZ - span {
                    let (total, hidden) = close_neighbours(&flock, step);
                    close += total;
                    missed += hidden;
                }
            }
            let wind = if down { "down" } else { "cross" };
            println!(
                "{count},{wind},{seconds},{low:.3},{high:.3},{:.3},{close},{missed}",
                radius_sq.sqrt()
            );
            assert!(low > 0.);
        }
    }

    #[test]
    fn a_collapsed_flock_has_bounded_work_and_finite_steering() {
        let mut flock = Flock::new(4096, 42).unwrap();
        flock.current.fill(bird(0., 0.));
        flock.step(CALM);
        assert_eq!(flock.peak_bucket(), 4096);
        assert_eq!(
            flock.grid.neighbours(flock.previous(), 0, SPACING).weight,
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
    fn opposing_streams_see_one_another_in_time_to_spread_their_wings() {
        // The birds close at 24 m/s. Waiting for the four-metre social
        // radius would leave only ten ticks for both to steer aside.
        let mut flock = Flock::rising(2, 9801).unwrap();
        flock.current[0] = bird(-5., 0.);
        flock.current[1] = bird(5., 0.);
        flock.current[1].velocity[0] = -CRUISE;
        flock.lanes.fill([0.; 3]);
        let mut gap = f32::MAX;
        for _ in 0..40 {
            flock.step(CALM);
            let [a, b] = flock.birds() else {
                unreachable!()
            };
            gap = gap.min(length(difference(a.position, b.position)));
        }
        assert!(flock.birds()[0].position[0] > flock.birds()[1].position[0]);
        assert!(gap > 1., "closest pass {gap:.3} m");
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
    fn a_slow_bird_turns_before_running_out_of_inlet() {
        // Small banks take the widest route. Follow both shores twice.
        for count in [1, 4] {
            let mut flock = Flock::rising(count, 9801).unwrap();
            for _ in 0..200 * HZ {
                flock.step(CALM);
                for b in flock.birds() {
                    let [x, y, _] = b.position;
                    assert!(
                        x.hypot(y) < INLET_RADIUS,
                        "passed the shore at tick {}",
                        flock.tick()
                    );
                }
            }
        }
    }

    #[test]
    fn later_crossings_vary_in_depth_and_timing() {
        let mut flock = Flock::rising(8, 9801).unwrap();
        let mut near = f32::MAX;
        let mut far = f32::MIN;
        let mut left = false;
        let mut arrivals = vec![];
        for second in 1..=600 {
            for _ in 0..HZ {
                flock.step(CALM);
            }
            let [x, y, _] = flock
                .birds()
                .iter()
                .fold(CALM, |sum, bird| add_scaled(sum, bird.position, 1. / 8.));
            near = near.min(y);
            far = far.max(y);
            if x < -30. {
                left = true;
            } else if left && x > 30. {
                arrivals.push(second);
                left = false;
            }
        }
        assert!(arrivals.len() >= 4, "{arrivals:?}");
        let times = arrivals.windows(2).map(|t| t[1] - t[0]);
        assert!(
            times.clone().max().unwrap() - times.min().unwrap() >= 12,
            "{arrivals:?}"
        );
        assert!(near < -50. && far > 50., "range {near} to {far} m");
    }

    #[test]
    fn the_bank_visits_open_water_and_returns_from_behind_the_cape() {
        // Track the birds themselves. The camera stays on shore and no other
        // flock or directed flight is needed to change their height or scale.
        let mut flock = Flock::rising(48, 9801).unwrap();
        let (mut low, mut east, mut quiet, mut longest) = (0, 0, 0, 0);
        for _ in 0..600 {
            for _ in 0..HZ {
                flock.step(CALM);
            }
            let mut below = 0;
            let mut across = 0;
            let mut out = 0;
            for bird in flock.birds() {
                let [x, y, z] = add_scaled(BANK_ORIGIN, bird.position, 1.);
                assert!(z > 2., "passed too low at {} ticks", flock.tick());
                let bearing = x / y;
                below += usize::from(z < 28. && bearing > -0.05);
                across += usize::from(bearing > 0.1);
                out += usize::from(bearing < -0.22 && z < 80.);
            }
            low += usize::from(below >= 12);
            east += usize::from(across >= 16);
            quiet = if out >= 36 { quiet + 1 } else { 0 };
            longest = longest.max(quiet);
        }
        assert!(low >= 12, "only {low} seconds of low flight");
        assert!(east >= 20, "only {east} seconds over the eastern reach");
        assert!(longest >= 12, "only {longest} seconds behind the point");
    }

    #[test]
    fn a_low_crossing_has_a_rising_edge_and_a_trailing_line_above_the_water() {
        // The same passage should show a low stream and separate flight
        // well above it for long enough to read the turn from shore.
        let mut flock = Flock::rising(256, 9801).unwrap();
        let mut sustained = 0;
        for _ in 0..120 * HZ {
            flock.step(CALM);
            let mut low = 0;
            let mut high = 0;
            for b in flock.birds() {
                assert!(b.position[2] > 2.);
                low += usize::from(b.position[2] < 23.);
                high += usize::from(b.position[2] > 47.);
            }
            if low >= 100 && high >= 35 {
                sustained += 1;
                if sustained == 3 * HZ {
                    return;
                }
            } else {
                sustained = 0;
            }
        }
        panic!("no sustained split above the water");
    }

    #[test]
    fn low_flight_keeps_clear_of_the_inlet_in_a_sustained_downdraft() {
        let mut flock = Flock::rising(32, 9801).unwrap();
        for _ in 0..120 * HZ {
            flock.step([0., 0., -MAX_SPEED]);
            for bird in flock.birds() {
                assert!(bird.position[2] > 2., "at tick {}: {bird:?}", flock.tick());
            }
        }
    }

    #[test]
    fn the_seed_can_start_a_crossing_from_either_shore() {
        let mut east = false;
        let mut west = false;
        for seed in 0..8 {
            let flock = Flock::rising(32, seed).unwrap();
            let (coast, course, _) = flock.feeding_ground(0.);
            assert_eq!(flock.previous(), flock.birds());
            for (bird, &lane) in flock.birds().iter().zip(&flock.lanes) {
                let error = difference(bird.position, add_scaled(coast, lane, 1.));
                assert!(length(error) < 1e-4);
                assert!(bird.velocity[0] * course[0] > 0.);
            }
            east |= course[0] > 0.;
            west |= course[0] < 0.;
        }
        assert!(east && west);
    }

    #[test]
    fn the_lane_velocity_follows_the_curving_route_on_both_shores() {
        for seed in [9801, 1] {
            let flock = Flock::rising(256, seed).unwrap();
            let sample = |t, across| {
                let (centre, course, turn) = flock.feeding_ground(t);
                let ([x, y, _], speed) = turn.unwrap().lane([across, 8., 1.], 0.7, course);
                (add_scaled(centre, [x, y, 0.], 1.), speed)
            };
            let dt = 0.02;
            for t in (0..1200).step_by(3) {
                let t = f64::from(t);
                for x in [-50., 0., 50.] {
                    let (_, speed) = sample(t, x);
                    let delta = difference(sample(t + dt, x).0, sample(t - dt, x).0);
                    let error = difference(speed, delta.map(|v| v / (2. * dt as f32)));
                    assert!(length(error) < 0.04, "at {t}s, lane {x}, error {error:?}");
                }
            }
        }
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
    fn rising_bank_keeps_nearby_lanes_from_collapsing() {
        let mut flock = Flock::rising(2, 42).unwrap();
        let left = bird(0., 0.);
        let right = bird(3., 0.);
        flock.current.copy_from_slice(&[left, right]);
        flock.previous.copy_from_slice(&[left, right]);
        flock.lanes.copy_from_slice(&[[0., 0., 0.], [3., 0., 0.]]);
        for _ in 0..30 {
            flock.step(CALM);
        }
        let gap = length(difference(
            flock.birds()[0].position,
            flock.birds()[1].position,
        ));
        assert!(gap > 2.9, "nearby lanes collapsed to {gap:.3} m");
    }

    #[test]
    fn rising_bank_starts_as_a_shallow_camera_facing_ribbon() {
        let flock = Flock::rising(1024, 9801).unwrap();
        let (low, high) = flock
            .birds()
            .iter()
            .map(|bird| bird.position[1])
            .fold((f32::INFINITY, f32::NEG_INFINITY), |(low, high), depth| {
                (low.min(depth), high.max(depth))
            });
        assert!(
            high - low < 40.,
            "rising bank depth spread is {:.1} m",
            high - low
        );
    }

    #[test]
    fn the_opening_leaves_room_to_spread_a_pair_of_wings() {
        let flock = Flock::rising(1024, 9801).unwrap();
        assert_eq!(flock.tick(), 0);
        assert_eq!(flock.previous(), flock.birds());
        for (id, bird) in flock.birds().iter().enumerate() {
            for other in &flock.birds()[..id] {
                let gap = length(difference(bird.position, other.position));
                assert!(gap >= 1., "opening gap of {gap:.3} m");
            }
        }
    }

    #[test]
    fn the_front_wheels_back_while_the_tail_is_still_flying_out() {
        let mut flock = Flock::rising(160, 9801).unwrap();
        // Follow the same two ends even when their paths cross.
        let mut ids: Vec<_> = (0..flock.birds().len()).collect();
        ids.sort_by(|&i, &j| flock.birds()[i].position[0].total_cmp(&flock.birds()[j].position[0]));
        let end = ids.len() / 5;
        let mut overlap = 0;
        let mut longest = 0;
        for _ in 0..30 * HZ {
            flock.step(CALM);
            let speed = |group: &[usize]| {
                group
                    .iter()
                    .map(|&i| flock.birds()[i].velocity[0])
                    .sum::<f32>()
                    / group.len() as f32
            };
            let front = speed(&ids[ids.len() - end..]);
            let tail = speed(&ids[..end]);
            if front < -2. && tail > 2. {
                overlap += 1;
                longest = longest.max(overlap);
            } else {
                overlap = 0;
            }
            if longest >= HZ && front < -4. && tail < -4. {
                return;
            }
        }
        panic!("no complete turn, opposing flight lasted {longest} ticks");
    }

    #[test]
    fn the_lanes_curve_in_towards_the_point_and_unwind_on_the_crossing() {
        let flock = Flock::rising(2048, 9801).unwrap();
        let bend = std::f64::consts::FRAC_PI_2 * f64::from(flock.orbit_scale) / 0.067;
        // At the point the tips have both curled back from the outside
        // edge. Between headlands they stretch out into a ribbon again.
        for (time, curved) in [(0., false), (bend, true), (2. * bend, false)] {
            let (_, course, turn) = flock.feeding_ground(time);
            let turn = turn.unwrap();
            let [a, b] = [-45., 45.].map(|x| turn.lane([x, 0., 0.], 0., course).0);
            let bow = length(add_scaled(a, b, 1.)) / 2.;
            if curved {
                assert!(bow > 8. && a[0] < 0. && b[0] < 0., "bow {bow} m");
            } else {
                assert!(bow < 0.1, "bow {bow} m");
            }
        }
    }

    #[test]
    fn faster_birds_range_higher_and_farther_out_in_the_same_lane() {
        // Launch one crow twice from the same point. Its pace should
        // spread the crest in depth and height, even in still air.
        let launch = |pace| {
            let mut flock = Flock::rising(1, 9801).unwrap();
            flock.current[0] = bird(0., 0.);
            flock.lanes[0] = [0.; 3];
            flock.gaits[0] = Gait { pace, leeway: 0. };
            for _ in 0..HZ {
                flock.step(CALM);
            }
            flock.birds()[0].position
        };
        let [_, depth, height] = difference(launch(0.7), launch(-0.7));
        assert!(depth > 0.35 && height > 0.35, "spread {depth}, {height}");
    }

    #[test]
    fn birds_with_the_same_velocity_keep_individual_wing_rhythms() {
        let mut flock = Flock::rising(64, 9801).unwrap();
        for b in &mut flock.current {
            b.velocity = [CRUISE, 0., 0.];
            b.wing_phase = 0.;
        }
        flock.step(CALM);
        let mut rates: Vec<_> = flock
            .birds()
            .iter()
            .map(|b| b.wing_phase / (DT * TAU))
            .collect();
        rates.sort_by(f32::total_cmp);
        assert!(rates[56] - rates[8] > 0.25, "cadences too close");
        assert!(rates[0] > 2. && rates[63] < 4.);
    }

    #[test]
    fn the_high_tail_sweeps_out_over_the_inlet_as_the_lift_dies() {
        // Once past the rising air, compare the bend with a straight
        // crossing at the same point and phase of the rolling wind.
        let fly = |side: f32, depth, height| {
            let turn = Turn {
                heading: [1. - side.abs(), side],
                yaw: 0.,
                tuck: 0.,
                tuck_rate: 0.,
                coast: [0., 0., ALTITUDE],
                low: 0.,
                side,
                outward: 0.,
            };
            let mut crow = bird(0., depth);
            crow.position[2] = ALTITUDE + height;
            crow.integrate(CALM, CALM, [0.; 2], Some(&turn), 0.)
                .velocity
        };
        for side in [-1., 1.] {
            let straight = fly(0., -32., 18.);
            let bend = fly(side, -32., 18.);
            assert!(bend[1] > straight[1] && bend[2] < straight[2]);
            assert_eq!(fly(side, -32., -8.), fly(0., -32., -8.));
            assert_eq!(fly(side, 12., 18.), fly(0., 12., 18.));
        }
    }

    #[test]
    fn the_small_high_stream_keeps_neighbours_in_sight_through_the_bend() {
        let mut flock = Flock::rising(256, 9801).unwrap();
        for second in 1..=19 {
            for _ in 0..HZ {
                flock.step(CALM);
            }
            if second < 16 {
                continue;
            }
            // Allow a loose fringe. At least three quarters of the upper
            // birds should have two others from their stream within sight.
            let high: Vec<_> = flock
                .birds()
                .iter()
                .filter(|b| b.position[2] > ALTITUDE + 6.)
                .collect();
            let together = high
                .iter()
                .filter(|bird| {
                    high.iter()
                        .filter(|other| length(difference(bird.position, other.position)) < SIGHT)
                        .nth(2) // including the observer
                        .is_some()
                })
                .count();
            assert!(high.len() >= flock.birds().len() / 4);
            assert!(
                4 * together >= 3 * high.len(),
                "at {second}s, {together} of {} high birds",
                high.len()
            );
        }
    }

    #[test]
    fn the_bank_opens_a_gap_in_the_lift_then_closes_it_again() {
        let mut flock = Flock::rising(256, 9801).unwrap();
        let count = flock.birds().len();
        let mut open = 0;
        // For a full second at least a quarter of the birds fly on each
        // side of a 12 m gap. Allow up to 5% to trail through the middle.
        for _ in 0..30 * HZ {
            flock.step(CALM);
            let birds = flock.birds();
            let high = birds
                .iter()
                .filter(|b| b.position[2] > ALTITUDE + 6.)
                .count();
            let low = birds
                .iter()
                .filter(|b| b.position[2] < ALTITUDE - 6.)
                .count();
            if high.min(low) >= count / 4 && count - high - low <= count / 20 {
                open += 1;
                if open == HZ {
                    break;
                }
            } else {
                open = 0;
            }
        }
        assert_eq!(open, HZ, "no sustained split in the lift");

        // Look for neighbours from the other stream, even if the two
        // groups have since traded heights.
        let upper: Vec<_> = flock
            .birds()
            .iter()
            .map(|b| b.position[2] > ALTITUDE)
            .collect();
        for _ in 0..20 * 4 {
            for _ in 0..HZ / 4 {
                flock.step(CALM);
            }
            let birds = flock.birds();
            let mixed = birds
                .iter()
                .enumerate()
                .filter(|&(i, a)| {
                    birds.iter().enumerate().any(|(j, b)| {
                        upper[i] != upper[j] && length(difference(a.position, b.position)) < SIGHT
                    })
                })
                .count();
            if mixed >= count / 4 {
                return;
            }
        }
        panic!("the two flights never rejoined");
    }

    #[test]
    fn a_climbing_crow_beats_faster_than_one_descending_at_the_same_speed() {
        let mut flock = Flock::rising(96, 9801).unwrap();
        let mut beats = [0.; 2];
        let mut samples = [0; 2];
        for _ in 0..12 * HZ {
            flock.step(CALM);
            for (a, b) in flock.previous().iter().zip(flock.birds()) {
                let phase = (b.wing_phase - a.wing_phase).rem_euclid(TAU);
                assert!(phase > 0. && phase < TAU * 6. * DT);
                if (10.0..12.0).contains(&length(a.velocity)) && a.velocity[2].abs() > 3. {
                    let group = usize::from(a.velocity[2] > 0.);
                    beats[group] += phase;
                    samples[group] += 1;
                }
            }
        }
        assert!(samples.iter().all(|&n| n > 100));
        let [down, up] = [0, 1].map(|i| beats[i] / samples[i] as f32);
        assert!(up > down * 1.2, "climbing {up}, descending {down}");
    }

    #[test]
    fn the_rising_flock_keeps_forward_flight_through_a_steep_bank() {
        let mut flock = Flock::rising(96, 9801).unwrap();
        for _ in 0..35 * HZ {
            flock.step(CALM);
            for (a, b) in flock.previous().iter().zip(flock.birds()) {
                let [x, y, z] = b.velocity;
                let horizontal = x.hypot(y);
                // A nearly vertical velocity lets the wings flip over in
                // a single step as the horizontal heading reverses.
                assert!(
                    horizontal >= MIN_SPEED - 1e-5,
                    "only {horizontal:.2} m/s across the inlet"
                );
                assert!(z.abs() < 1.7 * horizontal, "pitch exceeded 60 degrees");
                assert!(length(difference(b.velocity, a.velocity)) <= MAX_ACCELERATION * DT + 1e-5);
                assert!((MIN_SPEED - 1e-5..=MAX_SPEED + 1e-5).contains(&length(b.velocity)));
            }
        }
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

pub mod pause;
