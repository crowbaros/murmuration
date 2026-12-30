//! Persistent weather and world clock.
//!
//! Simulation time advances in fixed steps measured by a monotonic clock. It
//! stops while the clock is paused and never takes a step longer than
//! [`MAX_FRAME`] allows. Calendar time follows the wall clock and is what a sky
//! should read. Weather advances with simulation time while the world runs.
//! Across an absence (a resumed checkpoint, a suspend or a forward wall-clock
//! jump) it catches up in at most [`CATCH_UP_TICKS`] ticks of work. A backward
//! jump changes the calendar but never rewinds the weather.
//!
//! Weather channels are 16-bit fixed point and evolve with integer arithmetic
//! from counter-based noise. The same seed, checkpoint and sequence of clock
//! readings give the same weather on every machine, and a checkpoint
//! round-trips exactly. Nothing here renders.

use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use std::time::Duration;

/// Fixed simulation steps per simulated second.
pub const STEP_HZ: u64 = 120;
/// Simulation steps per weather tick (one simulated minute).
pub const TICK_STEPS: u32 = 60 * STEP_HZ as u32;
/// Weather ticks per front. Each front sets new targets the weather relaxes towards.
pub const FRONT_TICKS: u64 = 40;
/// The most weather ticks simulated for one absence (twelve hours).
pub const CATCH_UP_TICKS: u64 = 720;
/// The longest monotonic interval one frame can turn into simulation.
pub const MAX_FRAME: Duration = Duration::from_millis(250);
/// The most fixed steps one frame can take, whatever the speed.
pub const MAX_STEPS_PER_FRAME: u32 = 32;
/// Disagreement between the wall clock and the monotonic clock treated as a jump.
pub const JUMP_TOLERANCE_MS: i64 = 2_000;
/// The only checkpoint layout this build reads and writes.
pub const CHECKPOINT_VERSION: u8 = 1;
/// The largest encoded checkpoint accepted.
pub const CHECKPOINT_LIMIT: usize = 1024;

const MAX_SIMULATION_STEPS: u64 = 1 << 50;
const MAX_TICK: u64 = 1 << 48;
const MAX_CALENDAR_MS: i64 = 253_402_300_799_999;
const MAX_SPEED_PERMILLE: u32 = 4_000;
const STEP_UNITS: u128 = 1_000_000_000 * 1_000;
const FULL: i32 = u16::MAX as i32;

/// One weather state in 16-bit fixed point. `heading` wraps a full turn.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Weather {
    pub cover: u16,
    pub rain: u16,
    pub fog: u16,
    pub wind: u16,
    pub heading: u16,
    pub wetness: u16,
}

/// Weather for presentation, interpolated within the current tick.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct WeatherSample {
    pub cover: f32,
    pub rain: f32,
    pub fog: f32,
    pub wind: f32,
    /// Direction the wind blows towards, in radians from 0 to 2π.
    pub heading: f32,
    /// Ground and water still wet after rain. Decays slowly once rain stops.
    pub wetness: f32,
}

/// What a frame should simulate.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Frame {
    /// Fixed steps to take now, never more than [`MAX_STEPS_PER_FRAME`].
    pub steps: u32,
    /// Fraction of a step left over, for interpolating presentation.
    pub alpha: f32,
    /// The wall clock disagreed with the monotonic clock by more than the tolerance.
    pub jumped: bool,
    /// Weather work done for an absence during this frame.
    pub catch_up: Option<CatchUp>,
}

/// The extent of a weather catch-up.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CatchUp {
    /// Weather ticks the absence covered.
    pub ticks: u64,
    /// Weather ticks actually simulated.
    pub simulated: u64,
    /// The absence exceeded [`CATCH_UP_TICKS`], so the weather restarted from
    /// the seeded climate before the final ticks.
    pub rebased: bool,
}

/// Simulation and calendar time.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Clock {
    steps: u64,
    remainder: u128,
    calendar_ms: i64,
    speed_permille: u32,
    paused: bool,
}

struct Advance {
    steps: u32,
    weather_steps: u64,
    alpha: f32,
    jumped: bool,
    absence_ms: i64,
}

impl Clock {
    fn new(steps: u64, calendar_ms: i64) -> Self {
        Self {
            steps,
            remainder: 0,
            calendar_ms: clamp_calendar(calendar_ms),
            speed_permille: 1_000,
            paused: false,
        }
    }

    /// Simulated seconds since the world began.
    pub fn simulation_s(&self) -> f64 {
        self.steps as f64 / STEP_HZ as f64
    }

    pub fn simulation_steps(&self) -> u64 {
        self.steps
    }

    /// Unix milliseconds of the latest wall-clock reading, for the sky.
    pub fn calendar_ms(&self) -> i64 {
        self.calendar_ms
    }

    pub fn paused(&self) -> bool {
        self.paused
    }

    fn advance(&mut self, monotonic: Duration, calendar_ms: i64) -> Advance {
        let calendar_ms = clamp_calendar(calendar_ms);
        let monotonic_ms = i64::try_from(monotonic.as_millis()).unwrap_or(i64::MAX);
        let drift = calendar_ms.saturating_sub(self.calendar_ms.saturating_add(monotonic_ms));
        let jumped = drift.saturating_abs() > JUMP_TOLERANCE_MS;
        self.calendar_ms = calendar_ms;
        if self.paused {
            return Advance {
                steps: 0,
                weather_steps: 0,
                alpha: 0.,
                jumped,
                absence_ms: 0,
            };
        }
        let elapsed = monotonic.min(MAX_FRAME);
        let absence_ms = if jumped { drift.max(0) } else { 0 };
        let units = u128::from(STEP_HZ) * u128::from(self.speed_permille);
        let due = (self.remainder + elapsed.as_nanos() * units) / STEP_UNITS;
        let steps = due.min(u128::from(MAX_STEPS_PER_FRAME)) as u32;
        self.remainder += monotonic.as_nanos() * units;
        let weather_steps = u64::try_from(self.remainder / STEP_UNITS).unwrap_or(u64::MAX);
        self.remainder %= STEP_UNITS;
        self.steps = (self.steps + u64::from(steps)).min(MAX_SIMULATION_STEPS);
        Advance {
            steps,
            weather_steps,
            alpha: (self.remainder as f64 / STEP_UNITS as f64) as f32,
            jumped,
            absence_ms,
        }
    }
}

fn clamp_calendar(ms: i64) -> i64 {
    ms.clamp(0, MAX_CALENDAR_MS)
}

/// Seeded weather with its position in weather time.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct WeatherState {
    seed: u32,
    tick: u64,
    carry: u32,
    milli_step: u16,
    current: Weather,
    next: Weather,
}

impl WeatherState {
    fn new(seed: u32, tick: u64, carry: u32, current: Weather) -> Self {
        Self {
            seed,
            tick,
            carry,
            milli_step: 0,
            current,
            next: step(current, seed, tick),
        }
    }

    /// The seeded climate at a tick, with no history behind it.
    pub fn climate(seed: u32, tick: u64) -> Self {
        let tick = tick.min(MAX_TICK);
        Self::new(seed, tick, 0, climate(seed, tick))
    }

    pub fn tick(&self) -> u64 {
        self.tick
    }

    pub fn current(&self) -> Weather {
        self.current
    }

    pub fn sample(&self) -> WeatherSample {
        let f = self.carry as f32 / TICK_STEPS as f32;
        let (a, b) = (self.current, self.next);
        let lerp =
            |x: u16, y: u16| (f32::from(x) + (f32::from(y) - f32::from(x)) * f) / FULL as f32;
        let turn = f32::from(a.heading) + f32::from(b.heading.wrapping_sub(a.heading) as i16) * f;
        WeatherSample {
            cover: lerp(a.cover, b.cover),
            rain: lerp(a.rain, b.rain),
            fog: lerp(a.fog, b.fog),
            wind: lerp(a.wind, b.wind),
            heading: turn.rem_euclid(65_536.) / 65_536. * std::f32::consts::TAU,
            wetness: lerp(a.wetness, b.wetness),
        }
    }

    /// Advance by simulation steps.
    pub fn advance_steps(&mut self, steps: u64) -> CatchUp {
        let total = u64::from(self.carry).saturating_add(steps);
        self.carry = (total % u64::from(TICK_STEPS)) as u32;
        self.advance_ticks(total / u64::from(TICK_STEPS))
    }

    /// Advance across an absence measured in calendar milliseconds.
    pub fn catch_up_ms(&mut self, ms: i64) -> CatchUp {
        self.advance_with_absence(0, ms)
    }

    fn advance_with_absence(&mut self, steps: u64, ms: i64) -> CatchUp {
        let units = ms.max(0) as u128 * u128::from(STEP_HZ) + u128::from(self.milli_step);
        self.milli_step = (units % 1_000) as u16;
        self.advance_steps(steps.saturating_add((units / 1_000) as u64))
    }

    fn advance_ticks(&mut self, ticks: u64) -> CatchUp {
        let target = self.tick.saturating_add(ticks).min(MAX_TICK);
        let ticks = target - self.tick;
        let rebased = ticks > CATCH_UP_TICKS;
        let (mut tick, mut weather) = if rebased {
            let start = target - CATCH_UP_TICKS;
            (start, climate(self.seed, start))
        } else {
            (self.tick, self.current)
        };
        let simulated = target - tick;
        if simulated > 0 {
            while tick < target {
                weather = step(weather, self.seed, tick);
                tick += 1;
            }
            self.current = weather;
            self.next = step(weather, self.seed, target);
        }
        self.tick = target;
        CatchUp {
            ticks,
            simulated,
            rebased,
        }
    }
}

/// World time and weather that persist between sessions.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct WorldState {
    world: String,
    content: String,
    clock: Clock,
    weather: WeatherState,
}

impl WorldState {
    /// A new world starting from the seeded climate at weather tick zero.
    pub fn new(world: &str, content: &str, seed: u32, calendar_ms: i64) -> Result<Self> {
        check_identifier("world", world)?;
        check_identifier("content", content)?;
        Ok(Self {
            world: world.into(),
            content: content.into(),
            clock: Clock::new(0, calendar_ms),
            weather: WeatherState::climate(seed, 0),
        })
    }

    /// Restore a checkpoint and catch the weather up with the calendar.
    /// The simulation clock resumes where it stopped.
    pub fn resume(
        checkpoint: &Checkpoint,
        world: &str,
        content: &str,
        calendar_ms: i64,
    ) -> Result<(Self, CatchUp)> {
        checkpoint.validate()?;
        ensure!(
            checkpoint.world == world,
            "checkpoint belongs to another world"
        );
        ensure!(
            checkpoint.content == content,
            "checkpoint requires another content version"
        );
        let anchors = &checkpoint.clock;
        let mut state = Self {
            world: world.into(),
            content: content.into(),
            clock: Clock::new(anchors.simulation_steps, anchors.calendar_ms),
            weather: WeatherState::new(
                checkpoint.seed,
                anchors.weather_tick,
                anchors.weather_carry,
                checkpoint.weather,
            ),
        };
        state.weather.milli_step = anchors.milli_step;
        state.clock.remainder = u128::from(anchors.remainder);
        let absence = clamp_calendar(calendar_ms).saturating_sub(anchors.calendar_ms);
        let catch_up = state.weather.catch_up_ms(absence);
        state.clock.calendar_ms = clamp_calendar(calendar_ms);
        Ok((state, catch_up))
    }

    /// Advance by a monotonic interval and observe the wall clock.
    pub fn frame(&mut self, monotonic: Duration, calendar_ms: i64) -> Frame {
        let advance = self.clock.advance(monotonic, calendar_ms);
        let work = self
            .weather
            .advance_with_absence(advance.weather_steps, advance.absence_ms);
        let catch_up = (advance.absence_ms > 0
            || (!self.clock.paused && monotonic.as_millis() > JUMP_TOLERANCE_MS as u128))
            .then_some(work);
        Frame {
            steps: advance.steps,
            alpha: advance.alpha,
            jumped: advance.jumped,
            catch_up,
        }
    }

    /// Hold or release simulation and weather. Releasing never produces a burst of steps.
    pub fn set_paused(&mut self, paused: bool) {
        self.clock.paused = paused;
    }

    /// Simulation speed in thousandths, from 1 to 4000. A gentle view uses 480.
    pub fn set_speed_permille(&mut self, speed: u32) -> Result<()> {
        ensure!(
            (1..=MAX_SPEED_PERMILLE).contains(&speed),
            "speed must be 1–{MAX_SPEED_PERMILLE} thousandths"
        );
        self.clock.speed_permille = speed;
        Ok(())
    }

    pub fn clock(&self) -> &Clock {
        &self.clock
    }

    pub fn weather(&self) -> &WeatherState {
        &self.weather
    }

    pub fn seed(&self) -> u32 {
        self.weather.seed
    }

    pub fn checkpoint(&self) -> Checkpoint {
        Checkpoint {
            version: CHECKPOINT_VERSION,
            world: self.world.clone(),
            content: self.content.clone(),
            seed: self.weather.seed,
            weather: self.weather.current,
            clock: Anchors {
                simulation_steps: self.clock.steps,
                calendar_ms: self.clock.calendar_ms,
                weather_tick: self.weather.tick,
                weather_carry: self.weather.carry,
                milli_step: self.weather.milli_step,
                remainder: self.clock.remainder as u64,
            },
        }
    }
}

/// A compact record of persistent world state.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Checkpoint {
    pub version: u8,
    pub world: String,
    pub content: String,
    pub seed: u32,
    pub weather: Weather,
    pub clock: Anchors,
}

/// Where simulation, calendar and weather time stood at a checkpoint.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Anchors {
    pub simulation_steps: u64,
    pub calendar_ms: i64,
    pub weather_tick: u64,
    pub weather_carry: u32,
    pub milli_step: u16,
    pub remainder: u64,
}

impl Checkpoint {
    pub fn encode(&self) -> Result<Vec<u8>> {
        self.validate()?;
        let bytes = serde_json::to_vec(self)?;
        ensure!(bytes.len() <= CHECKPOINT_LIMIT, "checkpoint is too large");
        Ok(bytes)
    }

    pub fn decode(bytes: &[u8]) -> Result<Self> {
        ensure!(
            bytes.len() <= CHECKPOINT_LIMIT,
            "checkpoint exceeds {CHECKPOINT_LIMIT} bytes"
        );
        let checkpoint: Self = serde_json::from_slice(bytes).context("reading world checkpoint")?;
        checkpoint.validate()?;
        Ok(checkpoint)
    }

    pub fn validate(&self) -> Result<()> {
        ensure!(
            self.version == CHECKPOINT_VERSION,
            "unknown world checkpoint version"
        );
        check_identifier("world", &self.world)?;
        check_identifier("content", &self.content)?;
        let anchors = &self.clock;
        ensure!(
            anchors.simulation_steps <= MAX_SIMULATION_STEPS,
            "simulation time is outside the supported range"
        );
        ensure!(
            (0..=MAX_CALENDAR_MS).contains(&anchors.calendar_ms),
            "calendar time is outside the supported range"
        );
        ensure!(
            anchors.weather_tick <= MAX_TICK,
            "weather time is outside the supported range"
        );
        ensure!(
            anchors.weather_carry < TICK_STEPS
                && anchors.milli_step < 1_000
                && u128::from(anchors.remainder) < STEP_UNITS,
            "weather carry exceeds one tick"
        );
        Ok(())
    }
}

fn check_identifier(field: &str, value: &str) -> Result<()> {
    ensure!(
        (1..=128).contains(&value.len())
            && value
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || b"._:+-".contains(&b)),
        "invalid {field} identifier"
    );
    Ok(())
}

fn mix(mut z: u64) -> u64 {
    z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    z ^ (z >> 31)
}

fn hash(seed: u32, lane: u64, index: u64) -> u64 {
    let key = mix(u64::from(seed).wrapping_mul(0xd1b5_4a32_d192_ed03) ^ lane);
    mix(key ^ index.wrapping_mul(0x9e37_79b9_7f4a_7c15))
}

fn bits(h: u64, field: u32) -> i32 {
    ((h >> (16 * field)) & 0xffff) as i32
}

/// A 16-bit field of a hash scaled to `0..range`.
fn span(h: u64, field: u32, range: i32) -> i32 {
    ((i64::from(bits(h, field)) * i64::from(range)) >> 16) as i32
}

/// Targets set by the front governing a tick.
fn front(seed: u32, tick: u64) -> Weather {
    let h = hash(seed, 1, tick / FRONT_TICKS);
    let g = hash(seed, 2, tick / FRONT_TICKS);
    let stormy = bits(h, 1) < 12_000;
    let mut cover = 9_000 + span(h, 0, 52_000);
    let rain = if stormy {
        cover = cover.max(52_000);
        30_000 + span(h, 2, 35_000)
    } else {
        (cover - 45_000).max(0) / 3
    };
    let prevailing = bits(hash(seed, 3, 0), 0);
    Weather {
        cover: cover as u16,
        rain: rain.min(FULL) as u16,
        fog: (4_000 + span(h, 3, 20_000)) as u16,
        wind: (8_000 + span(g, 0, 30_000) + rain / 2).min(FULL) as u16,
        heading: (prevailing + (bits(g, 1) - 32_768) / 3) as u16,
        wetness: rain.min(FULL) as u16,
    }
}

fn climate(seed: u32, tick: u64) -> Weather {
    let mut weather = front(seed, tick);
    weather.fog = (i32::from(weather.fog) + i32::from(weather.wetness) / 3).min(FULL) as u16;
    weather
}

/// Weather one tick later.
fn step(weather: Weather, seed: u32, tick: u64) -> Weather {
    let target = front(seed, tick);
    let noise = hash(seed, 4, tick);
    let jitter = |field: u32, scale: i32| ((bits(noise, field) & 0x3ff) - 512) * scale;
    let relax = |x: u16, t: u16, rate: i32, n: i32| {
        let x = i32::from(x);
        (x + (i32::from(t) - x) / rate + n).clamp(0, FULL) as u16
    };
    let rain_noise = if target.rain > 0 { jitter(1, 2) } else { 0 };
    let rain = relax(weather.rain, target.rain, 6, rain_noise);
    let wet = i32::from(weather.wetness);
    let wetness = if rain >= weather.wetness {
        wet + (i32::from(rain) - wet) / 4
    } else {
        wet - ((wet - i32::from(rain)) / 96).max(1)
    } as u16;
    let fog_target = (i32::from(target.fog) + i32::from(wetness) / 3).min(FULL) as u16;
    let turn = i32::from(target.heading.wrapping_sub(weather.heading) as i16);
    Weather {
        cover: relax(weather.cover, target.cover, 12, jitter(0, 1)),
        rain,
        fog: relax(weather.fog, fog_target, 20, jitter(2, 1)),
        wind: relax(weather.wind, target.wind, 8, jitter(3, 2)),
        heading: (i32::from(weather.heading) + turn / 16 + jitter(1, 1) / 4) as u16,
        wetness,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DAY_MS: i64 = 86_400_000;
    const START_MS: i64 = 1_798_761_600_000;
    const FRAME: Duration = Duration::from_nanos(16_666_667);

    fn world(seed: u32) -> WorldState {
        WorldState::new("fjord", "fjord-pack-1", seed, START_MS).unwrap()
    }

    fn run(state: &mut WorldState, frames: u32, calendar_ms: &mut i64) {
        for i in 0..frames {
            *calendar_ms += 16 + i64::from(i % 3 == 0);
            state.frame(FRAME, *calendar_ms);
        }
    }

    fn stepped(seed: u32, from: Weather, start: u64, ticks: u64) -> Weather {
        (start..start + ticks).fold(from, |w, t| step(w, seed, t))
    }

    #[test]
    fn out_of_range_calendar_readings_are_clamped_before_catch_up() {
        let mut bounded = world(19);
        let mut extreme = bounded.clone();
        bounded.frame(FRAME, MAX_CALENDAR_MS);
        extreme.frame(FRAME, i64::MAX);
        assert_eq!(bounded, extreme);
    }

    #[test]
    fn extreme_public_tick_is_bounded() {
        let mut state = WeatherState::climate(0, u64::MAX);
        assert_eq!(state.advance_steps(u64::MAX).ticks, 0);
        assert_eq!(state.tick(), MAX_TICK);
    }

    #[test]
    fn split_short_absences_preserve_fractional_steps() {
        let mut whole = WeatherState::climate(17, 0);
        let mut split = whole.clone();
        whole.catch_up_ms(1_000);
        for _ in 0..1_000 {
            split.catch_up_ms(1);
        }
        assert_eq!(whole, split);
    }

    #[test]
    fn same_seed_and_readings_give_the_same_world() {
        let (mut a, mut b) = (world(9801), world(9801));
        let (mut ta, mut tb) = (START_MS, START_MS);
        run(&mut a, 30_000, &mut ta);
        run(&mut b, 30_000, &mut tb);
        assert_eq!(a, b);
        assert!(a.weather().tick() >= 8, "weather advanced with the clock");

        let mut c = world(9802);
        let mut tc = START_MS;
        run(&mut c, 30_000, &mut tc);
        assert_eq!(a.clock(), c.clock());
        assert_ne!(a.weather().current(), c.weather().current());
    }

    #[test]
    fn weather_does_not_depend_on_how_time_is_divided() {
        let seed = 77;
        let mut frames = WeatherState::climate(seed, 0);
        for _ in 0..TICK_STEPS * 30 / 2 {
            frames.advance_steps(2);
        }
        let mut chunk = WeatherState::climate(seed, 0);
        chunk.advance_steps(u64::from(TICK_STEPS) * 30);
        let mut absence = WeatherState::climate(seed, 0);
        absence.catch_up_ms(30 * 60_000);
        assert_eq!(frames, chunk);
        assert_eq!(frames, absence);
        assert_eq!(frames.tick(), 30);
    }

    #[test]
    fn long_absences_do_bounded_work() {
        let mut state = WeatherState::climate(5, 0);
        let catch_up = state.catch_up_ms(10 * 365 * DAY_MS);
        assert!(catch_up.rebased);
        assert_eq!(catch_up.simulated, CATCH_UP_TICKS);
        assert_eq!(catch_up.ticks, 10 * 365 * 24 * 60);
        let start = catch_up.ticks - CATCH_UP_TICKS;
        assert_eq!(
            state.current(),
            stepped(5, climate(5, start), start, CATCH_UP_TICKS)
        );

        let mut short = WeatherState::climate(5, 0);
        let catch_up = short.catch_up_ms(3 * 3_600_000);
        assert_eq!(
            catch_up,
            CatchUp {
                ticks: 180,
                simulated: 180,
                rebased: false
            }
        );
        assert_eq!(short.current(), stepped(5, climate(5, 0), 0, 180));
    }

    #[test]
    fn bounded_catch_up_matches_a_full_simulation() {
        let extremes = [
            Weather {
                cover: 0,
                rain: 0,
                fog: 0,
                wind: 0,
                heading: 0,
                wetness: 0,
            },
            Weather {
                cover: u16::MAX,
                rain: u16::MAX,
                fog: u16::MAX,
                wind: u16::MAX,
                heading: 32_768,
                wetness: u16::MAX,
            },
        ];
        for seed in [1, 9801, 40_000, u32::MAX] {
            for from in extremes {
                let ticks = 4_000;
                let full = stepped(seed, from, 0, ticks);
                let mut bounded = WeatherState::new(seed, 0, 0, from);
                bounded.advance_ticks(ticks);
                // Shared noise lets the two trajectories coalesce exactly.
                assert_eq!(full, bounded.current(), "seed {seed}");
            }
        }
    }

    #[test]
    fn storms_leave_wet_aftermath() {
        let seed = 9801;
        let mut weather = climate(seed, 0);
        let mut aftermath = false;
        let mut peak = 0;
        for tick in 0..20_000 {
            weather = step(weather, seed, tick);
            peak = peak.max(weather.rain);
            aftermath |= weather.rain < 2_000 && weather.wetness > 20_000;
        }
        assert!(peak > 30_000, "a storm occurs");
        assert!(aftermath, "wetness outlasts the rain");
    }

    #[test]
    fn wall_clock_jumps_change_the_sky_not_the_physics() {
        let mut state = world(9801);
        let mut now = START_MS;
        run(&mut state, 600, &mut now);
        let steps = state.clock().simulation_steps();
        let tick = state.weather().tick();

        now += 6 * 3_600_000 + 16;
        let frame = state.frame(FRAME, now);
        assert!(frame.jumped);
        assert!(frame.steps <= 2);
        assert_eq!(
            state.clock().simulation_steps(),
            steps + u64::from(frame.steps)
        );
        assert_eq!(state.clock().calendar_ms(), now);
        assert_eq!(frame.catch_up.unwrap().ticks, 360);
        assert!((tick + 360..=tick + 361).contains(&state.weather().tick()));

        let weather = state.weather().clone();
        now -= DAY_MS;
        let frame = state.frame(FRAME, now);
        assert!(frame.jumped);
        assert!(frame.steps <= 2 && frame.catch_up.is_none());
        assert_eq!(state.clock().calendar_ms(), now);
        assert!((weather.tick()..=weather.tick() + 1).contains(&state.weather().tick()));

        let steps = state.clock().simulation_steps();
        now += 300_000;
        let frame = state.frame(Duration::from_secs(300), now);
        assert!(!frame.jumped);
        assert!((30..=31).contains(&frame.steps), "{}", frame.steps);
        assert_eq!(
            state.clock().simulation_steps(),
            steps + u64::from(frame.steps)
        );
        assert!((4..=5).contains(&frame.catch_up.unwrap().ticks));

        state.set_speed_permille(MAX_SPEED_PERMILLE).unwrap();
        now += 1_000;
        let frame = state.frame(Duration::from_secs(1), now);
        assert_eq!(frame.steps, MAX_STEPS_PER_FRAME);
        assert!(frame.catch_up.is_none());
    }

    #[test]
    fn slow_presentation_never_slows_the_front_or_bursts_physics() {
        for speed in [480, 1000, 4000] {
            let mut fast = world(22);
            let mut slow = fast.clone();
            fast.set_speed_permille(speed).unwrap();
            slow.set_speed_permille(speed).unwrap();
            for second in 0..120 {
                let start = START_MS + second * 1000;
                for frame in 1..=50 {
                    fast.frame(Duration::from_millis(20), start + frame * 20);
                }
                let frame = slow.frame(Duration::from_secs(1), start + 1000);
                assert!(frame.steps <= MAX_STEPS_PER_FRAME);
            }
            assert_eq!(fast.weather(), slow.weather());
            let mut stalled = world(22);
            stalled.set_speed_permille(speed).unwrap();
            for i in 1..=40 {
                let frame = stalled.frame(Duration::from_secs(3), START_MS + i * 3_000);
                assert!(frame.steps <= MAX_STEPS_PER_FRAME);
            }
            assert_eq!(fast.weather(), stalled.weather());
        }
    }

    #[test]
    fn small_disagreements_are_not_jumps() {
        let mut state = world(3);
        let frame = state.frame(Duration::from_millis(16), START_MS + 16 + JUMP_TOLERANCE_MS);
        assert!(!frame.jumped && frame.catch_up.is_none());
        assert_eq!(frame.steps, 1);
    }

    #[test]
    fn a_paused_clock_holds_and_resumes_without_a_burst() {
        let mut state = world(11);
        let mut now = START_MS;
        run(&mut state, 100, &mut now);
        state.set_paused(true);
        let held = (state.clock().simulation_steps(), state.weather().clone());
        for _ in 0..1_000 {
            now += 250;
            let frame = state.frame(Duration::from_millis(250), now);
            assert_eq!(frame.steps, 0);
        }
        assert_eq!(
            held,
            (state.clock().simulation_steps(), state.weather().clone())
        );
        state.set_paused(false);
        now += 16;
        assert!(state.frame(Duration::from_millis(16), now).steps <= 2);
        assert!(state.set_speed_permille(0).is_err());
    }

    #[test]
    fn checkpoints_round_trip_and_continue_identically() {
        let mut state = world(9801);
        let mut now = START_MS;
        run(&mut state, 50_000, &mut now);
        let checkpoint = state.checkpoint();
        let bytes = checkpoint.encode().unwrap();
        assert!(bytes.len() < 384, "{} bytes", bytes.len());
        let decoded = Checkpoint::decode(&bytes).unwrap();
        assert_eq!(decoded, checkpoint);
        assert_eq!(decoded.encode().unwrap(), bytes);

        let (mut resumed, catch_up) =
            WorldState::resume(&decoded, "fjord", "fjord-pack-1", now).unwrap();
        assert_eq!(catch_up.ticks, 0);
        assert_eq!(resumed.checkpoint(), checkpoint);
        assert_eq!(resumed.weather(), state.weather());
        assert_eq!(resumed.clock(), state.clock());
        let span = u64::from(TICK_STEPS) * 90 + 17;
        state.weather.advance_steps(span);
        resumed.weather.advance_steps(span);
        assert_eq!(resumed.weather(), state.weather());
    }

    #[test]
    fn resuming_catches_up_forward_only() {
        let mut state = world(21);
        let mut now = START_MS;
        run(&mut state, 1_000, &mut now);
        let checkpoint = state.checkpoint();

        let (later, catch_up) =
            WorldState::resume(&checkpoint, "fjord", "fjord-pack-1", now + 2 * DAY_MS).unwrap();
        assert!(catch_up.rebased && catch_up.simulated == CATCH_UP_TICKS);
        assert_eq!(later.weather().tick(), state.weather().tick() + 2 * 24 * 60);
        assert_eq!(
            later.clock().simulation_steps(),
            state.clock().simulation_steps()
        );
        assert_eq!(later.clock().calendar_ms(), now + 2 * DAY_MS);

        let (earlier, catch_up) =
            WorldState::resume(&checkpoint, "fjord", "fjord-pack-1", now - DAY_MS).unwrap();
        assert_eq!(catch_up.ticks, 0);
        assert_eq!(earlier.weather(), state.weather());
        assert_eq!(earlier.clock().calendar_ms(), now - DAY_MS);
    }

    #[test]
    fn invalid_checkpoints_are_rejected() {
        let good = world(4).checkpoint();
        let reject = |edit: &dyn Fn(&mut Checkpoint)| {
            let mut c = good.clone();
            edit(&mut c);
            assert!(c.encode().is_err());
            let bytes = serde_json::to_vec(&c).unwrap();
            assert!(Checkpoint::decode(&bytes).is_err(), "{c:?}");
        };
        reject(&|c| c.version = 2);
        reject(&|c| c.world = String::new());
        reject(&|c| c.content = "../pack".into());
        reject(&|c| c.content = "x".repeat(129));
        reject(&|c| c.clock.weather_carry = TICK_STEPS);
        reject(&|c| c.clock.remainder = STEP_UNITS as u64);
        reject(&|c| c.clock.milli_step = 1_000);
        reject(&|c| c.clock.weather_tick = MAX_TICK + 1);
        reject(&|c| c.clock.simulation_steps = MAX_SIMULATION_STEPS + 1);
        reject(&|c| c.clock.calendar_ms = -1);
        reject(&|c| c.clock.calendar_ms = MAX_CALENDAR_MS + 1);

        let text = String::from_utf8(good.encode().unwrap()).unwrap();
        for bad in [
            text.replacen("{", "{\"extra\":1,", 1),
            text.replacen("\"cover\"", "\"extra\":1,\"cover\"", 1),
            text.replacen("\"cover\":", "\"cover\":-", 1),
            text.replacen("\"seed\":4", "\"seed\":99999999999", 1),
            text.clone() + "x",
            text.replacen(",\"seed\":4", "", 1),
            " ".repeat(CHECKPOINT_LIMIT + 1),
        ] {
            assert!(Checkpoint::decode(bad.as_bytes()).is_err(), "{bad}");
        }
        assert!(Checkpoint::decode(text.as_bytes()).is_ok());

        assert!(WorldState::resume(&good, "coast", "fjord-pack-1", START_MS).is_err());
        assert!(WorldState::resume(&good, "fjord", "fjord-pack-2", START_MS).is_err());
        assert!(WorldState::new("fjord", "pack/1", 4, START_MS).is_err());
    }

    #[test]
    fn samples_interpolate_within_a_tick_and_wrap_heading() {
        let a = Weather {
            cover: 0,
            rain: 0,
            fog: 0,
            wind: 0,
            heading: 65_000,
            wetness: 0,
        };
        let b = Weather {
            cover: u16::MAX,
            heading: 500,
            ..a
        };
        let state = WeatherState {
            milli_step: 0,
            seed: 0,
            tick: 0,
            carry: TICK_STEPS / 2,
            current: a,
            next: b,
        };
        let sample = state.sample();
        assert!((sample.cover - 0.5).abs() < 1e-4);
        let expected = 65_518. / 65_536. * std::f32::consts::TAU;
        assert!(
            (sample.heading - expected).abs() < 1e-4,
            "{}",
            sample.heading
        );
    }
}
