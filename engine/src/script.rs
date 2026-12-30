//! The only door into the JavaScript choreography.
//!
//! Requests and replies are JSON or plain numbers. The script has no host
//! functions, files or network. QuickJS still offers a clock and a random
//! source, and the tests reject a script that reads either, so every result
//! depends only on its arguments. The bytes of flight.js are part of the
//! identity of saved scenes. Any change to them changes that identity.
use crate::{
    flock::Wind,
    weather::WeatherSample,
    world::{Arrival, Scene, Schedule, Shot, Spectacle},
};
use anyhow::{Result, anyhow, ensure};
use rquickjs::{CatchResultExt, Context, Function, Runtime, TypedArray};
use serde::Serialize;

/// A clone shares the compiled choreography and its memory limit.
#[derive(Clone)]
pub(crate) struct Script {
    context: Context,
}

impl Script {
    pub(crate) fn new(tracks: &[u8]) -> Result<Self> {
        ensure!(tracks.len() == 246348, "incompatible flight tracks");
        ensure!(
            tracks
                .as_chunks::<4>()
                .0
                .iter()
                .all(|v| f32::from_le_bytes(*v).is_finite()),
            "invalid flight path"
        );
        Self::load(Self::engine()?, tracks)
    }

    fn engine() -> Result<Context> {
        let rt = Runtime::new()?;
        rt.set_memory_limit(64 * 1024 * 1024);
        Ok(Context::full(&rt)?)
    }

    fn load(ctx: Context, tracks: &[u8]) -> Result<Self> {
        ctx.with(|js| -> Result<()> {
            js.globals()
                .set("trackBytes", TypedArray::new_copy(js.clone(), tracks)?)?;
            js.eval::<(), _>(include_str!(concat!(env!("OUT_DIR"), "/flight.js")))
                .catch(&js)
                .map_err(|error| anyhow!("loading choreography: {error}"))
        })?;
        Ok(Self { context: ctx })
    }

    /// Compose one frame of the flight.
    pub(crate) fn sample(
        &self,
        shot: &Shot,
        weather: Option<WeatherSample>,
        observer: Option<[f64; 2]>,
    ) -> Result<Scene> {
        Ok(serde_json::from_str(
            &self.sample_text(shot, weather, observer)?,
        )?)
    }

    fn sample_text(
        &self,
        shot: &Shot,
        weather: Option<WeatherSample>,
        observer: Option<[f64; 2]>,
    ) -> Result<String> {
        #[derive(Serialize)]
        struct Request<'a> {
            #[serde(flatten)]
            shot: &'a Shot,
            #[serde(skip_serializing_if = "Option::is_none")]
            weather: Option<WeatherSample>,
            #[serde(skip_serializing_if = "Option::is_none")]
            observer: Option<[f64; 2]>,
        }
        self.context.with(|js| {
            let sample: Function = js.globals().get("sample")?;
            sample
                .call((serde_json::to_string(&Request {
                    shot,
                    weather,
                    observer,
                })?,))
                .catch(&js)
                .map_err(|error| anyhow!("sampling flight: {error}"))
        })
    }

    /// The wind over the inlet, from the given weather or the script's own.
    pub(crate) fn wind(&self, time: f64, weather: Option<WeatherSample>) -> Result<Wind> {
        self.context.with(|js| {
            let wind: Function = js.globals().get("flockWind")?;
            let values: Vec<f32> = match weather {
                Some(air) => wind.call((time, air.wind, air.heading)),
                None => wind.call((time,)),
            }
            .catch(&js)
            .map_err(|error| anyhow!("sampling wind: {error}"))?;
            let [x, y, z, a, b, d, power]: [f32; 7] = values
                .try_into()
                .map_err(|_| anyhow!("invalid inlet wind"))?;
            Ok(Wind {
                velocity: [x, y, z],
                front: [a, b, d, power],
            })
        })
    }

    /// The cues and the light each one asks for.
    pub(crate) fn schedule(&self) -> Result<Schedule> {
        self.context.with(|js| {
            let text: String = js
                .eval("schedule()")
                .catch(&js)
                .map_err(|error| anyhow!("reading cues: {error}"))?;
            Ok(serde_json::from_str(&text)?)
        })
    }

    /// A flock to cross the opening view, if there is room for one.
    pub(crate) fn arrival(&self, shot: &Shot) -> Result<Option<Arrival>> {
        self.context.with(|js| {
            let compose: Function = js.eval(include_str!("../script/arrival.js"))?;
            let text: String = compose
                .call((serde_json::to_string(shot)?,))
                .catch(&js)
                .map_err(|error| anyhow!("planning the first crossing: {error}"))?;
            Ok(serde_json::from_str(&text)?)
        })
    }

    /// The spectacles in a stretch of ordinary flight and their frames.
    pub(crate) fn moments(
        &self,
        moment: f64,
        locked: bool,
        exclude: &[Spectacle],
        observer: Option<[f64; 2]>,
        seconds: f64,
        fps: u32,
    ) -> Result<Vec<(Spectacle, u32)>> {
        let request = serde_json::json!({
            "moment": moment, "seconds": seconds, "fps": fps,
            "locked": locked, "exclude": exclude, "observer": observer,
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
}

#[cfg(test)]
mod tests;
