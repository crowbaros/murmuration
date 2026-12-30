use crate::{
    frame::SHADERS,
    options::{Options, Task, time},
    quality::Detail,
    world::Shot,
};
use anyhow::{Context, Result, bail, ensure};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File},
    io::{ErrorKind, Read, Write},
    os::unix::fs::{DirBuilderExt, OpenOptionsExt},
    path::Path,
    sync::OnceLock,
};

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Bookmark {
    version: u8,
    pack: String,
    scene: String,
    canvas: [u32; 2],
    #[serde(default, skip_serializing_if = "Option::is_none")]
    portrait_area: Option<[u32; 4]>,
    cue: Option<String>,
    seed: u32,
    origin_s: Option<String>,
    world_s: String,
    locked: bool,
    gentle: bool,
    dim: bool,
    natural: bool,
    detail: Detail,
    single_sample: bool,
}

pub fn scene() -> &'static str {
    static DIGEST: OnceLock<String> = OnceLock::new();
    DIGEST.get_or_init(|| {
        let mut hash = Sha256::new();
        hash.update(include_bytes!(concat!(env!("OUT_DIR"), "/flight.js")));
        for shader in SHADERS {
            hash.update(shader.vertex);
            hash.update(shader.fragment);
        }
        format!("{:x}", hash.finalize())
    })
}

/// Study bookmarks describe a particular view. Studio scenes describe a
/// fresh launch. Give both the same bounded, local-only input path.
pub fn restore(options: &mut Options, pack: &str) -> Result<()> {
    let Some(path) = &options.replay else {
        return Ok(());
    };
    let file = File::options()
        .read(true)
        .custom_flags(rustix::fs::OFlags::NONBLOCK.bits() as i32)
        .open(path)
        .context("opening scene file")?;
    ensure!(file.metadata()?.is_file(), "expected a regular scene file");
    let mut bytes = Vec::new();
    file.take(8193).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= 8192, "scene exceeds 8 KiB");
    #[derive(Deserialize)]
    struct Header {
        version: u8,
    }
    let header: Header = serde_json::from_slice(&bytes).context("reading scene version")?;
    match header.version {
        2 => crate::opening::Opening::decode(&bytes, pack)?.restore(options),
        1 if options.task == Task::Scene => bail!("choose a Studio scene to open in Studio"),
        1 => Bookmark::decode(&bytes, pack)?.restore(options),
        _ => bail!("unknown scene version"),
    }
}

impl Bookmark {
    pub fn new(picture: &Shot, detail: Detail, single_sample: bool, pack: &str) -> Self {
        Self {
            version: 1,
            pack: pack.into(),
            scene: scene().into(),
            canvas: [picture.width, picture.height],
            portrait_area: picture.portrait_area,
            cue: picture.cue.clone(),
            seed: picture.seed,
            origin_s: picture.cue.as_ref().map(|_| picture.moment.to_string()),
            world_s: picture.time.to_string(),
            locked: picture.locked,
            gentle: picture.reduced,
            dim: picture.dim,
            natural: picture.natural,
            detail,
            single_sample,
        }
    }

    pub fn save(&self, dir: &Path) -> Result<String> {
        let mut bytes = serde_json::to_vec_pretty(self)?;
        bytes.push(b'\n');
        fs::DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(dir)?;
        for n in 1..=999 {
            let name = format!("Fjord-{}-{n}.json", self.world_s);
            let path = dir.join(&name);
            let mut file = match File::options()
                .write(true)
                .create_new(true)
                .mode(0o600)
                .open(&path)
            {
                Ok(file) => file,
                Err(error) if error.kind() == ErrorKind::AlreadyExists => continue,
                Err(error) => return Err(error.into()),
            };
            file.write_all(&bytes)?;
            return Ok(name);
        }
        bail!("Too many bookmarks at the same instant")
    }

    fn decode(bytes: &[u8], pack: &str) -> Result<Self> {
        ensure!(bytes.len() <= 8192, "scene bookmark exceeds 8 KiB");
        let entry: Self = serde_json::from_slice(bytes).context("reading scene bookmark")?;
        ensure!(entry.version == 1, "unknown scene bookmark version");
        ensure!(entry.pack == pack, "bookmark requires another scene pack");
        ensure!(
            entry.scene == scene(),
            "bookmark requires another flight or shader build"
        );
        ensure!(
            entry.canvas.iter().all(|v| (1..=65536).contains(v)),
            "invalid bookmarked canvas"
        );
        if let Some(area) = entry.portrait_area {
            crate::frame::check_portrait(entry.canvas, area)?;
        }
        Ok(entry)
    }

    pub fn restore(self, options: &mut Options) -> Result<()> {
        let saved = time(&self.world_s)?;
        ensure!(
            (saved + options.at).abs() < 1e10,
            "replay time is outside the supported range"
        );
        options.moment = Some(match (&self.cue, &self.origin_s) {
            (Some(_), Some(value)) => time(value)?,
            (None, None) => saved,
            _ => bail!("a directed bookmark needs a cue and its origin"),
        });
        options.replay_time = Some(saved);
        options.cue = self.cue;
        options.seed = self.seed;
        options.locked |= self.locked;
        options.gentle |= self.gentle;
        options.dim |= self.dim;
        options.natural |= self.natural;
        options.detail = self.detail;
        options.single_sample |= self.single_sample;
        if matches!(options.task, Task::Still | Task::Record) {
            let size = *options.size.get_or_insert(self.canvas);
            if size == self.canvas && options.portrait_area.is_none() {
                options.portrait_area = self.portrait_area;
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::Parser;

    fn sample() -> Shot {
        Shot {
            width: 9728,
            height: 4096,
            moment: 358914.,
            time: 358914. + 1331. / 60.,
            cue: Some("awakening".into()),
            seed: 197,
            locked: true,
            natural: false,
            exclude: vec![],
            reduced: true,
            dim: true,
            wall: None,
            portrait_area: None,
            limit: 16384,
        }
    }

    #[test]
    fn a_study_bookmark_has_no_approach_from_launch() {
        let mut opts =
            Options::try_parse_from(["fjord", "watch", "--at-mark", "--replay", "picture.json"])
                .unwrap();
        Bookmark::new(&sample(), Detail::Medium, true, "pack")
            .restore(&mut opts)
            .unwrap();
        assert!(opts.check().is_err());
    }

    #[test]
    fn an_exact_bookmark_can_be_reframed_or_replayed_with_a_lead() {
        let mut shot = sample();
        for cue in ["awakening", "gaze", "catchlight", "answer", ""]
            .map(|name| (!name.is_empty()).then(|| name.to_owned()))
        {
            shot.cue = cue;
            let entry = Bookmark::new(&shot, Detail::Medium, true, "pack");
            let bytes = serde_json::to_vec(&entry).unwrap();
            for task in ["watch", "still", "record"] {
                let mut opts = Options::try_parse_from([
                    "fjord",
                    task,
                    "--replay",
                    "flight.json",
                    "--at",
                    "-30",
                ])
                .unwrap();
                Bookmark::decode(&bytes, "pack")
                    .unwrap()
                    .restore(&mut opts)
                    .unwrap();
                opts.check().unwrap();
                assert_eq!(opts.replay_time, Some(shot.time));
                let origin = if shot.cue.is_some() {
                    shot.moment
                } else {
                    shot.time
                };
                assert_eq!(opts.moment, Some(origin));
                assert_eq!(opts.at, -30.);
                assert_eq!(opts.cue, shot.cue);
                assert_eq!(opts.seed, shot.seed);
                assert_eq!(opts.detail, Detail::Medium);
                assert!(opts.gentle && opts.locked && opts.dim && opts.single_sample);
                assert!(!opts.natural);
                assert_eq!(
                    opts.size,
                    (task != "watch").then_some([shot.width, shot.height])
                );
            }
            let mut opts = Options::try_parse_from([
                "fjord",
                "still",
                "--replay",
                "flight.json",
                "--size",
                "3840x1600",
                "--natural",
            ])
            .unwrap();
            entry.restore(&mut opts).unwrap();
            assert_eq!(opts.size, Some([3840, 1600]));
            assert!(opts.natural);
        }
    }

    #[test]
    fn an_unprompted_portrait_retains_its_panel_after_a_cue_or_on_the_clock() {
        for cue in [None, Some("great".to_owned())] {
            let mut shot = sample();
            shot.cue = cue;
            shot.time = 292.25;
            shot.moment = 0.;
            shot.portrait_area = Some([2304, 608, 5120, 2880]);
            let mark = Bookmark::new(&shot, Detail::Full, false, "pack");
            let bytes = serde_json::to_vec(&mark).unwrap();
            let entry = Bookmark::decode(&bytes, "pack").unwrap();
            let mut opts = Options::try_parse_from(["fjord", "still"]).unwrap();
            entry.restore(&mut opts).unwrap();
            opts.check().unwrap();
            assert_eq!(opts.portrait_area, shot.portrait_area);
            assert_eq!(opts.cue, shot.cue);
        }
    }

    #[test]
    fn a_portrait_follows_its_canvas_and_can_be_recomposed() {
        let mut shot = sample();
        shot.cue = Some("profile".into());
        shot.portrait_area = Some([2304, 608, 5120, 2880]);
        let mark = Bookmark::new(&shot, Detail::Full, false, "pack");
        let bytes = serde_json::to_vec(&mark).unwrap();
        for (args, area) in [
            (vec!["watch", "--span"], None),
            (vec!["still"], shot.portrait_area),
            (vec!["record", "--size", "9728x4096"], shot.portrait_area),
            (vec!["still", "--size", "3840x1600"], None),
            (
                vec!["still", "--portrait-area", "2304x4096+0+0"],
                Some([0, 0, 2304, 4096]),
            ),
        ] {
            let mut opts = Options::try_parse_from(["fjord"].into_iter().chain(args)).unwrap();
            Bookmark::decode(&bytes, "pack")
                .unwrap()
                .restore(&mut opts)
                .unwrap();
            opts.check().unwrap();
            assert_eq!(opts.portrait_area, area);
        }
        for invalid in [[0, 0, 0, 1], [u32::MAX, 0, 1, 1], [2305, 1, 7424, 4000]] {
            shot.portrait_area = Some(invalid);
            let mark = Bookmark::new(&shot, Detail::Full, false, "pack");
            assert!(Bookmark::decode(&serde_json::to_vec(&mark).unwrap(), "pack").is_err());
        }
    }

    #[test]
    fn incompatible_and_invalid_bookmarks_are_rejected() {
        let mark = Bookmark::new(&sample(), Detail::Full, false, "pack");
        assert!(Bookmark::decode(&serde_json::to_vec(&mark).unwrap(), "wrong").is_err());
        assert!(Bookmark::decode(&[b' '; 8193], "pack").is_err());
        let mut record = serde_json::to_value(mark).unwrap();
        for (key, value) in [
            ("scene", serde_json::json!("wrong")),
            ("version", serde_json::json!(0)),
            ("canvas", serde_json::json!([0, 400])),
            ("canvas", serde_json::json!([1, 65537])),
            ("world_s", serde_json::json!("NaN")),
            ("origin_s", serde_json::json!("1e25")),
            ("origin_s", serde_json::Value::Null),
            ("cue", serde_json::Value::Null),
            ("portrait_area", serde_json::json!([9727, 0, 400, 400])),
            ("output", serde_json::json!("image.png")),
        ] {
            let old = record[key].take();
            record[key] = value;
            let bytes = serde_json::to_vec(&record).unwrap();
            let mut opts = Options::try_parse_from(["fjord", "still"]).unwrap();
            assert!(
                Bookmark::decode(&bytes, "pack")
                    .and_then(|entry| entry.restore(&mut opts))
                    .is_err(),
                "{key}"
            );
            record[key] = old;
        }
    }
}
