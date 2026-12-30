use crate::speed::Speed;
use anyhow::{Context, Result, ensure};
use fjord::weather::{CHECKPOINT_LIMIT, Checkpoint, WeatherSample, WorldState};
use std::{
    fs::{self, File},
    io::{ErrorKind, Read, Write},
    os::unix::fs::{DirBuilderExt, OpenOptionsExt},
    path::{Path, PathBuf},
    time::{Instant, SystemTime, UNIX_EPOCH},
};

pub const WORLD: &str = "murmuration.fjord";

#[derive(Clone, Copy, clap::ValueEnum, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Front {
    Fair,
    Mist,
    Rain,
    Clearing,
}

impl Front {
    pub fn sample(self) -> WeatherSample {
        let [cover, rain, fog, wind, heading, wetness] = match self {
            Self::Fair => [0.18, 0., 0.09, 0.22, 0.67, 0.04],
            Self::Mist => [0.69, 0., 0.77, 0.12, 2.58, 0.49],
            Self::Rain => [0.9, 0.72, 0.44, 0.77, 2.58, 0.71],
            Self::Clearing => [0.36, 0.02, 0.38, 0.33, 0.67, 0.76],
        };
        WeatherSample {
            cover,
            rain,
            fog,
            wind,
            heading,
            wetness,
        }
    }
}

fn calendar_ms() -> i64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis() as i64
}

struct CheckpointLock(File);

impl Drop for CheckpointLock {
    fn drop(&mut self) {
        // A concurrent helper between fork and exec can still hold a copy
        // of this open file description. End our lease before closing it.
        let _ = self.0.unlock();
    }
}

pub struct Season {
    state: WorldState,
    path: PathBuf,
    _lock: CheckpointLock,
    last: Instant,
}

impl Season {
    pub fn open(dir: &Path, pack: &str, seed: u32, paused: bool, speed: Speed) -> Result<Self> {
        Self::restore(dir, pack, seed, calendar_ms(), paused, speed)
    }

    fn restore(
        dir: &Path,
        pack: &str,
        seed: u32,
        now: i64,
        paused: bool,
        speed: Speed,
    ) -> Result<Self> {
        ensure!(
            pack.len() == 64 && pack.bytes().all(|c| c.is_ascii_hexdigit()),
            "invalid content digest"
        );
        fs::DirBuilder::new()
            .recursive(true)
            .mode(0o700)
            .create(dir)?;
        let path = dir.join(format!("fjord-{seed}-{pack}.json"));
        let lease = path.with_extension("lock");
        if let Ok(meta) = fs::symlink_metadata(&lease) {
            ensure!(meta.is_file(), "expected a regular checkpoint lock");
        }
        let lock = File::options()
            .read(true)
            .write(true)
            .create(true)
            .truncate(false)
            .mode(0o600)
            .open(lease)?;
        ensure!(
            lock.metadata()?.is_file(),
            "expected a regular checkpoint lock"
        );
        lock.try_lock().context("this Fjord is already playing")?;
        let lock = CheckpointLock(lock);
        let mut state = match fs::symlink_metadata(&path) {
            Ok(meta) => {
                ensure!(meta.is_file(), "expected a regular checkpoint");
                let mut bytes = Vec::new();
                File::open(&path)?
                    .take(CHECKPOINT_LIMIT as u64 + 1)
                    .read_to_end(&mut bytes)?;
                let checkpoint = Checkpoint::decode(&bytes)?;
                ensure!(checkpoint.seed == seed, "checkpoint requires another seed");
                WorldState::resume(&checkpoint, WORLD, pack, now)?.0
            }
            Err(e) if e.kind() == ErrorKind::NotFound => WorldState::new(WORLD, pack, seed, now)?,
            Err(e) => return Err(e.into()),
        };
        state.set_paused(paused);
        state.set_speed_permille(speed.permille())?;
        let season = Self {
            state,
            path,
            _lock: lock,
            last: Instant::now(),
        };
        season.save()?;
        Ok(season)
    }

    pub fn sample(&mut self) -> WeatherSample {
        let now = Instant::now();
        self.state
            .frame(now.duration_since(self.last), calendar_ms());
        self.last = now;
        self.state.weather().sample()
    }

    pub fn controls(&mut self, paused: bool, speed: Speed) -> Result<()> {
        self.sample();
        self.state.set_paused(paused);
        self.state.set_speed_permille(speed.permille())
    }

    fn save(&self) -> Result<()> {
        let bytes = self.state.checkpoint().encode()?;
        let stage = self.path.with_extension("tmp");
        match fs::remove_file(&stage) {
            Err(e) if e.kind() != ErrorKind::NotFound => return Err(e.into()),
            _ => (),
        }
        let mut out = File::options()
            .create_new(true)
            .write(true)
            .mode(0o600)
            .open(&stage)?;
        let written = out
            .write_all(&bytes)
            .and_then(|_| out.sync_all())
            .and_then(|_| fs::rename(&stage, &self.path));
        if written.is_err() {
            let _ = fs::remove_file(&stage);
        }
        Ok(written?)
    }

    pub fn finish(mut self) -> Result<()> {
        self.sample();
        self.save()
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::PermissionsExt;

    #[test]
    fn persistent_weather_uses_the_flight_speed_but_absence_uses_calendar_time() {
        use std::time::Duration;
        let dir = std::env::temp_dir().join(format!("fjord-pace-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        let pack = "a".repeat(64);
        let mut season = Season::restore(&dir, &pack, 19, 0, true, Speed::default()).unwrap();
        season.controls(false, 25.try_into().unwrap()).unwrap();
        let now = season.state.clock().calendar_ms();
        for tick in 1..=2400 {
            season
                .state
                .frame(Duration::from_millis(100), now + tick * 100);
        }
        assert_eq!(season.state.clock().simulation_s(), 60.);
        assert_eq!(season.state.weather().tick(), 1);
        season.save().unwrap();
        drop(season);
        let later =
            Season::restore(&dir, &pack, 19, now + 300_000, true, Speed::default()).unwrap();
        assert_eq!(later.state.weather().tick(), 2);
        assert_eq!(later.state.clock().simulation_s(), 60.);
        drop(later);
        fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn one_writer_retains_weather_and_rejects_bad_state_without_overwriting_it() {
        let root = std::env::temp_dir().join(format!("fjord-season-{}", std::process::id()));
        std::fs::create_dir(&root).unwrap();
        let dir = root.join("state");
        let pack = "a".repeat(64);
        let open = |now| Season::restore(&dir, &pack, 19, now, false, Speed::default());
        let first = open(0).unwrap();
        let path = first.path.clone();
        // Model a media helper between fork and exec. It still has the
        // same open file description when the previous visit ends.
        let inherited = first._lock.0.try_clone().unwrap();
        assert!(open(10).is_err());
        assert_eq!(path.metadata().unwrap().permissions().mode() & 0o777, 0o600);
        assert_eq!(dir.metadata().unwrap().permissions().mode() & 0o777, 0o700);
        drop(first);
        fs::write(path.with_extension("tmp"), b"interrupted").unwrap();
        let later = open(86_400_000).unwrap();
        assert!(open(86_400_001).is_err());
        drop(inherited);
        assert!(open(86_400_002).is_err());
        assert_eq!(later.state.weather().tick(), 1440);
        assert_eq!(later.state.clock().simulation_steps(), 0);
        drop(later);
        fs::write(&path, b"damaged").unwrap();
        assert!(open(86_400_001).is_err());
        assert_eq!(fs::read(path).unwrap(), b"damaged");
        fs::remove_dir_all(root).unwrap();
    }
}
