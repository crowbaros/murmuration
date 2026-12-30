use crate::pack::Pack;
use anyhow::{Result, anyhow, ensure};
use rquickjs::{CatchResultExt, Context, Function, Runtime, TypedArray};
use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(
    Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize, clap::ValueEnum,
)]
#[serde(rename_all = "lowercase", try_from = "String")]
pub enum Spectacle {
    Great,
    Eclipse,
    Passage,
    Plume,
    Still,
    Inversion,
    Leviathan,
    Awakening,
    Last,
}

impl TryFrom<String> for Spectacle {
    type Error = String;

    fn try_from(name: String) -> Result<Self, Self::Error> {
        <Self as clap::ValueEnum>::from_str(&name, false)
    }
}

impl Spectacle {
    pub fn check(exclude: &[Self]) -> Result<()> {
        for (i, name) in exclude.iter().enumerate() {
            ensure!(!exclude[..i].contains(name), "repeated spectacle exclusion");
        }
        Ok(())
    }

    pub fn excluded(cue: &str, exclude: &[Self]) -> bool {
        if exclude.is_empty() {
            return false;
        }
        let name = match cue {
            "encounter" => Self::Great,
            "gaze" | "catchlight" | "answer" => Self::Awakening,
            other => match <Self as clap::ValueEnum>::from_str(other, false) {
                Ok(name) => name,
                Err(_) => return false,
            },
        };
        exclude.contains(&name)
    }
}

#[derive(Clone, Debug, Serialize)]
pub struct Shot {
    pub width: u32,
    pub height: u32,
    pub moment: f64,
    pub time: f64,
    pub cue: Option<String>,
    pub seed: u32,
    pub locked: bool,
    pub natural: bool,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub exclude: Vec<Spectacle>,
    pub reduced: bool,
    pub dim: bool,
    pub wall: Option<[u32; 6]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub portrait_area: Option<[u32; 4]>,
    pub limit: u32,
}

#[derive(Clone, Copy, Default, Deserialize)]
pub struct BankCue {
    pub fade: f32,
    pub returning: bool,
    /// The Great Crow's direction across the inlet, zero outside its approach.
    pub approach: f32,
}

#[derive(Deserialize)]
pub struct Scene {
    #[serde(default)]
    pub air_time: f64,
    #[serde(default)]
    pub bank: BankCue,
    #[serde(skip)]
    pub cloud_step: u32,
    #[serde(skip)]
    pub unscaled_buffer: Option<[u32; 2]>,
    pub framed: bool,
    pub common: Value,
    pub flocks: Vec<Value>,
    pub cast: Vec<Value>,
    pub trees: Option<Vec<Value>>,
    pub vigil: Option<Value>,
    pub lens: Option<Value>,
}

/// An ordinary, authored fold can cross an outlying stretch of shore
/// while the steering flock is still over the middle of the inlet.
#[derive(Deserialize)]
pub struct Arrival {
    origin: f64,
    max_age: f64,
    birds: Value,
}

impl Arrival {
    pub fn append(&self, scene: &mut Scene) {
        // Follow the same clock as the rest of the flock through the Stillness.
        let age = scene.air_time - self.origin;
        if age.abs() < self.max_age {
            let mut birds = self.birds.clone();
            birds["uBand"][0] = Value::from(age);
            scene.flocks.push(birds);
        }
    }
}

pub struct World {
    context: Context,
    cycle: Option<crate::cycle::Cycle>,
    // Keep the optional location out of Shot, bookmarks and diagnostics.
    observer: Option<[f64; 2]>,
}

impl World {
    pub fn new(pack: &Pack) -> Result<Self> {
        Self::from_tracks(pack.get("tracks.bin")?)
    }

    pub fn from_tracks(tracks: &[u8]) -> Result<Self> {
        ensure!(tracks.len() == 246348, "incompatible flight tracks");
        ensure!(
            tracks
                .as_chunks::<4>()
                .0
                .iter()
                .all(|v| f32::from_le_bytes(*v).is_finite()),
            "invalid flight path"
        );
        let rt = Runtime::new()?;
        rt.set_memory_limit(64 * 1024 * 1024);
        let ctx = Context::full(&rt)?;
        ctx.with(|js| -> Result<()> {
            js.globals()
                .set("trackBytes", TypedArray::new_copy(js.clone(), tracks)?)?;
            js.eval::<(), _>(include_str!(concat!(env!("OUT_DIR"), "/flight.js")))
                .catch(&js)
                .map_err(|error| anyhow!("loading choreography: {error}"))
        })?;
        Ok(Self {
            context: ctx,
            cycle: None,
            observer: None,
        })
    }

    pub fn with_observer(mut self, observer: [f64; 2]) -> Self {
        self.observer = Some(observer);
        self
    }

    /// Share the compiled choreography, keeping the weather clock local to
    /// this flight. Different openings may sample one World in any order.
    pub fn for_cycle(&self, cycle: crate::cycle::Cycle) -> Self {
        Self {
            context: self.context.clone(),
            observer: self.observer,
            cycle: Some(cycle),
        }
    }

    pub fn shift_cycle(&mut self, jump: f64) {
        if let Some(cycle) = &mut self.cycle {
            cycle.shift(jump);
        }
    }

    fn front(&self, time: f64) -> Option<crate::weather::WeatherSample> {
        self.cycle.as_ref().map(|cycle| cycle.at(time))
    }

    pub fn southern_sky(&self) -> bool {
        self.observer.is_some_and(|[latitude, _]| latitude < 0.)
    }

    pub fn wind(&self, time: f64) -> Result<[f32; 3]> {
        self.wind_with_weather(time, None)
    }

    pub fn wind_with_weather(
        &self,
        time: f64,
        weather: Option<crate::weather::WeatherSample>,
    ) -> Result<[f32; 3]> {
        Ok(self.inlet_wind(time, weather)?.velocity)
    }

    /// The prevailing wind and the travelling gust seen on the water.
    pub fn inlet_wind(
        &self,
        time: f64,
        weather: Option<crate::weather::WeatherSample>,
    ) -> Result<crate::flock::Wind> {
        self.context.with(|js| {
            let wind: Function = js.globals().get("flockWind")?;
            let values: Vec<f32> = match weather.or_else(|| self.front(time)) {
                Some(air) => wind.call((time, air.wind, air.heading)),
                None => wind.call((time,)),
            }
            .catch(&js)
            .map_err(|error| anyhow!("sampling wind: {error}"))?;
            let [x, y, z, a, b, d, power]: [f32; 7] = values
                .try_into()
                .map_err(|_| anyhow!("invalid inlet wind"))?;
            Ok(crate::flock::Wind {
                velocity: [x, y, z],
                front: [a, b, d, power],
            })
        })
    }

    pub fn arrival(&self, shot: &Shot) -> Result<Option<Arrival>> {
        self.context.with(|js| {
            let compose: Function = js.eval(include_str!("../script/arrival.js"))?;
            let text: String = compose
                .call((serde_json::to_string(shot)?,))
                .catch(&js)
                .map_err(|error| anyhow!("planning the first crossing: {error}"))?;
            Ok(serde_json::from_str(&text)?)
        })
    }

    /// Read the moments of ordinary flight on the same clock as the scene.
    /// The player can ask for a guide without steering or rendering a frame.
    pub fn spectacle_frames(
        &self,
        moment: f64,
        locked: bool,
        exclude: &[Spectacle],
        seconds: f64,
        fps: u32,
    ) -> Result<Vec<(Spectacle, u32)>> {
        ensure!(
            moment.abs() < 1e10 && (0.0..=1200.0).contains(&seconds) && fps > 0,
            "invalid range for the flight guide"
        );
        let request = serde_json::json!({
            "moment": moment, "seconds": seconds, "fps": fps,
            "locked": locked, "exclude": exclude, "observer": self.observer,
        });
        self.context.with(|js| {
            let choose: Function = js.eval(include_str!("../script/moments.js"))?;
            let text: String = choose
                .call((request.to_string(),))
                .catch(&js)
                .map_err(|error| anyhow!("reading the flight guide: {error}"))?;
            Ok(serde_json::from_str(&text)?)
        })
    }

    pub fn scene(&self, shot: &Shot) -> Result<Scene> {
        self.scene_with_weather(shot, None)
    }

    pub fn scene_with_weather(
        &self,
        shot: &Shot,
        weather: Option<crate::weather::WeatherSample>,
    ) -> Result<Scene> {
        #[derive(Serialize)]
        struct Request<'a> {
            #[serde(flatten)]
            shot: &'a Shot,
            #[serde(skip_serializing_if = "Option::is_none")]
            weather: Option<crate::weather::WeatherSample>,
            #[serde(skip_serializing_if = "Option::is_none")]
            observer: Option<[f64; 2]>,
        }
        self.context.with(|js| {
            let sample: Function = js.globals().get("sample")?;
            let draw = |weather| -> Result<Scene> {
                let text: String = sample
                    .call((serde_json::to_string(&Request {
                        shot,
                        weather,
                        observer: self.observer.filter(|_| shot.cue.is_none()),
                    })?,))
                    .catch(&js)
                    .map_err(|error| anyhow!("sampling flight: {error}"))?;
                Ok(serde_json::from_str(&text)?)
            };
            let scene = draw(weather.or_else(|| self.front(shot.time)))?;
            // The score owns the Stillness curve. Only while that curve
            // bends time do we need to resample the sky on the bank's clock.
            if scene.air_time != shot.time
                && weather.is_none()
                && let Some(air) = self.front(scene.air_time)
            {
                return draw(Some(air));
            }
            Ok(scene)
        })
    }
}

#[derive(Deserialize)]
pub struct Schedule {
    pub cues: std::collections::BTreeMap<char, String>,
    pub light: std::collections::BTreeMap<String, f64>,
}

impl Schedule {
    pub fn cue_moment(&self, cue: &str) -> Result<f64> {
        ensure!(
            self.cues.values().any(|name| name == cue),
            "unknown cue {cue}, choose from {}",
            self.cues.values().cloned().collect::<Vec<_>>().join(", ")
        );
        Ok(self.light.get(cue).copied().unwrap_or(691.))
    }
}

impl World {
    pub fn schedule(&self) -> Result<Schedule> {
        self.context.with(|js| {
            let text: String = js
                .eval("schedule()")
                .catch(&js)
                .map_err(|error| anyhow!("reading cues: {error}"))?;
            Ok(serde_json::from_str(&text)?)
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::weather::WeatherState;

    fn shot(cue: Option<&str>, moment: f64, elapsed: f64) -> Shot {
        Shot {
            width: 1920,
            height: 1080,
            moment,
            time: moment + elapsed,
            cue: cue.map(String::from),
            seed: 9801,
            locked: false,
            natural: false,
            exclude: vec![],
            reduced: false,
            dim: false,
            wall: None,
            portrait_area: None,
            limit: 8192,
        }
    }

    fn without_spectacles(world: &World, shot: &Shot) -> [Scene; 2] {
        [false, true].map(|reduced| {
            let request = Shot {
                natural: !reduced,
                reduced,
                ..shot.clone()
            };
            let scene = world.scene(&request).unwrap();
            assert!(!scene.flocks.is_empty());
            for band in &scene.flocks {
                assert_eq!(band["uWind"][1], 0);
                assert_ne!(band["uShape"][0], 7); // The Last Bird's retreat and return
            }
            for key in ["uShaft", "uBreach", "uInversion"] {
                assert_eq!(scene.common[key], serde_json::json!([0, 0, 0, 0]));
            }
            assert_eq!(scene.common["uOrbit"][2], 0);
            assert_eq!(scene.common["uOrbit"][3], 0);
            assert_eq!(scene.common["uStill"], 0);
            assert_eq!(scene.common["uSilence"], 0);
            scene
        })
    }

    #[test]
    fn spectacles_arrive_on_the_inlet_clock_and_on_cue_unless_disabled() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for (name, kind, clock, lead) in [
            ("great", 1, 166582.407, 9.6),
            ("eclipse", 5, 3293.355, 9.6),
            ("passage", 3, 165956.979, 9.6),
            ("plume", 2, 166143.473, 9.6),
            ("still", 4, 166356.896, 9.6),
            ("inversion", 6, 167054.466, 9.6),
            ("leviathan", 7, 11450.842, 23.8),
            ("awakening", 8, 39039.425, 22.4),
        ] {
            let moment = if name == "eclipse" { 7632. } else { 691. };
            for request in [shot(None, clock, 0.), shot(Some(name), moment, lead)] {
                let scene = world.scene(&request).unwrap();
                assert!(
                    scene.flocks.iter().any(|band| {
                        band["uWind"][1] == kind && band["uBand"][0].as_f64().unwrap().abs() < 0.001
                    }),
                    "{name} at {}",
                    request.time
                );
                if name == "eclipse" {
                    assert!(scene.common["uOrbit"][3].as_f64().unwrap() > 0.98);
                }
                if name == "passage" {
                    assert_eq!(scene.common["uShaft"][0], 1);
                    assert!(!scene.cast.is_empty());
                }
                without_spectacles(&world, &request);
                without_spectacles(
                    &world,
                    &Shot {
                        locked: true,
                        ..request
                    },
                );
            }
        }
    }

    #[test]
    fn the_ordinary_flight_draws_each_figure_at_the_guides_frame() -> Result<()> {
        let world = World::from_tracks(&vec![0; 246348])?;
        let mut found = std::collections::BTreeSet::new();
        for start in [165900., 170264., 11000., 38950.] {
            for locked in [false, true] {
                let marks = world.spectacle_frames(start, locked, &[], 1200., 30)?;
                for (name, frame) in marks {
                    let request = Shot {
                        locked,
                        ..shot(None, start, f64::from(frame) / 30.)
                    };
                    let scene = world.scene(&request)?;
                    let kind = match name {
                        Spectacle::Great => 1,
                        Spectacle::Plume => 2,
                        Spectacle::Passage => 3,
                        Spectacle::Still => 4,
                        Spectacle::Eclipse => 5,
                        Spectacle::Inversion => 6,
                        Spectacle::Leviathan => 7,
                        Spectacle::Awakening => 8,
                        Spectacle::Last => {
                            assert!(!locked && scene.vigil.is_some());
                            assert_eq!(scene.common["uSilence"], 1);
                            found.insert(name);
                            continue;
                        }
                    };
                    assert!(
                        scene.flocks.iter().any(|band| {
                            band["uWind"][1] == kind
                                && band["uBand"][0].as_f64().unwrap().abs() < 0.01667
                        }),
                        "{name:?} at {}",
                        request.time
                    );
                    found.insert(name);
                }
            }
        }
        assert_eq!(found.len(), 9);
        Ok(())
    }

    #[test]
    fn disabling_a_spectacle_also_releases_its_visitors_and_camera() {
        // Put the recorded visitor in view without needing the external tracks asset.
        let mut tracks = vec![0; 246348];
        for pose in tracks.as_chunks_mut::<{ 9 * 4 }>().0 {
            pose[4..8].copy_from_slice(&10_f32.to_le_bytes());
            pose[8..12].copy_from_slice(&6_f32.to_le_bytes());
        }
        let world = World::from_tracks(&tracks).unwrap();
        let visitor = |scene: &Scene| scene.cast.iter().any(|bird| bird["uPassing"][0] == 0);
        for request in [
            shot(None, 166171.602, 0.), // The Feather's trailing visitor
            shot(None, 166356.829, 0.), // The Stillness
            shot(Some("still"), 691., 9.6),
            shot(Some("encounter"), 691., 34.3),
        ] {
            assert!(visitor(&world.scene(&request).unwrap()), "{request:?}");
            for scene in without_spectacles(&world, &request) {
                assert!(!visitor(&scene), "{request:?}");
                assert_eq!(scene.common["uFocus"][0], 0);
            }
        }
        // Encounter also stages a low family crossing after the close pass.
        let skim = shot(Some("encounter"), 691., 77.71);
        assert!(!world.scene(&skim).unwrap().cast.is_empty());
        for scene in without_spectacles(&world, &skim) {
            assert!(scene.cast.is_empty());
        }
        // A glide unrelated to a formation belongs in ordinary flight.
        let [natural, gentle] = without_spectacles(&world, &shot(None, 166843.896, 0.));
        assert!(visitor(&natural) && !visitor(&gentle));
    }

    #[test]
    fn the_last_bird_cannot_empty_the_inlet_or_direct_a_departure_when_disabled() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for request in [shot(None, 166716.322, 0.), shot(Some("last"), 1091., 30.8)] {
            let normal = world.scene(&request).unwrap();
            assert_eq!(normal.common["uSilence"], 1);
            assert!(normal.flocks.is_empty() && normal.vigil.is_some());
            for offset in [-28., -7., 0.35, 29.] {
                let frame = Shot {
                    time: request.time + offset,
                    ..request.clone()
                };
                let [natural, gentle] = without_spectacles(&world, &frame);
                assert!(natural.vigil.is_none());
                if frame.cue.is_some() {
                    assert_eq!(gentle.vigil.unwrap()["uReach"][0], 0);
                } else {
                    assert!(gentle.vigil.is_none());
                }
            }
        }
    }

    #[test]
    fn inlet_wind_and_the_stillness_clock_reach_the_steering_bank() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let shot = shot(Some("still"), 691., 9.6);
        let a = world.scene(&shot).unwrap();
        let b = world
            .scene(&Shot {
                time: shot.time + 0.5,
                ..shot.clone()
            })
            .unwrap();
        assert_eq!(a.air_time, b.air_time);
        assert_eq!(a.bank.fade, 0.);
        let ordinary = world
            .scene(&Shot {
                natural: true,
                time: shot.time + 0.5,
                ..shot.clone()
            })
            .unwrap();
        assert_eq!(ordinary.air_time, shot.time + 0.5);
        let wind = world.wind(ordinary.air_time).unwrap();
        assert!(
            (wind[0] - 2. * ordinary.common["uCoast"][2].as_f64().unwrap() as f32).abs() < 0.0001
        );
    }

    #[test]
    fn cycle_water_and_wind_follow_the_flock_through_the_stillness() {
        let world = World::from_tracks(&vec![0; 246348])
            .unwrap()
            .for_cycle(crate::cycle::Cycle::new(9801, 160, 691.));
        let mut previous = None;
        for t in [9.6, 10.1] {
            let scene = world.scene(&shot(Some("still"), 691., t)).unwrap();
            let wind = world.inlet_wind(scene.air_time, None).unwrap();
            for (i, value) in wind.front.into_iter().enumerate() {
                assert!(
                    (scene.common["uGustFront"][i].as_f64().unwrap() - f64::from(value)).abs()
                        < 1e-5
                );
            }
            let front = (
                scene.air_time,
                scene.common["uCoast"].clone(),
                scene.common["uLight"].clone(),
            );
            if let Some(last) = previous {
                assert_eq!(last, front);
            }
            previous = Some(front);
        }
    }

    #[test]
    fn the_gust_reaches_the_water_and_the_birds_on_the_same_clock() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let front = WeatherState::climate(9801, 0).sample();
        for weather in [None, Some(front)] {
            for time in [-145.2, 0., 691., 165900., 383626., 9_999_999_999.] {
                let scene = world
                    .scene_with_weather(&shot(None, time, 0.), weather)
                    .unwrap();
                let wind = world.inlet_wind(scene.air_time, weather).unwrap();
                let sky = &scene.common["uGustFront"];
                for (i, value) in wind.front.into_iter().enumerate() {
                    assert!((sky[i].as_f64().unwrap() - f64::from(value)).abs() < 1e-5);
                }
            }
        }
    }

    #[test]
    fn gusts_share_the_water_clock_and_keep_the_front_heading() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut air = WeatherState::climate(9801, 0).sample();
        air.wind = 0.7;
        for heading in [0., 0.67, 2.58, 5.3] {
            air.heading = heading;
            for time in [-898.2, 0., 123.45, 383600., 9_999_999_999.] {
                let scene = world
                    .scene_with_weather(&shot(None, time, 0.), Some(air))
                    .unwrap();
                let gust = scene.common["uAir"][3].as_f64().unwrap() as f32;
                let line = (gust - 0.12 - air.wind * 0.67 - air.rain * 0.08) / 0.23;
                let [x, y, z] = world.wind_with_weather(scene.air_time, Some(air)).unwrap();
                assert!((x.hypot(y) - air.wind * (1.5 + line)).abs() < 1e-5);
                assert!((x * heading.sin() - y * heading.cos()).abs() < 1e-5);
                assert!(x * heading.cos() + y * heading.sin() > 0.);
                assert_eq!(z, 0.);
            }
        }
        air.wind = 0.;
        assert_eq!(world.wind_with_weather(691., Some(air)).unwrap(), [0.; 3]);
    }

    #[test]
    fn only_the_extra_bank_fades_around_each_formation() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for (name, lead) in [
            ("great", 9.6),
            ("eclipse", 9.6),
            ("passage", 9.6),
            ("plume", 9.6),
            ("inversion", 9.6),
            ("leviathan", 23.8),
            ("awakening", 22.4),
        ] {
            let approach = if name == "great" { -10. } else { -18. };
            for (offset, fade) in [
                (-18., 0.),
                (approach, 0.),
                ((approach - 4.) / 2., 0.5),
                (-4., 1.),
                (0., 1.),
                (4., 1.),
                (11., 0.5),
                (18., 0.),
            ] {
                let shot = shot(Some(name), 691., lead + offset);
                let scene = world.scene(&shot).unwrap();
                assert!((scene.bank.fade - fade).abs() < 1e-6, "{name} at {offset}");
                if fade > 0. && fade < 1. {
                    assert_eq!(scene.bank.returning, offset > 0.);
                    assert_eq!(scene.bank.approach != 0., name == "great" && offset < 0.);
                }
                assert_eq!(scene.common["uSilence"], 0);
                let natural = world
                    .scene(&Shot {
                        natural: true,
                        ..shot
                    })
                    .unwrap();
                assert_eq!(natural.bank.fade, 0.);
                assert!(!natural.bank.returning);
                assert_eq!(natural.bank.approach, 0.);
            }
        }
    }

    #[test]
    fn the_sweep_follows_the_incoming_wing_from_either_shore() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for (seed, direction) in [(9801, -1.), (5, 1.)] {
            for locked in [false, true] {
                let scene = world
                    .scene(&Shot {
                        seed,
                        locked,
                        ..shot(Some("great"), 691., 2.6)
                    })
                    .unwrap();
                assert_eq!(scene.bank.approach, direction);
                assert_eq!(scene.bank.fade, 0.5);
            }
        }
    }

    #[test]
    fn the_player_samples_one_weather_front_without_altering_the_study() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let shot = Shot {
            locked: true,
            ..shot(Some("great"), 691., 9.6)
        };
        let reference = world.scene(&shot).unwrap();
        let weather = WeatherState::climate(9801, 0).sample();
        let live = world.scene_with_weather(&shot, Some(weather)).unwrap();
        for (name, lane, expected) in [
            ("uSun", 3, weather.cover),
            ("uLight", 2, weather.rain),
            ("uCoast", 0, weather.wetness),
            ("uCoast", 2, weather.wind * weather.heading.cos()),
        ] {
            let actual = live.common[name][lane].as_f64().unwrap() as f32;
            assert!((actual - expected).abs() < 1e-5);
        }
        assert_ne!(reference.common["uSun"], live.common["uSun"]);
        assert_eq!(reference.common, world.scene(&shot).unwrap().common);
    }
}
