//! A portable starting point for a new flight. No desktop or checkpoint state.
use crate::{
    bookmark,
    landscape::Season,
    mark::Mark,
    options::{MAX_LEAD_SECONDS, Options, PAUSED_STEP_FPS, Weather, time},
    season::WORLD,
    sky::Sky,
    speed::Speed,
    world::{Schedule, Spectacle, World},
};
use anyhow::{Context, Result, ensure};
use fjord::highlights::Highlights;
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
    #[serde(
        default,
        deserialize_with = "Mark::read",
        skip_serializing_if = "Option::is_none"
    )]
    mark: Option<Mark>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    calendar: bool,
    #[serde(
        default,
        deserialize_with = "read_season",
        skip_serializing_if = "Option::is_none"
    )]
    season: Option<Season>,
    weather: Weather,
    #[serde(
        default,
        deserialize_with = "read_minute",
        skip_serializing_if = "Option::is_none"
    )]
    weather_minute: Option<u16>,
    flock: u32,
    cue: Option<String>,
    locked: bool,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    framing: Option<crate::framing::Framing>,
    gentle: bool,
    #[serde(default, skip_serializing_if = "Speed::normal")]
    speed: Speed,
    natural: bool,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    exclude: Vec<Spectacle>,
    dim: bool,
    #[serde(default, skip_serializing_if = "Highlights::full")]
    highlights: Highlights,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    soft_light: bool,
}

// Only an omitted key selects the original materials. Reject null and
// externally tagged objects before choosing a set of shaders.
fn read_season<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Option<Season>, D::Error> {
    use clap::ValueEnum;
    Season::from_str(&String::deserialize(input)?, false)
        .map(Some)
        .map_err(serde::de::Error::custom)
}

fn read_minute<'de, D: serde::Deserializer<'de>>(input: D) -> Result<Option<u16>, D::Error> {
    u16::deserialize(input).map(Some)
}

// Frame navigation and exposure timing belong to the player. Only the
// two module declarations are new in the version 2 steering sources.
// Keep hashing every original byte, including the interpolation code.
fn steering_source(source: &[u8]) -> &[u8] {
    source.strip_suffix(b"\npub mod pause;\n").unwrap_or(source)
}

fn flight(
    framed: bool,
    limited: bool,
    seasonal: bool,
    soft_light: bool,
    cycle: bool,
) -> &'static str {
    static DIGESTS: [OnceLock<String>; 32] = [const { OnceLock::new() }; 32];
    let digest = &DIGESTS[usize::from(framed)
        + 2 * usize::from(limited)
        + 4 * usize::from(seasonal)
        + 8 * usize::from(soft_light)
        + 16 * usize::from(cycle)];
    digest.get_or_init(|| {
        let mut hash = Sha256::new();
        hash.update(bookmark::scene());
        // Study bookmarks predate steering and steady weather. Include those
        // inputs here without changing the identity of an earlier study.
        hash.update(steering_source(include_bytes!("flock.rs")));
        hash.update(steering_source(include_bytes!("live.rs")));
        hash.update(include_bytes!("season.rs"));
        hash.update(include_bytes!("speed.rs"));
        hash.update(include_bytes!("sky.rs"));
        if framed {
            hash.update(include_bytes!("framing.rs"));
        }
        if limited {
            hash.update(include_bytes!("highlights.rs"));
            hash.update(include_bytes!("blit.wgsl"));
        }
        if seasonal {
            hash.update(include_bytes!("landscape.rs"));
            for bytes in fjord::frame::SHADERS.iter().filter_map(|s| s.seasonal) {
                hash.update(bytes);
            }
        }
        if soft_light {
            hash.update(include_bytes!("soft_light.rs"));
        }
        if cycle {
            hash.update(include_bytes!("weather.rs"));
            hash.update(include_bytes!("cycle.rs"));
        }
        format!("{:x}", hash.finalize())
    })
}

impl Opening {
    pub fn new(options: &Options, pack: &str, schedule: &Schedule) -> Result<Self> {
        ensure!(
            options.sky != Some(Sky::Local),
            "a private sky cannot be shared"
        );
        Weather::check_cycle(options.weather, options.weather_minute)?;
        let cue_light = options
            .cue
            .as_deref()
            .map(|c| schedule.cue_moment(c))
            .transpose()?;
        let moment = options
            .moment
            .or(cue_light)
            .context("choose an opening light")?;
        if let Some(mark) = &options.mark {
            mark.check(moment, options.sky.is_some())?;
        }
        let mut exclude = options.exclude.clone();
        exclude.sort_unstable();
        Ok(Self {
            version: 2,
            world: WORLD.into(),
            pack: pack.into(),
            flight: flight(
                options.framing.is_some(),
                !options.highlights.full(),
                options.season.is_some(),
                options.soft_light,
                options.weather_minute.is_some(),
            )
            .into(),
            seed: options.seed,
            moment_s: moment.to_string(),
            mark: options.mark.clone(),
            calendar: options.sky == Some(Sky::Fjord),
            season: options.season,
            weather: options.weather.context("choose weather for replay")?,
            weather_minute: options.weather_minute,
            flock: options.flock,
            cue: options.allowed_cue(),
            locked: options.locked,
            framing: options.framing,
            gentle: options.gentle,
            speed: options.speed,
            natural: options.natural,
            exclude,
            dim: options.dim,
            highlights: options.highlights,
            soft_light: options.soft_light,
        })
    }

    /// A guide describes a possible visit. It neither launches a flight
    /// nor moves the start of the scene, even if the file has a mark.
    pub fn spectacle_times(&self, world: &World) -> Result<serde_json::Value> {
        let mut moments = Vec::new();
        if !self.gentle && !self.natural {
            let start = time(&self.moment_s)?;
            for (name, frame) in world.spectacle_frames(
                start,
                self.locked,
                &self.exclude,
                MAX_LEAD_SECONDS,
                PAUSED_STEP_FPS,
            )? {
                let mark = Mark::stepped(0., i64::from(frame)).context("invalid spectacle time")?;
                if mark.check(start, self.calendar).is_ok() {
                    moments.push(serde_json::json!({"name": name, "mark": mark}));
                }
            }
        }
        Ok(serde_json::json!({"fps": PAUSED_STEP_FPS, "moments": moments}))
    }

    pub fn decode(bytes: &[u8], pack: &str) -> Result<Self> {
        let entry: Self = serde_json::from_slice(bytes).context("reading Studio scene")?;
        Spectacle::check(&entry.exclude)?;
        Weather::check_cycle(Some(entry.weather), entry.weather_minute)?;
        ensure!(
            entry.version == 2 && entry.world == WORLD,
            "unknown Studio scene"
        );
        ensure!(entry.pack == pack, "scene requires another Fjord pack");
        if let Some(mark) = &entry.mark {
            mark.check(time(&entry.moment_s)?, entry.calendar)?;
        }
        ensure!(
            entry.flight
                == flight(
                    entry.framing.is_some(),
                    !entry.highlights.full(),
                    entry.season.is_some(),
                    entry.soft_light,
                    entry.weather_minute.is_some(),
                ),
            "scene requires another flight build"
        );
        ensure!(
            entry.framing.is_none() || entry.locked || entry.gentle,
            "framing requires a fixed camera"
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
        // A file alone must never request a long approach. Keep a mark
        // when checking or re-saving the scene, and use it only on request.
        if options.at_mark {
            options.at = self.mark.context("this scene has no time mark")?.seconds;
            options.from_launch = true;
            options.paused |= options.task == crate::options::Task::Watch;
        } else if options.task == crate::options::Task::Scene && options.mark.is_none() {
            options.mark = self.mark;
        }
        ensure!(
            (moment + options.at).abs() < 1e10,
            "scene time out of range"
        );
        options.moment = Some(moment);
        options.sky = self.calendar.then_some(Sky::Fjord);
        options.season = self.season;
        options.cue = self.cue;
        options.seed = self.seed;
        options.weather = Some(self.weather);
        options.weather_minute = self.weather_minute;
        options.flock = self.flock;
        options.locked |= self.locked;
        options.framing = self.framing;
        options.gentle |= self.gentle;
        options.speed = options.speed.min(self.speed);
        options.natural |= self.natural;
        Spectacle::check(&options.exclude)?;
        options.exclude.extend(self.exclude);
        options.exclude.sort_unstable();
        options.exclude.dedup();
        options.dim |= self.dim;
        options.highlights = options.highlights.min(self.highlights);
        options.soft_light |= self.soft_light;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::flight::Flight;
    use clap::Parser;
    use serde_json::json;

    fn guide(light: &str, extra: &[&str]) -> Result<serde_json::Value> {
        let options = Options::try_parse_from(
            [
                "fjord",
                "scene",
                "--spectacle-times",
                "--moment",
                light,
                "--weather",
                "changing",
            ]
            .into_iter()
            .chain(extra.iter().copied()),
        )?;
        options.check()?;
        let mut world = World::from_tracks(&vec![0; 246348])?;
        if let Some(sky) = options.sky {
            world = world.with_observer(sky.observer(&[][..])?);
        }
        let opening = Opening::new(&options, "pack", &world.schedule()?)?;
        let data = opening.spectacle_times(&world)?;
        assert_eq!(data["fps"], PAUSED_STEP_FPS);
        Ok(data["moments"].clone())
    }

    #[test]
    fn long_evening_offers_only_the_figures_for_this_camera_and_filter() -> Result<()> {
        let mut evening = json!([
            {"name":"passage", "mark":"0:56:29"},
            {"name":"plume", "mark":"4:03:14"},
            {"name":"still", "mark":"7:36:27"},
            {"name":"great", "mark":"11:22:12"},
            {"name":"last", "mark":"13:36:10"},
            {"name":"inversion", "mark":"19:14:14"},
        ]);
        assert_eq!(guide("165900", &[])?, evening);
        assert_eq!(
            guide("165900", &["--mark", "19:56", "--speed", "25"])?,
            evening
        );
        evening.as_array_mut().unwrap().remove(4);
        assert_eq!(guide("165900", &["--locked"])?, evening);
        assert_eq!(guide("165900", &["--exclude", "last"])?, evening);
        evening.as_array_mut().unwrap().remove(3);
        evening.as_array_mut().unwrap().remove(0);
        assert_eq!(
            guide("165900", &["--locked", "--exclude", "passage,great"])?,
            evening
        );
        for flag in ["--natural", "--gentle"] {
            assert_eq!(guide("165900", &[flag])?, json!([]));
        }
        Ok(())
    }

    #[test]
    fn the_guide_stays_inside_the_flight_and_the_calendar() -> Result<()> {
        let eclipse = json!({"name":"eclipse", "mark":"0:13:17"});
        assert_eq!(guide("170264", &[])?[0], eclipse);
        assert_eq!(guide("170264", &["--locked"])?[0], eclipse);
        for flags in [["--sky", "fjord"], ["--exclude", "eclipse"]] {
            let events = guide("170264", &flags)?;
            assert!(
                events
                    .as_array()
                    .unwrap()
                    .iter()
                    .all(|r| r["name"] != "eclipse")
            );
            assert_eq!(events[0]["mark"], "4:29:25");
        }
        assert_eq!(guide("165956.97", &[])?[0]["mark"], "0:00:00");
        assert_eq!(guide("165956.98", &[])?[0]["name"], "plume");
        let at_end = guide("164756.98", &[])?;
        assert_eq!(
            at_end.as_array().unwrap().last().unwrap()["mark"],
            "20:00:00"
        );
        assert_eq!(
            guide("-820540800", &["--sky", "fjord"])?[0],
            json!({"name":"plume", "mark":"1:25:19"})
        );
        assert_eq!(guide("2335219199", &["--sky", "fjord"])?, json!([]));
        assert_eq!(guide("9999999999", &[])?, json!([]));
        assert_eq!(guide("11000", &[])?[1]["name"], "leviathan");
        assert_eq!(guide("38950", &[])?[0]["name"], "awakening");
        Ok(())
    }

    #[test]
    fn only_an_explicit_request_steers_to_the_mark() -> Result<()> {
        let world = World::from_tracks(&vec![0; 246348])?;
        let schedule = world.schedule()?;
        let options = Options::try_parse_from([
            "fjord",
            "scene",
            "--moment",
            "383600",
            "--natural",
            "--weather",
            "cycle",
            "--weather-minute",
            "240",
            "--flock",
            "16",
            "--speed",
            "37",
            "--mark",
            "0:09:01",
        ])?;
        options.check()?;
        let encode = |o: &Options| -> Result<_> {
            Ok(serde_json::to_vec(&Opening::new(o, "pack", &schedule)?)?)
        };
        let bytes = encode(&options)?;
        let replay = |task: &str, extra: &[&str]| -> Result<Options> {
            let mut o = Options::try_parse_from(
                ["fjord", task, "--replay", "turn.json"]
                    .into_iter()
                    .chain(extra.iter().copied()),
            )?;
            Opening::decode(&bytes, "pack")?.restore(&mut o)?;
            o.check()?;
            Ok(o)
        };
        assert_eq!(bytes, encode(&replay("scene", &[])?)?);
        let changed = encode(&replay("scene", &["--mark", "1:02.125"])?)?;
        assert_eq!(
            serde_json::from_slice::<serde_json::Value>(&changed)?["mark"],
            "1:02.125"
        );
        for task in ["watch", "record", "still"] {
            let plain = replay(task, &[])?;
            assert!(!plain.from_launch && !plain.paused && plain.at == 0.);
            assert_eq!(replay(task, &["--at", "5"])?.at, 5.);
            let o = replay(task, &["--at-mark", "--speed", "25", "--locked", "--dim"])?;
            assert_eq!(o.at, 271. / 30.);
            assert_eq!(o.paused, task == "watch");
            assert!(o.locked && o.dim && o.from_launch && o.state.is_none());
            assert_eq!(o.speed.rate(), 0.25);
            assert_eq!(o.weather_minute, Some(240));
            let mut marked = Flight::new(&o, &world, 8192)?;
            let mut direct = Flight::new(
                &replay(
                    "still",
                    &[
                        "--from-launch",
                        "--at",
                        "9.033333333333333",
                        "--locked",
                        "--dim",
                    ],
                )?,
                &world,
                8192,
            )?;
            let a = marked.scene(&world, &marked.picture([1280, 720], 0.))?;
            let b = direct.scene(&world, &direct.picture([1280, 720], 0.))?;
            assert_eq!(a.common, b.common);
            assert!(marked.instances() == direct.instances() && !marked.instances().is_empty());
        }
        for args in [
            &["--at", "0"][..],
            &["--sample-at", "0,1"],
            &["--from-launch"],
            &["--idle"],
            &["--mark", "0:09"],
            &["--state", "weather"],
        ] {
            let mut flags = vec!["--at-mark"];
            flags.extend(args);
            assert!(replay("record", &flags).is_err(), "{args:?}");
        }
        assert!(replay("watch", &["--mark", "0:00"]).is_err());
        assert!(replay("scene", &["--at-mark"]).is_err());
        Ok(())
    }

    #[test]
    fn check_marks_before_using_or_replacing_a_scene() -> Result<()> {
        let schedule = World::from_tracks(&vec![0; 246348])?.schedule()?;
        let save = |flags: &[&str]| -> Result<_> {
            let o = Options::try_parse_from(
                ["fjord", "scene", "--weather", "fair"]
                    .into_iter()
                    .chain(flags.iter().copied()),
            )?;
            o.check()?;
            Ok(serde_json::to_value(Opening::new(&o, "pack", &schedule)?)?)
        };
        let plain = save(&["--cue", "still"])?;
        assert!(plain.get("mark").is_none());
        let mut marked = save(&["--cue", "still", "--mark", "20:00:00"])?;
        assert_eq!(
            marked.as_object_mut().unwrap().remove("mark"),
            Some(json!("20:00:00"))
        );
        assert_eq!(marked, plain);
        let mut o =
            Options::try_parse_from(["fjord", "watch", "--replay", "wing.json", "--at-mark"])?;
        assert!(
            Opening::decode(&serde_json::to_vec(&plain)?, "pack")?
                .restore(&mut o)
                .is_err()
        );
        for mark in [
            json!(null),
            json!(false),
            json!(3),
            json!({"path":"scene.json"}),
            json!([]),
            json!("0:09:30"),
            json!("20:00.001"),
            json!("--idle"),
            json!("0:01\n"),
        ] {
            marked["mark"] = mark;
            assert!(Opening::decode(&serde_json::to_vec(&marked)?, "pack").is_err());
        }
        for flags in [
            &["--sky", "local", "--moment", "12", "--mark", "0:01"][..],
            &["--sky", "fjord", "--moment", "2335219199", "--mark", "0:01"],
            &["--moment", "9999999999", "--mark", "0:01"],
            &["--mark", "0:01"],
        ] {
            assert!(save(flags).is_err(), "{flags:?}");
        }
        let mut calendar = save(&[
            "--sky",
            "fjord",
            "--moment",
            "2335219199",
            "--mark",
            "0:00:29",
        ])?;
        calendar["mark"] = json!("0:01");
        assert!(Opening::decode(&serde_json::to_vec(&calendar)?, "pack").is_err());
        Ok(())
    }

    #[test]
    fn frame_stepping_preserves_the_version_two_steering_sources() {
        let mut hash = Sha256::new();
        hash.update(steering_source(include_bytes!("flock.rs")));
        hash.update(steering_source(include_bytes!("live.rs")));
        assert_eq!(
            format!("{:x}", hash.finalize()),
            "7d4693d7d43196868e758bc3d19769a5fb93cfb76e8d483b54b5c8e20d5f5fd3"
        );
        let extra = b"source\npub mod pause;\nmore\n";
        assert_eq!(steering_source(extra), extra);
    }

    #[test]
    fn each_combination_of_view_and_light_options_identifies_its_own_flight() {
        let mut seen = std::collections::HashSet::new();
        for framed in [false, true] {
            for limited in [false, true] {
                for seasonal in [false, true] {
                    for soft in [false, true] {
                        for cycle in [false, true] {
                            assert!(seen.insert(flight(framed, limited, seasonal, soft, cycle)));
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn a_cycle_carries_no_checkpoint_and_requires_an_unambiguous_minute() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let save = |args: &[&str]| {
            let options = Options::try_parse_from(
                [
                    "fjord",
                    "scene",
                    "--moment",
                    "691",
                    "--seed",
                    "9801",
                    "--weather",
                ]
                .into_iter()
                .chain(args.iter().copied()),
            )
            .unwrap();
            options.check().unwrap();
            serde_json::to_value(Opening::new(&options, "pack", &schedule).unwrap()).unwrap()
        };
        let decode = |entry: &serde_json::Value| {
            Opening::decode(&serde_json::to_vec(entry).unwrap(), "pack")
        };
        let old = save(&["changing"]);
        assert!(old.get("weather_minute").is_none());
        for minute in [0, 150, 240, 720] {
            let entry = save(&["cycle", "--weather-minute", &minute.to_string()]);
            assert_eq!(entry["weather"], "cycle");
            assert_eq!(entry["weather_minute"], minute);
            assert_ne!(entry["flight"], old["flight"]);
            assert_eq!(
                entry.as_object().unwrap().len(),
                old.as_object().unwrap().len() + 1
            );
            let mut options =
                Options::try_parse_from(["fjord", "still", "--replay", "visit.json", "--gentle"])
                    .unwrap();
            decode(&entry).unwrap().restore(&mut options).unwrap();
            options.check().unwrap();
            assert_eq!(options.weather_minute, Some(minute));
            assert!(options.state.is_none() && options.gentle);
            assert!(matches!(options.weather, Some(Weather::Cycle)));
        }
        let entry = save(&["cycle", "--weather-minute", "240"]);
        for bad in [
            json!(-1),
            json!(721),
            json!(1.5),
            json!("120"),
            json!(false),
            json!(null),
            json!([55]),
        ] {
            let mut changed = entry.clone();
            changed["weather_minute"] = bad;
            assert!(decode(&changed).is_err());
        }
        let mut changed = entry.clone();
        changed["flight"] = old["flight"].clone();
        assert!(decode(&changed).is_err());
        let mut changed = entry.clone();
        changed.as_object_mut().unwrap().remove("weather_minute");
        assert!(decode(&changed).is_err());
        let mut changed = old;
        changed["weather_minute"] = json!(0);
        assert!(decode(&changed).is_err());
    }

    #[test]
    fn a_season_travels_without_a_location_or_a_local_weather_record() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let mut options = Options::try_parse_from([
            "fjord",
            "scene",
            "--moment",
            "2678400",
            "--sky",
            "fjord",
            "--weather",
            "changing",
            "--flock",
            "32",
        ])
        .unwrap();
        let save = |o: &Options| {
            o.check().unwrap();
            serde_json::to_value(Opening::new(o, "pack", &schedule).unwrap()).unwrap()
        };
        let restore = |v: &serde_json::Value| {
            let mut replay = Options::try_parse_from([
                "fjord",
                "record",
                "--replay",
                "source.json",
                "--gentle",
                "--dim",
            ])?;
            Opening::decode(&serde_json::to_vec(v)?, "pack")?.restore(&mut replay)?;
            replay.check()?;
            Ok::<_, anyhow::Error>(replay)
        };
        let plain = save(&options);
        assert!(plain.get("season").is_none());
        assert_eq!(restore(&plain).unwrap().season, None);
        for (season, name) in [
            (Season::Winter, "winter"),
            (Season::Spring, "spring"),
            (Season::Summer, "summer"),
            (Season::Autumn, "autumn"),
            (Season::Calendar, "calendar"),
        ] {
            options.season = Some(season);
            let entry = save(&options);
            assert_eq!(entry["season"], name);
            assert_ne!(entry["flight"], plain["flight"]);
            let replay = restore(&entry).unwrap();
            assert_eq!(replay.season, Some(season));
            assert_eq!(replay.sky, Some(Sky::Fjord));
            assert!(replay.state.is_none() && replay.gentle && replay.dim);
            assert_eq!(replay.moment, options.moment);
            let mut held = entry.clone();
            held.as_object_mut().unwrap().remove("calendar");
            assert_eq!(restore(&held).is_ok(), season != Season::Calendar);
            let mut local = entry.clone();
            local["flight"] = plain["flight"].clone();
            assert!(restore(&local).is_err());
            options.sky = Some(Sky::Local);
            assert!(Opening::new(&options, "pack", &schedule).is_err());
            options.sky = Some(Sky::Fjord);
        }
        let seasonal = save(&options);
        for bad in [
            json!("snow"),
            json!({"winter":null}),
            json!(42),
            json!(false),
            json!(["winter"]),
            json!("local"),
        ] {
            let mut invalid = seasonal.clone();
            invalid["season"] = bad.clone();
            assert!(restore(&invalid).is_err(), "{bad}");
        }
        let mut invalid = plain;
        invalid["season"] = json!(null);
        assert!(restore(&invalid).is_err());
    }

    #[test]
    fn a_scene_cannot_speed_up_the_recipients_flight() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        for saved in [25u8, 63, 100] {
            let options = Options::try_parse_from([
                "fjord",
                "scene",
                "--moment",
                "691",
                "--weather",
                "changing",
                "--cue",
                "passage",
                "--speed",
                &saved.to_string(),
            ])
            .unwrap();
            options.check().unwrap();
            let data =
                serde_json::to_value(Opening::new(&options, "pack", &schedule).unwrap()).unwrap();
            assert_eq!(data.get("speed").is_some(), saved != 100);
            for local in [25u8, 50, 100] {
                let mut replay = Options::try_parse_from([
                    "fjord",
                    "record",
                    "--replay",
                    "example.json",
                    "--speed",
                    &local.to_string(),
                ])
                .unwrap();
                Opening::decode(&serde_json::to_vec(&data).unwrap(), "pack")
                    .unwrap()
                    .restore(&mut replay)
                    .unwrap();
                replay.check().unwrap();
                assert_eq!(replay.speed, saved.min(local).try_into().unwrap());
                let flight = Flight::new(&replay, &world, 8192).unwrap();
                assert_eq!(flight.time(100.), 691. + f64::from(saved.min(local)));
                assert_eq!(flight.shot.cue.as_deref(), Some("passage"));
            }
        }
    }

    #[test]
    fn shared_exclusions_combine_with_local_choices_and_drop_the_skipped_cue() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let saved = Options::try_parse_from([
            "fjord",
            "scene",
            "--weather",
            "changing",
            "--cue",
            "eclipse",
            "--exclude",
            "last,passage",
        ])
        .unwrap();
        saved.check().unwrap();
        let data = serde_json::to_value(Opening::new(&saved, "p", &schedule).unwrap()).unwrap();
        assert_eq!(data["exclude"], json!(["passage", "last"]));
        assert_eq!(data["cue"], "eclipse");
        let decode = |v: &serde_json::Value| Opening::decode(&serde_json::to_vec(v).unwrap(), "p");
        let mut local = Options::try_parse_from([
            "fjord",
            "scene",
            "--replay",
            "view.json",
            "--exclude",
            "eclipse,last",
        ])
        .unwrap();
        decode(&data).unwrap().restore(&mut local).unwrap();
        local.check().unwrap();
        let combined = serde_json::to_value(Opening::new(&local, "p", &schedule).unwrap()).unwrap();
        assert_eq!(combined["exclude"], json!(["eclipse", "passage", "last"]));
        assert_eq!(combined["cue"], json!(null));
        assert_eq!(combined["moment_s"], data["moment_s"]);
        for value in [
            json!("great"),
            json!(null),
            json!(["great", "great"]),
            json!(["free"]),
            json!(["unknown"]),
            json!([{"great": null}]),
            json!(["encounter"]),
            json!([1]),
        ] {
            let mut bad = data.clone();
            bad["exclude"] = value;
            assert!(decode(&bad).is_err());
        }
    }

    #[test]
    fn a_shared_highlight_limit_can_only_lower_the_local_ceiling() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let args = ["fjord", "scene", "--weather", "fair", "--moment", "691"];
        for framed in [false, true] {
            let mut options = Options::try_parse_from(args).unwrap();
            if framed {
                options.locked = true;
                options.framing = Some([160, 16, 4].try_into().unwrap());
            }
            let save = |opts: &Options| {
                opts.check().unwrap();
                serde_json::to_value(Opening::new(opts, "pack", &schedule).unwrap()).unwrap()
            };
            let plain = save(&options);
            assert!(plain.get("highlights").is_none());
            options.highlights = 61.try_into().unwrap();
            let saved = save(&options);
            assert_ne!(plain["flight"], saved["flight"]);
            assert_eq!(saved["highlights"], 61);
            let decode =
                |v: &serde_json::Value| Opening::decode(&serde_json::to_vec(v).unwrap(), "pack");
            for bad in [json!(0), json!(101), json!(54.5), json!(null), json!(100)] {
                let mut invalid = saved.clone();
                invalid["highlights"] = bad;
                assert!(decode(&invalid).is_err());
            }
            for (local, expected) in [("42", 42), ("83", 61), ("100", 61)] {
                let mut replay = Options::try_parse_from([
                    "fjord",
                    "still",
                    "--replay",
                    "in.json",
                    "--highlights",
                    local,
                    "--dim",
                ])
                .unwrap();
                decode(&saved).unwrap().restore(&mut replay).unwrap();
                replay.check().unwrap();
                assert_eq!(replay.highlights, expected.try_into().unwrap());
                assert!(replay.dim);
            }
        }
    }

    #[test]
    fn highlights_only_apply_to_standalone_pictures() {
        let valid = |extra: &[&str]| {
            Options::try_parse_from(["fjord"].into_iter().chain(extra.iter().copied()))
                .is_ok_and(|opts| opts.check().is_ok())
        };
        for n in ["0", "101", "6.2", "255", "-1", "invalid"] {
            assert!(!valid(&["--highlights", n]));
        }
        for task in ["record", "still", "watch"] {
            assert!(valid(&[task, "--highlights", "1"]));
            assert!(valid(&[task, "--highlights", "100"]));
        }
        for task in ["bench", "track", "inspect"] {
            assert!(!valid(&[task, "--highlights", "72"]));
        }
        assert!(!valid(&["--bookmarks", "out", "--highlights", "50"]));
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--highlights", "61"])
                .is_err()
        );
    }

    #[test]
    fn changing_weather_replays_the_inlet_without_a_checkpoint() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let args = ["fjord", "scene", "--moment", "165840", "--flock", "32"];
        let opts =
            Options::try_parse_from(args.into_iter().chain(["--weather", "changing"])).unwrap();
        opts.check().unwrap();
        assert!(
            Options::try_parse_from([
                "fjord",
                "watch",
                "--weather",
                "changing",
                "--state",
                "weather"
            ])
            .is_err()
        );
        let opening = Opening::new(&opts, "pack", &schedule).unwrap();
        let bytes = serde_json::to_vec(&opening).unwrap();
        assert_eq!(
            serde_json::to_value(opening).unwrap()["weather"],
            "changing"
        );
        let mut replay =
            Options::try_parse_from(["fjord", "record", "--replay", "scene.json"]).unwrap();
        Opening::decode(&bytes, "pack")
            .unwrap()
            .restore(&mut replay)
            .unwrap();
        replay.check().unwrap();
        assert!(replay.state.is_none());
        let mut original = Options::try_parse_from(args).unwrap();
        original.task = crate::options::Task::Record;
        let mut plain = Flight::new(&original, &world, 8192).unwrap();
        let mut saved = Flight::new(&replay, &world, 8192).unwrap();
        let mut conditions = vec![];
        for seconds in [0., 7.2, 31.5, 96.] {
            let at = plain.picture([1280, 720], seconds);
            let a = plain.scene(&world, &at).unwrap();
            let b = saved
                .scene(&world, &saved.picture([1280, 720], seconds))
                .unwrap();
            assert_eq!(a.common, b.common);
            assert_eq!(a.flocks, b.flocks);
            assert!(!plain.instances().is_empty());
            assert!(plain.instances() == saved.instances());
            conditions.push(b.common["uCoast"][2].clone());
        }
        assert!(conditions.windows(2).all(|w| w[0] != w[1]));
    }

    #[test]
    fn a_fixed_view_round_trips_without_changing_an_earlier_flight() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        let schedule = world.schedule().unwrap();
        let options = Options::try_parse_from([
            "fjord",
            "scene",
            "--weather",
            "fair",
            "--moment",
            "5376900",
            "--sky",
            "fjord",
            "--locked",
            "--framing",
            "150,25,25",
        ])
        .unwrap();
        options.check().unwrap();
        let saved = Opening::new(&options, "pack", &schedule).unwrap();
        let original = serde_json::to_value(saved).unwrap();
        assert_eq!(original["framing"], json!([150, 25, 25]));
        assert_ne!(
            original["flight"],
            flight(false, false, false, false, false)
        );
        let decode = |v| Opening::decode(&serde_json::to_vec(&v).unwrap(), "pack");
        for (key, value) in [
            ("locked", json!(false)),
            ("flight", json!(flight(false, false, false, false, false))),
            ("framing", json!([150, 25])),
            ("framing", json!([150.2, 25, 25])),
            ("framing", json!([150, 101, 25])),
            ("framing", json!([205, 0, 0])),
            ("framing", json!(null)),
        ] {
            let mut bad = original.clone();
            bad[key] = value;
            assert!(decode(bad).is_err());
        }
        let mut replay =
            Options::try_parse_from(["fjord", "still", "--replay", "scene.json"]).unwrap();
        decode(original).unwrap().restore(&mut replay).unwrap();
        replay.check().unwrap();
        let mut flight = Flight::new(&replay, &world, 8192).unwrap();
        let first = flight.capture(&replay, 0, 0);
        assert_eq!(first.wall, Some([240, 135, 1920, 1080, 2880, 1620]));
        let scene = flight.scene(&world, &first).unwrap();
        assert_eq!(scene.common["uFilm"], json!([240, 405, 2880, 1620]));
        assert_eq!(scene.common["uPixels"], json!([1920, 1080]));
        assert_eq!(scene.common["uBuffer"], json!([2880, 1620]));
        assert_eq!(flight.picture([1920, 1080], 0.).wall, first.wall);
        assert!(flight.handle('c'));
        assert_eq!(flight.picture([1920, 1080], 0.).wall, None);
        assert!(flight.handle('c'));
        assert_eq!(
            flight.picture([1280, 720], 0.).wall,
            Some([160, 90, 1280, 720, 1920, 1080])
        );
    }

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
            ("weather", json!({"changing":null})),
            ("weather", json!({"rain":null})),
            ("weather", json!(null)),
            ("flock", json!(8193)),
            ("seed", json!(-1)),
            ("dim", json!(1)),
            ("speed", json!(0)),
            ("speed", json!(24)),
            ("speed", json!(101)),
            ("speed", json!(null)),
            ("speed", json!(48.5)),
            ("speed", json!("25")),
            ("speed", json!(true)),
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
