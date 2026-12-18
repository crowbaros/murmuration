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
        let tracks = pack.get("tracks.bin")?;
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
        self.0.with(|js| {
            let sample: Function = js.globals().get("sample")?;
            let text: String = sample
                .call((serde_json::to_string(shot)?,))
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
