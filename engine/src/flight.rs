mod rewind;
mod steps;

use crate::{
    frame::{Plan, View},
    mark::SnapshotMark,
    options::{Options, Task, Weather, epoch},
    speed::Speed,
    world::{Scene, Schedule, Shot, World},
};
use anyhow::Result;
use std::time::{Duration, Instant};

pub struct Flight {
    pub shot: Shot,
    pub detail: crate::quality::Detail,
    schedule: Schedule,
    speed: Speed,
    speed_limit: Speed,
    calendar: bool,
    cycle: Option<World>,
    soft_light: bool,
    landscape: Option<crate::landscape::Landscape>,
    framing: Option<crate::framing::Framing>,
    pub crop: crate::crop::Crop,
    bank: Option<crate::live::Bank>,
    /// Elapsed time and fixed steps for the most recent steering exposure.
    pub steering_timing: Option<(Duration, u64)>,
    arrival: Option<crate::world::Arrival>,
    steps: Option<steps::Steps>,
    rewind: Option<rewind::Rewind>,
    mark_origin: Option<f64>,
    start: Instant,
    pub paused: bool,
    pub weather: Option<fjord::weather::WeatherSample>,
}

impl Flight {
    pub fn new(options: &Options, world: &World, limit: u32) -> Result<Self> {
        Self::visit(options, world, limit, None)
    }

    pub fn visit(
        options: &Options,
        world: &World,
        limit: u32,
        air: Option<fjord::weather::WeatherSample>,
    ) -> Result<Self> {
        Self::with_clock(options, world, limit, air, epoch)
    }

    fn with_clock(
        options: &Options,
        world: &World,
        limit: u32,
        saved: Option<fjord::weather::WeatherSample>,
        clock: impl FnOnce() -> f64,
    ) -> Result<Self> {
        let schedule = world.schedule()?;
        let mut flock_seed = options.seed;
        let calendar = options.sky.is_some();
        let moment = if let Some(cue) = &options.cue {
            options.moment.unwrap_or(schedule.cue_moment(cue)?)
        } else if let Some(moment) = options.moment {
            moment
        } else if calendar {
            clock()
        } else if options.task == Task::Watch {
            let now = clock();
            if options.desktop_v1 {
                // Choose the bank once per visit. A restart in the same calendar
                // minute keeps its course, even if the new visit is gentler.
                // Leave the sky, other flights and weather checkpoint on their seed.
                let minute = (now / 60.).floor() as i64;
                flock_seed = flock_seed.wrapping_add(minute as u32);
            }
            automatic_clock(now, options.gentle)
        } else {
            691.
        };
        let cycle = options
            .weather_minute
            .map(|minute| fjord::cycle::Cycle::new(options.seed, minute, moment));
        if options.flock > 0
            && let Some(front) = saved.or_else(|| cycle.as_ref().map(|cycle| cycle.at(moment)))
        {
            flock_seed = fjord::cycle::departure(flock_seed, front)?;
        }
        let [width, height] = options.layout()?.size;
        let shot = Shot {
            width,
            height,
            moment,
            time: options.replay_time.unwrap_or(moment) + options.at,
            cue: options.allowed_cue(),
            seed: options.seed,
            locked: options.locked,
            natural: options.natural,
            exclude: options.exclude.clone(),
            reduced: options.gentle,
            dim: options.dim,
            wall: None,
            portrait_area: options.portrait_area,
            limit,
        };
        let arrival = if options.idle
            && options.flock > 0
            && options.replay.is_none()
            && options.cue.is_none()
            && !calendar
            && !shot.locked
            && !shot.reduced
        {
            world.arrival(&shot)?
        } else {
            None
        };
        let mut flight = Self {
            arrival,
            steps: None,
            rewind: options.hold_shot.then(rewind::Rewind::default),
            mark_origin: options.snapshot_mark.then_some(options.at),
            detail: options.detail,
            shot,
            schedule,
            speed: options.speed,
            speed_limit: options.speed,
            calendar,
            cycle: cycle.map(|cycle| world.for_cycle(cycle)),
            soft_light: options.soft_light,
            landscape: options.season.map(|season| {
                crate::landscape::Landscape::new(season, world.southern_sky(), moment)
            }),
            framing: options.framing,
            crop: crate::crop::Crop::default(),
            bank: crate::live::Bank::new(options.flock, flock_seed, options.task == Task::Watch)?,
            steering_timing: options.diagnostics.as_ref().map(|_| Default::default()),
            start: Instant::now(),
            paused: options.paused,
            weather: match options.weather {
                Some(Weather::Steady(front)) => Some(front.sample()),
                Some(Weather::Changing | Weather::Cycle) => None,
                None => saved,
            },
        };
        if options.from_launch && (options.at > 0. || options.hold_shot)
            || options.snapshot_mark && flight.bank.is_some()
        {
            // Start a replayable bank on the opening, before the first
            // Wayland callback can shift its wind samples.
            flight.approach(world, options)?;
        }
        if options.snapshot_mark && !flight.paused {
            flight.play_marked(world)?;
        }
        Ok(flight)
    }

    pub fn elapsed(&self) -> f64 {
        self.elapsed_at(Instant::now(), false)
    }

    fn elapsed_at(&self, now: Instant, pausing: bool) -> f64 {
        if self.paused {
            return 0.;
        }
        let elapsed = (now - self.start).as_secs_f64();
        match &self.rewind {
            Some(history) => {
                history.playback(elapsed, self.shot.time, self.speed().rate(), pausing)
            }
            None => elapsed,
        }
    }

    pub fn speed(&self) -> Speed {
        self.speed.for_view(self.shot.reduced)
    }

    pub fn time(&self, elapsed: f64) -> f64 {
        self.shot.time + self.speed().rate() * elapsed
    }

    fn frame(&self, [width, height]: [u32; 2], time: f64) -> Shot {
        let wall = if self.shot.locked || self.shot.reduced {
            self.framing.and_then(|f| f.wall([width, height]))
        } else {
            None
        };
        Shot {
            width,
            height,
            wall,
            time,
            ..self.shot.clone()
        }
    }

    pub fn picture(&self, size: [u32; 2], elapsed: f64) -> Shot {
        let mut picture = self.frame(size, self.time(elapsed));
        picture.wall = self.crop.wall(size, picture.wall);
        picture
    }

    pub fn snapshot_mark(&self) -> Option<SnapshotMark> {
        if !self.paused {
            return None;
        }
        let mark = self.stepped_mark()?;
        mark.check(self.shot.moment, self.calendar).ok()?;
        let fixed = self.shot.locked || self.shot.reduced;
        let framing = if self.crop == crate::crop::Crop::default() {
            self.framing.filter(|_| fixed)
        } else if fixed && self.framing.is_none() {
            Some(self.crop.framing()?)
        } else {
            // A moving crop or a second zoom inside an existing frame
            // cannot be reproduced by a single fixed camera.
            return None;
        };
        Some(SnapshotMark {
            mark,
            fixed,
            framing,
            dim: self.shot.dim,
            speed: self.speed,
        })
    }

    pub fn capture(&self, options: &Options, frame: u32, tap: u32) -> Shot {
        self.exposure(options, frame, options.exposure_offset(tap))
    }

    fn exposure(&self, options: &Options, frame: u32, offset: f64) -> Shot {
        // A live trace already includes the pace of the flight. Apply speed
        // only to elapsed recording time, never twice to a world offset.
        let time = if !options.sample_at.is_empty() {
            self.shot.time + options.sample_at[frame as usize]
        } else {
            let (origin, start) = if options.from_launch {
                (options.replay_time.unwrap_or(self.shot.moment), options.at)
            } else {
                (self.shot.time, 0.)
            };
            // A mark uses 1/6000 s units. Subdivide each by the frame
            // rate so every playback speed adds a whole number of ticks.
            // Divide once before adding the inlet clock, as at launch.
            let speed = self.speed();
            let ticks = f64::from(crate::mark::TICKS);
            let hz = ticks * f64::from(options.fps);
            let advance = f64::from(frame) * (ticks / 1000.) * f64::from(speed.permille());
            let first = (start * hz).round();
            let elapsed = if first / hz == start {
                (first + advance) / hz
            } else {
                // --at can specify a time between ticks. Keep it exact.
                start + advance / hz
            };
            origin + (elapsed + speed.rate() * offset)
        };
        self.frame([self.shot.width, self.shot.height], time)
    }

    /// Every view uses the same origin, including during The Stillness.
    pub fn reframe(&mut self, options: &Options, world: &World, limit: u32) -> Result<()> {
        let next = self.shot.moment + options.at;
        if next != self.shot.time {
            self.steer_to(world, next, options.stats)?;
        }
        if !options.hold_shot {
            self.rewind = None;
        }
        [self.shot.width, self.shot.height] = options.layout()?.size;
        self.shot.limit = limit;
        self.shot.locked = options.locked;
        self.framing = options.framing;
        Ok(())
    }

    pub fn steering_tick(&self) -> u64 {
        self.bank.as_ref().map_or(0, crate::live::Bank::tick)
    }

    pub fn instances(&self) -> &[u8] {
        self.bank
            .as_ref()
            .map_or(&[], |bank| bank.instances.as_slice())
    }

    /// The listener follows the near birds, weather and water at the centre
    /// of the shutter. It must never step the distant steering flock.
    pub fn listen(&mut self, world: &World, options: &Options, frame: u32) -> Result<Scene> {
        let picture = self.exposure(options, frame, 0.);
        self.scenery(world, &picture)
    }

    fn scenery(&mut self, world: &World, request: &Shot) -> Result<Scene> {
        let world = self.cycle.as_ref().unwrap_or(world);
        let mut scene = world.scene_with_weather(request, self.weather)?;
        if self.soft_light {
            crate::soft_light::apply(&mut scene);
        }
        if let Some(landscape) = &mut self.landscape {
            landscape.apply(request, &mut scene);
        }
        if let Some(arrival) = &self.arrival {
            arrival.append(&mut scene);
        }
        Ok(scene)
    }

    pub fn scene(&mut self, world: &World, request: &Shot) -> Result<Scene> {
        let mut scene = self.scenery(world, request)?;
        if let Some(bank) = &mut self.bank {
            let world = self.cycle.as_ref().unwrap_or(world);
            let origin = bank.origin();
            let start = self.steering_timing.map(|_| Instant::now());
            let steps = bank.expose(&mut scene, world, self.weather, self.paused)?;
            self.steering_timing = start.map(|start| (start.elapsed(), steps));
            if self.mark_origin.is_some() {
                if origin != bank.origin()
                    || !self.paused
                        && request.time > self.shot.moment + crate::options::MAX_LEAD_SECONDS
                {
                    self.lose_mark();
                } else if !self.paused
                    && let Some(history) = &mut self.rewind
                {
                    history.follow(bank, request.time, scene.air_time);
                }
            }
        }
        Ok(scene)
    }

    pub fn views(
        &mut self,
        world: &World,
        request: &Shot,
        views: &[View],
        samples: u32,
    ) -> Result<(Plan, Scene)> {
        let (plan, scene, _, _) = self.views_timed(world, request, views, samples)?;
        Ok((plan, scene))
    }

    pub fn views_timed(
        &mut self,
        world: &World,
        request: &Shot,
        views: &[View],
        samples: u32,
    ) -> Result<(Plan, Scene, Duration, Duration)> {
        let started = Instant::now();
        let mut scene = self.scene(world, request)?;
        let scene_time = started.elapsed();
        self.detail.apply(&mut scene);
        let planned = Instant::now();
        let plan = Plan::new(&scene, views, self.detail.samples(samples), self.shot.limit)?;
        Ok((plan, scene, scene_time, planned.elapsed()))
    }

    fn anchor(&mut self) {
        self.shot.time = self.time(self.elapsed());
        self.start = Instant::now();
    }

    #[cfg(test)]
    pub fn handle(&mut self, key: char) -> bool {
        self.direct(key, epoch).unwrap()
    }

    fn direct(&mut self, key: char, clock: impl FnOnce() -> f64) -> Result<bool> {
        let jump = key == '0' || self.schedule.cues.contains_key(&key);
        // A camera change leaves the air clock alone. Reanchoring a
        // replayable flock here would discard the time since the last draw.
        let redirect = jump || matches!(key, 'n' | 'm') || key == 'c' && self.mark_origin.is_none();
        let old_time = self.time(self.elapsed());
        let before = (redirect && self.cycle.is_some()).then(|| Shot {
            time: old_time,
            ..self.shot.clone()
        });
        match key {
            ' ' => {
                self.anchor();
                self.paused = !self.paused;
            }
            '[' | ']' => {
                let seconds = if key == '[' { -30. } else { 30. };
                self.anchor();
                self.shot.time = self.time(seconds);
            }
            '↑' | '↓' => {
                let changed = self
                    .speed
                    .step(key == '↑', self.speed_limit, self.shot.reduced);
                if changed == self.speed {
                    return Ok(false);
                }
                self.anchor();
                self.speed = changed;
            }
            'c' => self.shot.locked = !self.shot.locked,
            'm' => {
                self.anchor();
                self.shot.reduced = !self.shot.reduced;
            }
            'n' => self.shot.natural = !self.shot.natural,
            'd' => self.shot.dim = !self.shot.dim,
            '0' => {
                self.shot.cue = None;
                self.shot.time = automatic_clock(clock(), self.shot.reduced && !self.calendar);
                self.start = Instant::now();
                self.paused = false;
            }
            _ => {
                let Some(cue) = self.schedule.cues.get(&key) else {
                    return Ok(false);
                };
                if crate::world::Spectacle::excluded(cue, &self.shot.exclude) {
                    return Ok(false);
                }
                self.shot.cue = Some(cue.clone());
                self.shot.moment = *self.schedule.light.get(cue).unwrap_or(&691.);
                self.shot.time = self.shot.moment;
                self.start = Instant::now();
                self.paused = false;
            }
        }
        // A seek or a change of direction changes the flight's history.
        if !matches!(key, 'c' | 'd' | '↑' | '↓') {
            self.lose_mark();
        }
        if let (Some(before), Some(world)) = (before, &mut self.cycle) {
            // A change of direction can enter or leave The Stillness. Compare
            // the two directions at the instant of the key, before the new
            // shot starts moving. Only a deliberate seek moves the front.
            let after = Shot {
                time: if jump { self.shot.time } else { old_time },
                ..self.shot.clone()
            };
            let previous = world.scene(&before)?.air_time;
            let current = world.scene(&after)?.air_time;
            world.shift_cycle(current - previous);
        }
        if !self.paused {
            self.crop = crate::crop::Crop::default();
        }
        if (redirect || matches!(key, '[' | ']'))
            && let Some(bank) = &mut self.bank
        {
            bank.reanchor();
        }
        Ok(true)
    }
}

// Gentle has its own inlet clock. A speed limit only stretches elapsed
// time, so a slower visit opens under the very same light.
fn automatic_clock(now: f64, gentle: bool) -> f64 {
    now * Speed::default().for_view(gentle).rate()
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::Parser;

    #[test]
    fn steering_diagnostics_count_only_steps_taken_for_this_picture() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut options = Options::try_parse_from([
            "fjord",
            "watch",
            "--flock",
            "64",
            "--natural",
            "--moment",
            "165900",
        ])
        .unwrap();
        let mut control = Flight::new(&options, &world, 8192).unwrap();
        options.diagnostics = Some("trace.csv".into());
        let mut traced = Flight::new(&options, &world, 8192).unwrap();
        for (tick, steps) in [(0, 1), (0, 0), (1, 1), (4, 3), (64, 8), (64, 0)] {
            let shot = control.picture([1920, 1080], f64::from(tick) / 60.);
            control.scene(&world, &shot).unwrap();
            traced.scene(&world, &shot).unwrap();
            assert!(control.steering_timing.is_none());
            assert_eq!(traced.steering_timing.unwrap().1, steps);
            assert_eq!(control.instances(), traced.instances());
        }
    }

    #[test]
    fn idle_openings_over_the_outer_coast_get_one_passing_flock() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let render = |moment: &str, size: &str, elapsed: f64, flags: &[&str]| {
            let opts = Options::try_parse_from(
                ["fjord", "record", "--moment", moment, "--size", size]
                    .into_iter()
                    .chain(flags.iter().copied()),
            )
            .unwrap();
            opts.check().unwrap();
            let mut flight = Flight::new(&opts, &world, 8192).unwrap();
            let shot = flight.picture([flight.shot.width, flight.shot.height], elapsed);
            let scene = flight.scene(&world, &shot).unwrap();
            (scene.common, scene.flocks, flight.instances().to_vec())
        };
        let ordinary = ["--natural", "--flock", "64"];
        let idle = ["--natural", "--flock", "64", "--idle"];
        let hd = "1920x1080";
        for coast in ["209076", "237860", "250453"] {
            let mut passage = None;
            for size in [hd, "1080x1920", "3840x1080"] {
                let control = render(coast, size, 8., &ordinary);
                let (camera, mut bands, steering) = render(coast, size, 8., &idle);
                assert_eq!(camera, control.0);
                assert_eq!(steering, control.2);
                assert_eq!(bands.len(), control.1.len() + 1, "empty shore at {coast}");
                let birds = bands.remove(bands.len() - 2);
                assert_eq!(bands, control.1);
                assert_eq!(birds["uWind"][1], 0);
                assert!(birds["number"].as_u64().unwrap() <= 1500);
                if let Some(before) = passage.replace(birds.clone()) {
                    assert_eq!(birds, before, "the birds followed the screen shape");
                }
            }
            let mut earlier = passage.unwrap();
            let later = render(coast, hd, 10., &idle).1;
            let later = &later[later.len() - 2];
            let age = |v: &serde_json::Value| v["uBand"][0].as_f64().unwrap();
            assert!((age(later) - age(&earlier) - 2.).abs() < 1e-6);
            earlier["uBand"][0] = later["uBand"][0].clone();
            assert_eq!(&earlier, later);
            assert_eq!(
                render(coast, hd, 120., &idle),
                render(coast, hd, 120., &ordinary)
            );
        }
        for moment in ["165900", "174895", "212674", "228865", "246855", "383600"] {
            assert_eq!(
                render(moment, hd, 8., &idle),
                render(moment, hd, 8., &ordinary)
            );
        }
        for args in [
            vec!["--natural"],
            vec!["--flock", "64", "--locked"],
            vec!["--flock", "64", "--gentle"],
            vec!["--flock", "64", "--cue", "great"],
            vec!["--flock", "64", "--sky", "fjord"],
        ] {
            let mut flags = args.clone();
            flags.push("--idle");
            assert_eq!(
                render("209076", hd, 8., &flags),
                render("209076", hd, 8., &args)
            );
        }
    }

    #[test]
    fn idle_openings_apply_on_a_desktop_but_never_rewrite_a_replay() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut desktop = Options::try_parse_from(["fjord", "watch", "--desktop-v1"]).unwrap();
        desktop.idle = true;
        desktop.flock = 2048;
        let has_crossing = |options: &Options| {
            Flight::with_clock(options, &world, 8192, None, || 209_076.)
                .unwrap()
                .arrival
                .is_some()
        };
        assert!(has_crossing(&desktop));
        desktop.gentle = true;
        assert!(!has_crossing(&desktop));

        let opts = Options::try_parse_from([
            "fjord",
            "scene",
            "--moment",
            "209076",
            "--flock",
            "2048",
            "--weather",
            "mist",
        ])
        .unwrap();
        let scene =
            crate::opening::Opening::new(&opts, "test", &world.schedule().unwrap()).unwrap();
        let mut replay =
            Options::try_parse_from(["fjord", "watch", "--idle", "--replay", "flight.json"])
                .unwrap();
        scene.restore(&mut replay).unwrap();
        replay.check().unwrap();
        assert_eq!(replay.flock, 2048);
        assert!(!has_crossing(&replay));
    }

    #[test]
    fn slowing_a_flight_keeps_its_opening_and_scales_elapsed_time_only() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let now = 165900.;
        for (speed, travel, gentle) in [("25", 2.5, 2.5), ("65", 6.5, 4.8), ("100", 10., 4.8)] {
            let options =
                Options::try_parse_from(["fjord", "watch", "--paused", "--speed", speed]).unwrap();
            options.check().unwrap();
            let mut flight = Flight::with_clock(&options, &world, 8192, None, || now).unwrap();
            assert_eq!(flight.time(0.), now);
            assert_eq!(flight.time(10.), now + travel);
            assert!(!flight.shot.locked && !flight.shot.natural && !flight.shot.reduced);
            assert!(flight.handle(']'));
            assert_eq!(flight.time(0.), now + 3. * travel);
            assert!(flight.handle('['));
            assert!(flight.handle('m'));
            assert_eq!(flight.time(0.), now);
            assert_eq!(flight.time(10.), now + gentle);
            assert!(flight.handle('m'));
            assert_eq!(flight.time(10.), now + travel);
        }
    }

    #[test]
    fn live_speed_keys_hold_the_clock_and_respect_both_limits() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let options = Options::try_parse_from([
            "fjord", "watch", "--paused", "--moment", "31", "--speed", "83",
        ])
        .unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        for (key, expected) in [
            ('↑', 83),
            ('↓', 75),
            ('↓', 50),
            ('↓', 25),
            ('↓', 25),
            ('↑', 50),
            ('↑', 75),
            ('↑', 83),
            ('↑', 83),
            ('m', 48),
            ('↑', 48),
            ('↓', 25),
            ('↑', 48),
            ('m', 83),
        ] {
            flight.handle(key);
            assert!(flight.paused);
            assert_eq!(flight.time(0.), 31.);
            assert_eq!(flight.time(100.), 31. + f64::from(expected), "key {key}");
        }
    }

    #[test]
    fn a_clip_keeps_the_exposure_times_of_the_original_recording() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for (fps, speed, gentle, first, taps) in [
            (30, 100, false, 24310, 1),
            (30, 25, false, 55264, 1),
            (30, 37, false, 20700, 1),
            (30, 75, false, 12, 3),
            (30, 37, false, 30000, 3),
            (24, 100, true, 5807, 5),
            (60, 100, false, 61937, 3),
        ] {
            let settings = || {
                let mut options =
                    Options::try_parse_from(["fjord", "record", "--moment", "165900"]).unwrap();
                options.fps = fps;
                options.speed = speed.try_into().unwrap();
                options.gentle = gentle;
                options.exposures = taps;
                options
            };
            let options = settings();
            options.check().unwrap();
            let full = Flight::new(&options, &world, 8192).unwrap();
            let mut excerpt = settings();
            excerpt.from_launch = true;
            // Convert a whole frame to a world offset as a single fraction.
            // At 37%, frame 20,700 is exactly 4:15:09.
            excerpt.at = f64::from(first * full.speed().permille()) / f64::from(fps * 1000);
            excerpt.check().unwrap();
            let clip = Flight::new(&excerpt, &world, 8192).unwrap();
            // Rounding twice at frame 205 of The Last Bird changed
            // the blue channel of a pixel in the 1080p recording.
            for i in 0..900 {
                for tap in 0..taps {
                    assert_eq!(
                        clip.capture(&excerpt, i, tap).time,
                        full.capture(&options, first + i, tap).time,
                        "start {first}, frame {i}, tap {tap}"
                    );
                }
            }
        }
    }

    #[test]
    fn a_clip_can_also_start_between_playback_frames() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut options = Options::try_parse_from([
            "fjord",
            "record",
            "--moment",
            "165900",
            "--fps",
            "30",
            "--speed",
            "37",
            "--at",
            "810.33301234",
        ])
        .unwrap();
        for from_launch in [true, false] {
            options.from_launch = from_launch;
            let clip = Flight::new(&options, &world, 8192).unwrap();
            for i in 0..900 {
                let elapsed = f64::from(i * 37) / 3000.;
                let expected = if from_launch {
                    165900. + (810.33301234 + elapsed)
                } else {
                    165900. + 810.33301234 + elapsed
                };
                assert_eq!(clip.capture(&options, i, 0).time, expected);
            }
        }
    }

    #[test]
    fn a_slow_recording_matches_the_same_wingbeat_and_unscaled_survey() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let run = |args: &[&str], frames: u32| {
            let options = Options::try_parse_from(
                ["fjord", "record", "--moment", "383600", "--flock", "96"]
                    .into_iter()
                    .chain(args.iter().copied()),
            )
            .unwrap();
            options.check().unwrap();
            let mut flight = Flight::new(&options, &world, 8192).unwrap();
            for frame in 0..frames {
                let shot = flight.capture(&options, frame, 0);
                flight.scene(&world, &shot).unwrap();
            }
            let shot = flight.capture(&options, frames, 0);
            let scene = flight.scene(&world, &shot).unwrap();
            assert_eq!(shot.time, 383601.);
            assert!(!flight.instances().is_empty());
            (
                scene.common,
                scene.flocks,
                flight.steering_tick(),
                flight.instances().to_vec(),
            )
        };
        let ordinary = run(&[], 60);
        assert_eq!(run(&["--speed", "50"], 120), ordinary);
        assert_eq!(
            run(&["--speed", "25", "--from-launch", "--at", "1"], 0),
            ordinary
        );
        assert_eq!(
            run(&["--speed", "47", "--sample-at", "0,0.23,1"], 2),
            ordinary
        );
    }

    #[test]
    fn excluded_cues_and_their_shortcuts_leave_the_clock_and_flight_alone() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let options = Options::try_parse_from([
            "fjord",
            "watch",
            "--cue",
            "encounter",
            "--paused",
            "--moment",
            "165900",
            "--exclude",
            "great,passage,awakening,last,still,leviathan,inversion,plume",
        ])
        .unwrap();
        options.check().unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        assert!(flight.shot.cue.is_none());
        for key in "1gpo456btkiv".chars() {
            assert!(!flight.handle(key), "key {key}");
            assert!(flight.paused && flight.shot.cue.is_none());
            assert_eq!(flight.shot.time, 165900.);
        }
        for key in ['n', 'm', 'n', 'm'] {
            assert!(flight.handle(key));
            assert!(!flight.handle('p'));
        }
        assert!(flight.handle('e'));
        assert_eq!(flight.shot.cue.as_deref(), Some("eclipse"));
        assert!(!flight.handle('p'));
        assert_eq!(flight.shot.cue.as_deref(), Some("eclipse"));
        assert!(flight.handle('w'));
    }

    #[test]
    fn excluding_the_stillness_releases_the_steering_clock_without_losing_the_passage() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let run = |args: &[&str]| {
            let options = Options::try_parse_from(
                ["fjord", "record", "--moment", "166355", "--flock", "64"]
                    .into_iter()
                    .chain(args.iter().copied()),
            )
            .unwrap();
            let mut flight = Flight::new(&options, &world, 8192).unwrap();
            let mut clocks = vec![];
            for frame in 0..=180 {
                let request = flight.capture(&options, frame, 0);
                let scene = flight.scene(&world, &request).unwrap();
                clocks.push(scene.air_time);
            }
            (clocks, flight.instances().to_vec())
        };
        let skipped = run(&["--exclude", "still"]);
        assert_eq!(skipped, run(&["--natural"]));
        assert_ne!(skipped.0, run(&["--exclude", "passage"]).0);
        let options = Options::try_parse_from([
            "fjord",
            "record",
            "--moment",
            "165900",
            "--at",
            "57",
            "--exclude",
            "still",
        ])
        .unwrap();
        let flight = Flight::new(&options, &world, 8192).unwrap();
        let scene = world.scene(&flight.shot).unwrap();
        assert!(scene.common["uShaft"][1].as_f64().unwrap() > 0.1);
    }

    #[test]
    fn calendar_launches_share_a_date_across_paces_and_return_to_the_current_sky() {
        let world = World::from_tracks(&vec![0; 246348])
            .unwrap()
            .with_observer(crate::sky::FJORD);
        let now = 5_376_900.;
        for task in ["watch", "still", "record", "track", "bench"] {
            for gentle in [true, false] {
                let mut options =
                    Options::try_parse_from(["fjord", task, "--sky", "fjord", "--weather", "fair"])
                        .unwrap();
                options.gentle = gentle;
                let mut flight = Flight::with_clock(&options, &world, 8192, None, || now).unwrap();
                assert_eq!(flight.time(0.), now);
                assert_eq!(flight.time(10.), now + if gentle { 4.8 } else { 10. });
                let shot = flight.picture([1920, 1080], 0.);
                let scene = flight.scene(&world, &shot).unwrap();
                assert!((scene.common["uMoon"][0].as_f64().unwrap() - 0.255).abs() < 0.001);
                assert!(scene.common["uLunarLight"][2].as_f64().unwrap() > 0.98);
                assert_eq!(scene.common["uLight"][2], 0);
                assert!(flight.handle('e'));
                assert!(
                    world
                        .scene(&flight.shot)
                        .unwrap()
                        .common
                        .get("uPole")
                        .is_none()
                );
                let start = epoch();
                assert!(flight.handle('0'));
                assert!((start..=epoch()).contains(&flight.time(0.)));
                assert!(
                    world
                        .scene(&flight.shot)
                        .unwrap()
                        .common
                        .get("uPole")
                        .is_some()
                );
            }
        }
    }

    #[test]
    fn a_sparse_survey_follows_the_same_birds_at_the_reported_world_times() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for pace in ["--natural", "--gentle"] {
            let opts = Options::try_parse_from([
                "fjord",
                "track",
                pace,
                "--moment",
                "383600",
                "--at",
                "0.032269614",
                "--flock",
                "32",
                "--weather",
                "clearing",
                "--sample-at",
                "0,0.025,0.034,1.02,5.12,20.14372",
            ])
            .unwrap();
            opts.check().unwrap();
            let mut sparse = Flight::new(&opts, &world, 8192).unwrap();
            let mut full = Flight::new(&opts, &world, 8192).unwrap();
            let mut tick = 0;
            assert_eq!(opts.frame_count(), 6);
            for i in 0..opts.frame_count() {
                let offset = opts.sample_at[i as usize];
                let request = sparse.capture(&opts, i, 0);
                assert_eq!(request.time, 383600.032269614 + offset);
                sparse.scene(&world, &request).unwrap();
                while f64::from(tick) / 60. < offset {
                    let shot =
                        full.picture([1920, 1080], f64::from(tick) / 60. / full.speed().rate());
                    full.scene(&world, &shot).unwrap();
                    tick += 1;
                }
                full.scene(&world, &request).unwrap();
                assert!(!sparse.instances().is_empty());
                assert!(sparse.instances() == full.instances());
            }
        }
    }

    #[test]
    fn a_studio_still_matches_the_continuous_flight_in_both_cameras() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for flags in [
            &["--natural"][..],
            &["--natural", "--locked"],
            &["--cue", "still"],
            &["--gentle", "--moment", "31232400.25"],
            &["--exposures", "3", "--shutter", "210"],
            &["--speed", "37", "--exposures", "3", "--shutter", "210"],
            &["--gentle", "--speed", "25", "--moment", "31232400.25"],
        ] {
            let mut opts = Options::try_parse_from(
                [
                    "fjord",
                    "record",
                    "--flock",
                    "16",
                    "--weather",
                    "clearing",
                    "--fps",
                    "2",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .unwrap();
            let mut recording = Flight::new(&opts, &world, 8192).unwrap();
            for frame in 0..=39 {
                let elapsed = f64::from(frame) / f64::from(opts.fps);
                // Compare the launch, a held wingbeat and the returning bank.
                let mut capture = matches!(frame, 0 | 19 | 39).then(|| {
                    opts.at = elapsed * recording.speed().rate();
                    opts.from_launch = true;
                    opts.task = Task::Still;
                    Flight::new(&opts, &world, 8192).unwrap()
                });
                for tap in 0..opts.exposures {
                    let sample = opts.exposure_offset(tap);
                    let shot = recording.picture([1920, 1080], elapsed + sample);
                    recording.scene(&world, &shot).unwrap();
                    if let Some(still) = &mut capture {
                        let shot = still.picture([1920, 1080], sample);
                        still.scene(&world, &shot).unwrap();
                        assert_eq!(still.steering_tick(), recording.steering_tick());
                        assert!(!still.instances().is_empty());
                        assert!(
                            still.instances() == recording.instances(),
                            "{flags:?}, {elapsed}"
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn replaying_a_snapshot_mark_recovers_the_submitted_pose() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for flags in [
            &[
                "--natural",
                "--moment",
                "383600",
                "--at",
                "9.033333333333333",
            ][..],
            &["--cue", "still", "--at", "8.1"],
            &["--cue", "still", "--at", "8.116666666666667"],
            &["--natural", "--moment", "165900", "--at", "0.001"],
            &["--cue", "narrows", "--at", "116"],
            &["--natural", "--moment", "9999999800.5", "--at", "0.5"],
            &["--gentle", "--moment", "31", "--at", "0"],
        ] {
            let mut options = Options::try_parse_from(
                [
                    "fjord",
                    "watch",
                    "--paused",
                    "--speed",
                    "37",
                    "--flock",
                    "16",
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    "240",
                    "--from-launch",
                    "--ready",
                    "--snapshot",
                    "--snapshot-mark",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .unwrap();
            options.check().unwrap();
            let mut visit = Flight::new(&options, &world, 8192).unwrap();
            options.task = Task::Still;
            options.size = Some([1280, 720]);
            options.snapshot_mark = false;
            options.snapshot = false;
            options.ready = false;
            options.paused = false;
            let start = options.at;
            let mut frames = 0;
            for keys in ["", ".", "cd↓", "..", "c", ".............", "d↑."] {
                for key in keys.chars() {
                    assert!(visit.control(&world, key).unwrap());
                    frames += u32::from(key == '.');
                }
                let mark = visit.snapshot_mark().unwrap();
                assert!((mark.mark.seconds - start - f64::from(frames) / 30.).abs() < 1e-10);
                options.at = mark.mark.seconds;
                options.locked = mark.fixed;
                options.dim = mark.dim;
                options.speed = mark.speed;
                let mut fresh = Flight::new(&options, &world, 8192).unwrap();
                let a = visit.picture([1280, 720], 0.);
                let b = fresh.capture(&options, 0, 0);
                assert_eq!(a.time, b.time, "{flags:?}, {keys}");
                let shown = visit.scene(&world, &a).unwrap();
                let replay = fresh.scene(&world, &b).unwrap();
                assert!(shown.common == replay.common, "{flags:?}, {keys}");
                assert!(visit.instances() == fresh.instances(), "{flags:?}, {keys}");
            }
        }
    }

    #[test]
    fn the_picture_loses_its_mark_when_the_flight_cannot_be_replayed() {
        use winit::keyboard::{Key, NamedKey};
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let opts = Options::try_parse_from([
            "fjord",
            "watch",
            "--moment",
            "691",
            "--weather",
            "fair",
            "--paused",
            "--ready",
            "--snapshot",
            "--snapshot-mark",
        ])
        .unwrap();
        for key in ['0', 'n', 'm', 'g', '[', ']'] {
            let mut visit = Flight::new(&opts, &world, 8192).unwrap();
            assert!(visit.snapshot_mark().is_some());
            assert!(visit.control(&world, key).unwrap());
            if !visit.paused {
                assert!(visit.control(&world, ' ').unwrap());
            }
            assert!(visit.control(&world, '.').unwrap());
            assert!(visit.snapshot_mark().is_none(), "{key}");
        }
        let mut visit = Flight::new(&opts, &world, 8192).unwrap();
        visit.crop = visit
            .crop
            .adjust(&Key::Named(NamedKey::PageUp), false)
            .unwrap();
        assert!(visit.snapshot_mark().is_none());
        visit.control(&world, 'c').unwrap();
        let marked = serde_json::to_value(visit.snapshot_mark()).unwrap();
        assert_eq!(
            marked,
            serde_json::json!({
                "mark":"0:00:00", "fixed":true, "dim":false, "speed":100, "framing":[125,50,50]
            })
        );
        visit.framing = Some(crate::framing::Framing::try_from([150, 20, 80]).unwrap());
        assert!(visit.snapshot_mark().is_none());
        visit.crop = Default::default();
        assert_eq!(visit.snapshot_mark().unwrap().framing, visit.framing);
    }

    #[test]
    fn paused_steps_follow_world_frames_through_a_hold_and_batched_input() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for flags in [
            &[
                "--natural",
                "--moment",
                "383600",
                "--at",
                "9.033333333333333",
            ][..],
            &["--cue", "still", "--at", "8.1"],
            &["--cue", "still", "--at", "16.9"],
            &["--natural", "--moment", "9999999800.5", "--at", "0.5"],
            &["--gentle", "--moment", "31", "--at", "0"],
        ] {
            let mut options = Options::try_parse_from(
                [
                    "fjord",
                    "watch",
                    "--paused",
                    "--speed",
                    "37",
                    "--flock",
                    "16",
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    "240",
                    "--from-launch",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .unwrap();
            options.check().unwrap();
            let mut visit = Flight::new(&options, &world, 8192).unwrap();
            options.task = Task::Record;
            let mut film = Flight::new(&options, &world, 8192).unwrap();
            let start = film.shot.time;
            let mut sampled = 0;
            // Some sets of keys span more ticks than a running visit would
            // catch up after a stall. Every deliberate step must be kept.
            for frame in [0, 1, 3, 19, 41] {
                for _ in sampled..frame {
                    assert!(visit.control(&world, '.').unwrap());
                }
                sampled = frame;
                let now = start + f64::from(frame) / 30.;
                assert!(visit.paused && visit.elapsed() == 0.);
                assert_eq!(visit.shot.time, now);
                let actual = visit
                    .scene(&world, &visit.picture([1280, 720], 0.))
                    .unwrap();
                let expected = film.scene(&world, &film.frame([1280, 720], now)).unwrap();
                assert_eq!(actual.common, expected.common, "{flags:?}, frame {frame}");
                assert_eq!(visit.steering_tick(), film.steering_tick());
                assert!(
                    visit.instances() == film.instances(),
                    "{flags:?}, frame {frame}"
                );
            }
            assert!(visit.control(&world, ']').unwrap());
            let seek = visit.shot.time;
            assert!(visit.control(&world, '.').unwrap());
            assert_eq!(visit.shot.time, seek + 1. / 30.);
            assert!(visit.control(&world, ' ').unwrap());
            assert!(!visit.control(&world, '.').unwrap());
            assert!(!visit.paused);
        }
    }

    #[test]
    fn watch_from_launch_opens_on_the_recorded_birds_then_resumes_live_limits() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for flags in [
            &["--moment", "383600", "--natural", "--at", "19.5"][..],
            &[
                "--moment",
                "165900",
                "--locked",
                "--at",
                "9.033333333333333",
            ],
            &["--cue", "still", "--at", "9.6"],
            &["--cue", "still", "--at", "18.4"],
            &["--gentle", "--moment", "31232400.25", "--at", "8.125"],
            &[
                "--natural",
                "--moment",
                "9999999800.5",
                "--at",
                "17.0166666667",
            ],
        ] {
            let mut options = Options::try_parse_from(
                [
                    "fjord",
                    "record",
                    "--flock",
                    "16",
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    "240",
                    "--speed",
                    "37",
                    "--from-launch",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .unwrap();
            let mut reference = Flight::new(&options, &world, 8192).unwrap();
            options.task = Task::Watch;
            options.paused = true;
            options.ready = true;
            let mut visit = Flight::new(&options, &world, 8192).unwrap();
            assert!(visit.paused);
            assert_eq!(visit.elapsed(), 0.);
            for step in [0, 0, 1, 2, 3, 4, 5] {
                let elapsed = f64::from(step) / 30.;
                let compare = |flight: &mut Flight| {
                    let shot = flight.picture([1280, 720], elapsed);
                    let scene = flight.scene(&world, &shot).unwrap();
                    assert!(!flight.instances().is_empty());
                    (flight.steering_tick(), scene.common, scene.flocks)
                };
                assert_eq!(compare(&mut reference), compare(&mut visit), "{flags:?}");
                assert!(
                    visit.instances() == reference.instances(),
                    "{flags:?} at {elapsed}"
                );
            }
            let previous = visit.steering_tick();
            assert!(visit.handle(' '));
            let shot = visit.picture([1280, 720], 60.);
            visit.scene(&world, &shot).unwrap();
            assert_eq!(
                visit.steering_tick() - previous,
                u64::from(fjord::flock::MAX_STEPS)
            );
        }
    }

    #[test]
    fn clock_offsets_still_allow_a_fresh_launch_and_a_flock_free_study() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for task in ["watch", "still", "record", "bench", "track"] {
            let mut opts = Options::try_parse_from([
                "fjord", task, "--moment", "691", "--at", "812", "--flock", "16",
            ])
            .unwrap();
            let mut flight = Flight::new(&opts, &world, 8192).unwrap();
            let shot = flight.picture([1920, 1080], 0.);
            flight.scene(&world, &shot).unwrap();
            assert_eq!(shot.time, 1503.);
            assert_eq!(flight.steering_tick(), 0);
            assert!(!flight.instances().is_empty());
            if matches!(opts.task, Task::Still | Task::Record | Task::Track) {
                opts.flock = 0;
                opts.at = 19.5;
                let mut sample = |from_launch| {
                    opts.from_launch = from_launch;
                    let mut flight = Flight::new(&opts, &world, 8192).unwrap();
                    let shot = flight.picture([1920, 1080], 0.);
                    let scene = flight.scene(&world, &shot).unwrap();
                    assert!(flight.instances().is_empty());
                    (scene.common, scene.flocks, scene.cast)
                };
                assert_eq!(sample(false), sample(true));
            }
        }
    }

    #[test]
    fn cycle_and_persistent_returns_share_the_weather_and_the_first_flock() {
        use fjord::weather::WeatherState;
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let options = |args: &[&str]| {
            Options::try_parse_from(
                [
                    "fjord",
                    "watch",
                    "--paused",
                    "--flock",
                    "128",
                    "--seed",
                    "9801",
                    "--moment",
                    "383600",
                    "--natural",
                ]
                .into_iter()
                .chain(args.iter().copied()),
            )
            .unwrap()
        };
        let state = options(&["--state", "private"]);
        let first = |flight: &mut Flight| {
            let picture = flight.picture([1920, 1080], 0.);
            let scene = flight.scene(&world, &picture).unwrap();
            (scene.common, flight.instances().to_vec())
        };
        let mut launches = vec![];
        for minute in [0, 150, 240] {
            let mut weather = WeatherState::climate(9801, 0);
            weather.catch_up_ms(minute * 60_000);
            let mut live = Flight::visit(&state, &world, 8192, Some(weather.sample())).unwrap();
            let expected = first(&mut live);
            let cycle = options(&[
                "--weather",
                "cycle",
                "--weather-minute",
                &minute.to_string(),
            ]);
            let mut flight = Flight::new(&cycle, &world, 8192).unwrap();
            let seen = first(&mut flight);
            assert_eq!(seen.0, expected.0);
            assert!(seen.1 == expected.1);
            assert!(!seen.1.is_empty());
            launches.push(seen.0["uGather"][0].as_f64().unwrap());
            // A front can pass while the inlet is paused. Keep the flock.
            let mut later = weather.clone();
            later.catch_up_ms(240 * 60_000);
            live.weather = Some(later.sample());
            let next = first(&mut live);
            assert!(next.1 == seen.1);
            assert_ne!(next.0["uLight"], seen.0["uLight"]);
        }
        assert_eq!(launches[0], launches[1]);
        assert!((launches[0] - launches[2]).abs() > 20.);
    }

    #[test]
    fn a_cycle_keeps_the_same_weather_when_the_air_clock_changes() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let options = Options::try_parse_from([
            "fjord",
            "watch",
            "--weather",
            "cycle",
            "--weather-minute",
            "160",
            "--cue",
            "still",
            "--at",
            "8.1",
            "--paused",
            "--flock",
            "16",
        ])
        .unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        let sample = |flight: &mut Flight| {
            let request = flight.picture([1280, 720], 0.);
            let scene = flight.scene(&world, &request).unwrap();
            (
                scene.air_time,
                scene.common["uLight"][2].clone(),
                scene.common["uCoast"][0].clone(),
            )
        };
        let (held, rain, runoff) = sample(&mut flight);
        assert_ne!(held, flight.shot.time);
        for key in ['c', 'c', 'n', 'n', 'm', 'm', 'g'] {
            assert!(flight.control(&world, key).unwrap());
            let (air, new_rain, new_runoff) = sample(&mut flight);
            assert_eq!(new_rain, rain, "rain after {key}, from {held} to {air}");
            assert_eq!(new_runoff, runoff, "runoff after {key}");
        }
        let mut narrows = options;
        narrows.cue = Some("narrows".into());
        narrows.at = 116.;
        let mut flight = Flight::new(&narrows, &world, 8192).unwrap();
        let moving = sample(&mut flight);
        assert!(flight.control(&world, 'c').unwrap());
        // The camera can slow down here without retiming the air.
        assert_eq!(sample(&mut flight), moving);
        assert!(flight.control(&world, 'c').unwrap());
        assert_eq!(sample(&mut flight), moving);
    }

    #[test]
    fn a_cycle_can_seek_without_restarting_when_the_light_changes() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let options = Options::try_parse_from([
            "fjord",
            "watch",
            "--weather",
            "cycle",
            "--weather-minute",
            "160",
            "--sky",
            "fjord",
            "--moment",
            "5376900",
            "--speed",
            "63",
            "--paused",
        ])
        .unwrap();
        options.check().unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        let light = |flight: &mut Flight| {
            let request = flight.picture([1280, 720], 0.);
            let scene = flight.scene(&world, &request).unwrap();
            (
                scene.common["uLight"][2].clone(),
                scene.common["uCoast"][0].clone(),
            )
        };
        let start = light(&mut flight);
        assert!(flight.handle(']'));
        assert_eq!(flight.shot.time, 5376900. + 30. * 0.63);
        assert_ne!(light(&mut flight), start);
        assert!(flight.handle('['));
        assert_eq!(light(&mut flight), start);
        assert!(flight.handle('m'));
        assert!(flight.handle(']'));
        assert_eq!(flight.shot.time, 5376900. + 30. * 0.48);
        let later = light(&mut flight);
        assert_ne!(later, start);
        assert!(flight.handle('m'));
        let key = *flight
            .schedule
            .cues
            .iter()
            .find(|(_, name)| *name == "great")
            .unwrap()
            .0;
        assert!(flight.handle(key));
        flight.paused = true;
        assert_eq!(light(&mut flight), later);
        // Return to the inlet clock during a scheduled Stillness. Sampling
        // the machine's actual time made this check depend on the programme.
        assert!(flight.direct('0', || 166_355.).unwrap());
        assert_ne!(
            world.scene(&flight.shot).unwrap().air_time,
            flight.shot.time
        );
        assert_eq!(light(&mut flight), later);
    }

    #[test]
    fn a_cycle_samples_intervening_wind_at_every_tick_even_across_a_front() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for flags in [
            &["--natural"][..],
            &["--locked", "--natural"],
            &["--cue", "still"],
        ] {
            let parse = || {
                Options::try_parse_from(
                    [
                        "fjord",
                        "record",
                        "--fps",
                        "2",
                        "--weather",
                        "cycle",
                        "--weather-minute",
                        "160",
                        "--flock",
                        "16",
                        "--seed",
                        "9801",
                    ]
                    .into_iter()
                    .chain(flags.iter().copied()),
                )
                .unwrap()
            };
            let opts = parse();
            let mut full = Flight::new(&opts, &world, 8192).unwrap();
            for frame in 0..=124 {
                let shot = full.capture(&opts, frame, 0);
                let scene = full.scene(&world, &shot).unwrap();
                if !matches!(frame, 19 | 39 | 119 | 120 | 124) {
                    continue;
                }
                let mut still = parse();
                still.at = f64::from(frame) / 2.;
                still.from_launch = true;
                still.task = Task::Still;
                let mut check = Flight::new(&still, &world, 8192).unwrap();
                let request = check.capture(&still, 0, 0);
                let sampled = check.scene(&world, &request).unwrap();
                assert_eq!(sampled.common, scene.common);
                assert_eq!(full.steering_tick(), check.steering_tick());
                assert!(full.instances() == check.instances(), "{flags:?}, {frame}");
            }
        }
    }

    #[test]
    fn desktop_returns_can_start_on_either_shore_of_the_same_world() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut desktop = Options::try_parse_from(["fjord", "watch", "--desktop-v1"]).unwrap();
        desktop.natural = true;
        desktop.flock = 2048;
        let visit = |options: &Options, now| {
            let mut flight = Flight::with_clock(options, &world, 8192, None, || now).unwrap();
            let picture = flight.picture([1920, 1080], 0.);
            assert_eq!(picture.seed, 9801);
            let scene = flight.scene(&world, &picture).unwrap();
            assert!(!flight.instances().is_empty());
            (
                scene.common["uGather"][0].as_f64().unwrap(),
                flight.instances().to_vec(),
            )
        };
        let (west, first) = visit(&desktop, 383_600.);
        let (east, later) = visit(&desktop, 383_720.);
        assert!(
            (west - east).abs() > 20.,
            "the two banks began at {west} and {east} m"
        );
        assert!(first != later);
        assert!(first == visit(&desktop, 383_639.9).1);
        desktop.gentle = true;
        desktop.locked = true;
        assert!(first == visit(&desktop, 383_600.).1);

        let preview =
            Options::try_parse_from(["fjord", "watch", "--flock", "2048", "--natural"]).unwrap();
        assert!(visit(&preview, 383_600.).1 == visit(&preview, 383_720.).1);
    }

    #[test]
    fn an_open_desktop_flight_keeps_its_bank_across_the_minute() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut desktop = Options::try_parse_from(["fjord", "watch", "--desktop-v1"]).unwrap();
        desktop.natural = true;
        desktop.flock = 1024;
        let mut flight = Flight::with_clock(&desktop, &world, 8192, None, || 383_639.95).unwrap();
        let mut sample = |elapsed| {
            let picture = flight.picture([1920, 1080], elapsed);
            let scene = flight.scene(&world, &picture).unwrap();
            scene.flocks.last().unwrap()["uSeed"][0].as_u64().unwrap()
        };
        assert_eq!(sample(0.), 9801 + 6393);
        assert_eq!(sample(0.1), 9801 + 6393);
        assert_eq!(flight.steering_tick(), 6);
    }

    #[test]
    fn changing_comfort_during_a_paused_stillness_keeps_every_pose() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let options = Options::try_parse_from([
            "fjord", "watch", "--flock", "128", "--cue", "still", "--at", "10.1", "--paused",
        ])
        .unwrap();
        let mut flight = Flight::new(&options, &world, 8192).unwrap();
        let picture = |flight: &mut Flight| {
            assert!(flight.paused);
            let shot = flight.picture([1920, 1080], flight.elapsed());
            flight.scene(&world, &shot).unwrap();
            assert!(!flight.instances().is_empty());
            (flight.steering_tick(), flight.instances().to_vec())
        };
        let (tick, poses) = picture(&mut flight);
        for key in ['n', 'n', 'm', 'm', 'c', 'c', '↓', '↑'] {
            assert!(flight.handle(key));
            let (now, current) = picture(&mut flight);
            assert_eq!(now, tick, "clock advanced on {key}");
            assert!(poses == current, "steering moved on {key}");
        }
    }
}
