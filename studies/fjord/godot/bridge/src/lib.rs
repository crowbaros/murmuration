mod presentation;

use anyhow::{Context, Result};
use fjord::{
    director::{Director, geometry, inventory, picture},
    frame::UNIFORM_BYTES,
    mesh::{self, Models},
    pack::Pack,
    world::World,
};
use godot::prelude::*;
use serde_json::json;
use std::path::Path;

struct Bridge;

#[gdextension]
unsafe impl ExtensionLibrary for Bridge {}

#[derive(GodotClass)]
#[class(init,base=RefCounted)]
struct FjordFlight {
    observer: Option<presentation::Observer>,
    world: Option<World>,
    pack: Option<Pack>,
    director: Option<Director>,
    models: Models,
    parameters: PackedByteArray,
}

fn checked<T: Default>(result: Result<T>) -> T {
    match result {
        Ok(item) => item,
        Err(e) => {
            godot_error!("Fjord: {e:#}");
            T::default()
        }
    }
}

impl FjordFlight {
    fn load(&mut self, path: &str) -> Result<GString> {
        let pack = Pack::open(Path::new(path))?;
        self.models = mesh::load(&pack)?;
        let world = World::new(&pack)?;
        let mut meta = inventory(&self.models, &pack.hash);
        meta["cues"] = json!(world.schedule()?.cues);
        self.world = Some(world);
        self.pack = Some(pack);
        Ok(GString::from(&meta.to_string()))
    }

    fn texture(&self, name: &str) -> Result<PackedByteArray> {
        let pack = self.pack.as_ref().context("no pack")?;
        Ok(PackedByteArray::from(picture(pack, name)?.as_slice()))
    }

    fn plan(&mut self, at: f64) -> Result<GString> {
        let plan = self
            .director
            .as_ref()
            .context("missing direction")?
            .plan(self.world.as_ref().context("missing world")?, at)?;
        self.parameters.resize(plan.draws * UNIFORM_BYTES);
        plan.write_uniforms(self.parameters.as_mut_slice())?;
        Ok(GString::from(&serde_json::to_string(&plan)?))
    }
}

#[godot_api]
impl FjordFlight {
    #[func]
    fn observe_window(&mut self, dir: GString) -> bool {
        checked((|| {
            self.observer = Some(presentation::Observer::open(Path::new(&dir.to_string()))?);
            Ok(true)
        })())
    }

    #[func]
    fn mark_frame(&mut self, at: f64, paths: i64) -> bool {
        checked((|| {
            let director = self.director.as_ref().context("missing flight")?;
            let observer = self.observer.as_mut().context("missing observer")?;
            let shot = &director.shot;
            observer.mark(shot.moment + at, [shot.width, shot.height], paths)?;
            Ok(true)
        })())
    }

    #[func]
    fn mark_camera(&mut self, at: f64, size: Vector2i) -> bool {
        checked((|| {
            let observer = self.observer.as_mut().context("missing observer")?;
            observer.mark(at, [size.x.try_into()?, size.y.try_into()?], 0)?;
            Ok(true)
        })())
    }

    #[func]
    fn finish_window(&mut self) -> bool {
        checked(
            self.observer
                .take()
                .map(presentation::Observer::finish)
                .transpose()
                .map(|_| true),
        )
    }

    #[func]
    fn open_pack(&mut self, path: GString) -> GString {
        checked(self.load(&path.to_string()))
    }

    #[func]
    fn direct(&mut self, settings: GString) -> bool {
        checked((|| {
            let world = self.world.as_ref().context("missing world")?;
            self.director = Some(Director::new(
                world,
                serde_json::from_str(&settings.to_string())?,
            )?);
            Ok(true)
        })())
    }

    #[func]
    fn moment(&self) -> f64 {
        self.director
            .as_ref()
            .map_or(0.0, |director| director.shot.moment)
    }

    #[func]
    fn picture(&self, name: GString) -> PackedByteArray {
        checked(self.texture(&name.to_string()))
    }

    #[func]
    fn geometry(&self, name: GString, group: i64, stream: i64) -> PackedByteArray {
        checked((|| {
            Ok(PackedByteArray::from(geometry(
                &self.models,
                &name.to_string(),
                usize::try_from(group)?,
                stream,
            )?))
        })())
    }

    #[func]
    fn release_geometry(&mut self) {
        self.models.clear();
    }

    #[func]
    fn sample(&mut self, at: f64) -> GString {
        checked(self.plan(at))
    }

    #[func]
    fn uniforms(&self) -> PackedByteArray {
        self.parameters.clone()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use fjord::{director::Stage, frame::Plan};

    #[test]
    fn opening_includes_reflections_and_multisampled_wings() {
        let meta = inventory(&Models::new(), "study");
        let variants = meta["pipelines"].as_array().unwrap();
        for key in [
            json!(["flight", "Solid", true, 1]),
            json!(["flight", "Over", true, 4]),
            json!(["birds", "Flat", false, 1]),
        ] {
            assert!(variants.contains(&key));
        }
        for key in variants {
            assert!(meta["formats"][key[0].as_str().unwrap()].is_array());
        }
    }

    #[test]
    fn flight_and_perch_expose_distinct_pose_streams() {
        let meta = inventory(&Models::new(), "study");
        let formats = &meta["formats"];
        let flight = formats["flight"].as_array().unwrap();
        let rest = formats["rest"].as_array().unwrap();
        assert_eq!(&rest[..flight.len()], flight);
        assert!(
            flight
                .iter()
                .all(|v| v["binding"] == 0 && v["stride"] == 28 && v["instance"] == false)
        );
        assert_eq!(rest.len(), flight.len() + 2);
        assert!(
            rest[flight.len()..]
                .iter()
                .all(|v| v["binding"] == 1 && v["stride"] == 12)
        );
    }

    #[test]
    fn each_flock_instance_keeps_the_same_key_in_light_and_shadow() {
        let meta = inventory(&Models::new(), "study");
        let formats = &meta["formats"];
        assert_eq!(formats["shadow"], formats["birds"]);
        for name in ["scouts", "birds", "shadow"] {
            let attrs = formats[name].as_array().unwrap();
            let key = attrs.iter().find(|a| a["location"] == 7).unwrap();
            assert_eq!(key["format"], "Float32x3");
            assert_eq!(key["binding"], 0);
            assert_eq!(key["instance"], true);
            assert_eq!(key["offset"], 40);
            assert_eq!(key["stride"], 52);
        }
    }

    #[test]
    #[ignore = "requires the exported scene in FJORD_PACK"]
    fn joined_views_share_the_same_flock_and_continue_past_the_cue() -> Result<()> {
        let file = std::env::var_os("FJORD_PACK").context("set FJORD_PACK")?;
        let pack = Pack::open(Path::new(&file))?;
        let world = World::new(&pack)?;
        let stage = |cue: &str, panels| Stage {
            width: 7680,
            height: 2160,
            seed: 9801,
            limit: 8192,
            moment: Some(590.0),
            cue: cue.to_owned(),
            locked: false,
            natural: false,
            gentle: false,
            dim: false,
            samples: 4,
            panels,
            portrait_area: None,
        };
        let joined = Director::new(
            &world,
            stage("gathering", vec![[0, 0, 3840, 2160], [3840, 0, 3840, 2160]]),
        )?;
        let whole = Director::new(&world, stage("gathering", vec![]))?;
        let spontaneous = Director::new(&world, stage("", vec![]))?;
        let bank = joined.plan(&world, 41.5)?;
        assert!(bank.paths >= 100_000);
        assert_eq!(bank.paths, whole.plan(&world, 41.5)?.paths);
        assert_eq!(bank.passes.iter().filter(|p| p.name == "uFlock").count(), 1);
        assert_eq!(bank.passes.iter().filter(|p| p.name == "output").count(), 2);
        for at in [600., 1200., 90000.] {
            let directed = whole.plan(&world, at)?;
            let ordinary = spontaneous.plan(&world, at)?;
            assert_eq!(
                serde_json::to_value(&directed)?,
                serde_json::to_value(&ordinary)?
            );
            let uniforms = |plan: Plan| {
                plan.passes
                    .into_iter()
                    .flat_map(|p| p.draws)
                    .map(|d| d.block.0)
            };
            assert!(uniforms(directed).eq(uniforms(ordinary)), "world time {at}");
        }
        assert!(joined.plan(&world, f64::NAN).is_err());
        Ok(())
    }
}
