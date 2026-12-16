mod observer;

use anyhow::{Context, Result, bail, ensure};
use fjord::{
    director::{Director, geometry, inventory, picture},
    frame::UNIFORM_BYTES,
    mesh::{self, Models},
    pack::Pack,
    world::World,
};
use std::{
    cell::RefCell,
    ffi::{CStr, c_char},
    path::Path,
};

#[derive(Default)]
struct Session {
    world: Option<World>,
    pack: Option<Pack>,
    director: Option<Director>,
    models: Models,
    data: Vec<u8>,
    uniforms: Vec<u8>,
}

#[repr(C)]
struct Reply {
    data: *const u8,
    length: i64,
    uniforms: *const u8,
    uniform_bytes: i64,
}

impl Session {
    fn act(&mut self, method: &str, text: &str, group: i32, stream: i32, at: f64) -> Result<()> {
        self.data.clear();
        self.uniforms.clear();
        match method {
            "open" => {
                *self = Self::default();
                let pack = Pack::open(Path::new(text))?;
                self.models = mesh::load(&pack)?;
                let world = World::new(&pack)?;
                let mut assets = inventory(&self.models, &pack.hash);
                assets["cues"] = serde_json::to_value(world.schedule()?.cues)?;
                self.data = serde_json::to_vec(&assets)?;
                self.world = Some(world);
                self.pack = Some(pack);
            }
            "picture" => self.data = picture(self.pack.as_ref().context("no pack")?, text)?,
            "geometry" => {
                self.data =
                    geometry(&self.models, text, group.try_into()?, stream.into())?.to_vec();
            }
            "release" => {
                self.models.clear();
                self.pack = None;
                self.data = Vec::new();
            }
            "direct" => {
                self.director = None;
                let world = self.world.as_ref().context("no world")?;
                let director = Director::new(world, serde_json::from_str(text)?)?;
                self.data = serde_json::to_vec(&director.shot.moment)?;
                self.director = Some(director);
            }
            "sample" => {
                let director = self.director.as_ref().context("no shot")?;
                let plan = director.plan(self.world.as_ref().context("no world")?, at)?;
                self.uniforms.resize(plan.draws * UNIFORM_BYTES, 0);
                plan.write_uniforms(&mut self.uniforms)?;
                serde_json::to_writer(&mut self.data, &plan)?;
            }
            "close" => *self = Self::default(),
            _ => bail!("unknown request"),
        }
        Ok(())
    }

    fn reply(&mut self, result: Result<()>) -> Reply {
        let success = result.is_ok();
        if let Err(error) = result {
            self.data = format!("{error:#}").into_bytes();
            self.uniforms.clear();
        }
        Reply {
            data: self.data.as_ptr(),
            length: self.data.len() as i64 * if success { 1 } else { -1 },
            uniforms: self.uniforms.as_ptr(),
            uniform_bytes: self.uniforms.len() as i64,
        }
    }
}

thread_local!(static SESSION: RefCell<Session> = RefCell::default());

#[unsafe(no_mangle)]
unsafe extern "C" fn fjord_call(
    method: *const c_char,
    text: *const c_char,
    group: i32,
    stream: i32,
    at: f64,
) -> Reply {
    SESSION.with_borrow_mut(|session| {
        let result = (|| {
            ensure!(!method.is_null() && !text.is_null(), "missing request");
            let method = unsafe { CStr::from_ptr(method) }.to_str()?;
            let text = unsafe { CStr::from_ptr(text) }.to_str()?;
            session.act(method, text, group, stream, at)
        })();
        session.reply(result)
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{Value, json};
    use std::ffi::CString;

    fn call(
        method: &str,
        text: &str,
        group: i32,
        stream: i32,
        at: f64,
    ) -> Result<(Vec<u8>, Vec<u8>)> {
        let op = CString::new(method)?;
        let arg = CString::new(text)?;
        let r = unsafe { fjord_call(op.as_ptr(), arg.as_ptr(), group, stream, at) };
        let bytes = unsafe { std::slice::from_raw_parts(r.data, r.length.unsigned_abs() as usize) };
        ensure!(r.length >= 0, "{}", std::str::from_utf8(bytes)?);
        let uniforms = unsafe { std::slice::from_raw_parts(r.uniforms, r.uniform_bytes as usize) };
        Ok((bytes.to_vec(), uniforms.to_vec()))
    }

    #[test]
    fn missing_input_returns_an_error_and_no_stale_frame() {
        let reply = unsafe { fjord_call(std::ptr::null(), c"".as_ptr(), 0, 0, 0.) };
        assert!(reply.length < 0);
        assert_eq!(reply.uniform_bytes, 0);
        for name in ["geometry", "picture", "direct", "sample", "other"] {
            assert!(call(name, "", 0, 0, 0.).is_err());
        }
    }

    #[test]
    #[ignore = "requires the exported scene in FJORD_PACK"]
    fn joined_flight_survives_release_of_source_assets() -> Result<()> {
        let file = std::env::var("FJORD_PACK")?;
        let (bytes, _) = call("open", &file, 0, 0, 0.)?;
        let meta: Value = serde_json::from_slice(&bytes)?;
        assert_eq!(meta["uniform_bytes"], UNIFORM_BYTES);
        assert_eq!(
            call("picture", "uWeather", 0, 0, 0.)?.0.len(),
            96usize.pow(3) * 2
        );
        assert_eq!(call("geometry", "school", 0, 0, 0.)?.0.len(), 38170 * 52);
        assert!(call("geometry", "school", 0, -2, 0.).is_err());
        call("release", "", 0, 0, 0.)?;
        assert!(call("geometry", "school", 0, 0, 0.).is_err());
        let shot = json!({
            "cue":"gathering", "moment":590, "seed":9801, "width":1920, "height":1080,
            "panels":[[0,0,817,1080],[817,0,1103,1080]], "limit":8192, "samples":4,
            "natural":false, "gentle":false, "dim":false, "locked":false
        });
        call("direct", &shot.to_string(), 0, 0, 0.)?;
        let frame = call("sample", "", 0, 0, 41.5)?;
        let plan: Value = serde_json::from_slice(&frame.0)?;
        assert_eq!(
            frame.1.len(),
            plan["draws"].as_u64().unwrap() as usize * UNIFORM_BYTES
        );
        assert!(plan["paths"].as_u64().unwrap() >= 100_000);
        assert_eq!(
            plan["passes"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|p| p["name"] == "output")
                .count(),
            2
        );
        assert_ne!(call("sample", "", 0, 0, 41.6)?.1, frame.1);
        assert_eq!(call("sample", "", 0, 0, 41.5)?, frame);
        let mut rest = shot.clone();
        rest["cue"] = json!("");
        rest["moment"] = json!(267);
        call("direct", &rest.to_string(), 0, 0, 0.)?;
        let centred = call("sample", "", 0, 0, 25.25)?;
        rest["portrait_area"] = json!([817, 90, 1103, 900]);
        call("direct", &rest.to_string(), 0, 0, 0.)?;
        assert!(call("sample", "", 0, 0, 25.25)?.1 != centred.1);
        for invalid in [[817, 90, 1104, 900], [817, 90, 0, 900]] {
            rest["portrait_area"] = json!(invalid);
            assert!(call("direct", &rest.to_string(), 0, 0, 0.).is_err());
            assert!(call("sample", "", 0, 0, 25.25).is_err());
        }
        assert!(call("direct", "{}", 0, 0, 0.).is_err());
        assert!(call("sample", "", 0, 0, 41.5).is_err());
        call("close", "", 0, 0, 0.)?;
        assert!(call("direct", &shot.to_string(), 0, 0, 0.).is_err());
        Ok(())
    }
}
