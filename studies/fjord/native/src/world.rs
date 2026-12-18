use crate::pack::Pack;
use anyhow::{Result, anyhow, ensure};
use rquickjs::{CatchResultExt, Context, Function, Runtime, TypedArray};
use serde::{Deserialize, Serialize};
use serde_json::Value;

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
    pub reduced: bool,
    pub dim: bool,
    pub wall: Option<[u32; 6]>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub portrait_area: Option<[u32; 4]>,
    pub limit: u32,
}

#[derive(Deserialize)]
pub struct Scene {
    #[serde(skip)]
    pub cloud_step: u32,
    pub framed: bool,
    pub common: Value,
    pub flocks: Vec<Value>,
    pub cast: Vec<Value>,
    pub trees: Option<Vec<Value>>,
    pub vigil: Option<Value>,
    pub lens: Option<Value>,
}

pub struct World(Context);

impl World {
    pub fn new(pack: &Pack) -> Result<Self> {
        Self::from_tracks(pack.get("tracks.bin")?)
    }

    fn from_tracks(tracks: &[u8]) -> Result<Self> {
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
        Ok(Self(ctx))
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
        }
        self.0.with(|js| {
            let sample: Function = js.globals().get("sample")?;
            let text: String = sample
                .call((serde_json::to_string(&Request { shot, weather })?,))
                .catch(&js)
                .map_err(|error| anyhow!("sampling flight: {error}"))?;
            Ok(serde_json::from_str(&text)?)
        })
    }
}

#[derive(Deserialize)]
pub struct Schedule {
    pub cues: std::collections::BTreeMap<char, String>,
    pub light: std::collections::BTreeMap<String, f64>,
}

impl World {
    pub fn schedule(&self) -> Result<Schedule> {
        self.0.with(|js| {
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

    #[test]
    fn the_player_samples_one_weather_front_without_altering_the_study() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let shot = Shot {
            width: 1920,
            height: 1080,
            moment: 691.,
            time: 700.6,
            cue: Some("great".into()),
            seed: 9801,
            locked: true,
            natural: false,
            reduced: false,
            dim: false,
            wall: None,
            portrait_area: None,
            limit: 8192,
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
