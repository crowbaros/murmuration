//! A portable starting point for a new flight. No desktop or checkpoint state.
use crate::{
    bookmark,
    options::{Options, time},
    season::{Front, WORLD},
    sky::Sky,
    world::Schedule,
};
use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::sync::OnceLock;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Opening {
    version: u8,
    world: String,
    pack: String,
    flight: String,
    seed: u32,
    // Keep the exact decimal even when the director chose the cue’s light.
    moment_s: String,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    calendar: bool,
    weather: Front,
    flock: u32,
    cue: Option<String>,
    locked: bool,
    gentle: bool,
    natural: bool,
    dim: bool,
}

fn flight() -> &'static str {
    static DIGEST: OnceLock<String> = OnceLock::new();
    DIGEST.get_or_init(|| {
        let mut hash = Sha256::new();
        hash.update(bookmark::scene());
        // Study bookmarks predate steering and steady weather. Include those
        // inputs here without changing the identity of an earlier study.
        hash.update(include_bytes!("flock.rs"));
        hash.update(include_bytes!("live.rs"));
        hash.update(include_bytes!("season.rs"));
        hash.update(include_bytes!("sky.rs"));
        format!("{:x}", hash.finalize())
    })
}

impl Opening {
    pub fn new(options: &Options, pack: &str, schedule: &Schedule) -> Result<Self> {
        ensure!(
            options.sky != Some(Sky::Local),
            "a private sky cannot be shared"
        );
        let cue_light = options
            .cue
            .as_deref()
            .map(|c| schedule.cue_moment(c))
            .transpose()?;
        let moment = options
            .moment
            .or(cue_light)
            .context("choose an opening light")?;
        Ok(Self {
            version: 2,
            world: WORLD.into(),
            pack: pack.into(),
            flight: flight().into(),
            seed: options.seed,
            moment_s: moment.to_string(),
            calendar: options.sky == Some(Sky::Fjord),
            weather: options.weather.context("choose a steady weather front")?,
            flock: options.flock,
            cue: options.cue.clone(),
            locked: options.locked,
            gentle: options.gentle,
            natural: options.natural,
            dim: options.dim,
        })
    }

    pub fn decode(bytes: &[u8], pack: &str) -> Result<Self> {
        let entry: Self = serde_json::from_slice(bytes).context("reading Studio scene")?;
        ensure!(
            entry.version == 2 && entry.world == WORLD,
            "unknown Studio scene"
        );
        ensure!(entry.pack == pack, "scene requires another Fjord pack");
        ensure!(
            entry.flight == flight(),
            "scene requires another flight build"
        );
        ensure!(
            entry.flock as usize <= fjord::flock::STAGGER_ABOVE,
            "scene exceeds the steering limit"
        );
        Ok(entry)
    }

    pub fn restore(self, options: &mut Options) -> Result<()> {
        ensure!(
            options.bookmarks.is_none(),
            "a Studio flight cannot save study bookmarks"
        );
        let moment = time(&self.moment_s)?;
        ensure!(
            (moment + options.at).abs() < 1e10,
            "scene time out of range"
        );
        options.moment = Some(moment);
        options.sky = self.calendar.then_some(Sky::Fjord);
        options.cue = self.cue;
        options.seed = self.seed;
        options.weather = Some(self.weather);
        options.flock = self.flock;
        options.locked |= self.locked;
        options.gentle |= self.gentle;
        options.natural |= self.natural;
        options.dim |= self.dim;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{flight::Flight, world::World};
    use clap::Parser;
    use serde_json::json;

    #[test]
    fn only_the_fictional_calendar_can_make_a_round_trip() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let mut opts = Options::try_parse_from([
            "fjord",
            "scene",
            "--sky",
            "fjord",
            "--moment",
            "5376900.125",
            "--weather",
            "fair",
        ])
        .unwrap();
        let entry = Opening::new(&opts, "pack", &schedule).unwrap();
        let original = serde_json::to_value(entry).unwrap();
        assert_eq!(original["calendar"], true);
        assert_eq!(original.as_object().unwrap().len(), 14);
        let restore = |data| {
            let bytes = serde_json::to_vec(&data)?;
            let mut options = Options::try_parse_from(["fjord", "watch"])?;
            Opening::decode(&bytes, "pack")?.restore(&mut options)?;
            options.check()?;
            Ok::<_, anyhow::Error>(options)
        };
        let restored = restore(original.clone()).unwrap();
        assert_eq!(restored.sky, Some(Sky::Fjord));
        assert_eq!(restored.moment, opts.moment);
        for (key, value) in [
            ("calendar", json!("local")),
            ("observer", json!([0, 0])),
            ("cue", json!("great")),
            ("moment_s", json!("2335219200")),
        ] {
            let mut invalid = original.clone();
            invalid[key] = value;
            assert!(restore(invalid).is_err());
        }
        opts.sky = Some(Sky::Local);
        assert!(Opening::new(&opts, "pack", &schedule).is_err());
    }

    #[test]
    fn the_same_opening_reaches_the_same_turn_without_carrying_playback_choices() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        for light in [["--moment", "386529.55"], ["--cue", "eclipse"]] {
            let mut opts = Options::try_parse_from([
                "fjord",
                "scene",
                "--weather",
                "clearing",
                "--seed",
                "4294967295",
                "--flock",
                "32",
                "--locked",
                light[0],
                light[1],
            ])
            .unwrap();
            opts.check().unwrap();
            let opening = Opening::new(&opts, "pack", &schedule).unwrap();
            let bytes = serde_json::to_vec_pretty(&opening).unwrap();
            let fields = serde_json::to_value(&opening).unwrap();
            assert_eq!(fields.as_object().unwrap().len(), 13);
            for key in [
                "version", "world", "pack", "flight", "seed", "moment_s", "weather", "flock",
                "cue", "locked", "gentle", "natural", "dim",
            ] {
                assert!(fields.get(key).is_some());
            }
            let mut restored = Options::try_parse_from([
                "fjord",
                "still",
                "--replay",
                "flight.json",
                "--from-launch",
                "--at",
                "19.5",
            ])
            .unwrap();
            Opening::decode(&bytes, "pack")
                .unwrap()
                .restore(&mut restored)
                .unwrap();
            restored.check().unwrap();
            opts.task = crate::options::Task::Still;
            opts.at = 19.5;
            opts.from_launch = true;
            let picture = |opts: &Options| {
                let mut flight = Flight::new(opts, &world, 8192).unwrap();
                let shot = flight.picture([1920, 1080], 0.);
                let scene = flight.scene(&world, &shot).unwrap();
                assert!(!flight.instances().is_empty());
                (scene.common, scene.flocks, flight.instances().to_vec())
            };
            assert_eq!(picture(&restored), picture(&opts));
            let mut watch = Options::try_parse_from([
                "fjord",
                "watch",
                "--replay",
                "flight.json",
                "--dim",
                "--gentle",
                "--natural",
            ])
            .unwrap();
            Opening::decode(&bytes, "pack")
                .unwrap()
                .restore(&mut watch)
                .unwrap();
            watch.check().unwrap();
            assert!(watch.dim && watch.gentle && watch.natural && watch.locked);
            assert!(!watch.audio && !watch.fullscreen && !watch.paused && !watch.span);
            assert!(watch.state.is_none());
        }
    }

    #[test]
    fn reject_incompatible_unbounded_or_private_fields() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let mut opts =
            Options::try_parse_from(["fjord", "scene", "--moment", "691", "--weather", "fair"])
                .unwrap();
        let schedule = world.schedule().unwrap();
        let entry = Opening::new(&opts, "pack", &schedule).unwrap();
        let original = serde_json::to_value(entry).unwrap();
        for (key, value) in [
            ("version", json!(3)),
            ("pack", json!("different")),
            ("world", json!("another")),
            ("flight", json!("older")),
            ("weather", json!("persistent")),
            ("flock", json!(8193)),
            ("seed", json!(-1)),
            ("dim", json!(1)),
            ("moment_s", json!("NaN")),
            ("moment_s", json!("10000000000")),
            ("moment_s", json!(null)),
            ("cue", json!("unknown")),
            ("state", json!("local")),
            ("output", json!("file")),
            ("audio", json!(true)),
            ("agent", json!(true)),
        ] {
            let mut record = original.clone();
            record[key] = value;
            let bytes = serde_json::to_vec(&record).unwrap();
            let mut watch = Options::try_parse_from(["fjord", "watch"]).unwrap();
            assert!(
                Opening::decode(&bytes, "pack")
                    .and_then(|entry| entry.restore(&mut watch))
                    .and_then(|()| Opening::new(&watch, "pack", &schedule))
                    .is_err(),
                "{key}"
            );
        }
        opts.cue = Some("unknown".into());
        assert!(Opening::new(&opts, "pack", &schedule).is_err());
    }
}
