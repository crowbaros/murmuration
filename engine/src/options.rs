use crate::frame::{Layout, check_portrait};
use anyhow::{Context, Result, ensure};
use clap::{CommandFactory, Parser, ValueEnum};
use std::{
    path::PathBuf,
    time::{SystemTime, UNIX_EPOCH},
};

pub const MAX_LEAD_SECONDS: f64 = 20. * 60.;
pub const CALENDAR: std::ops::Range<f64> = -820_540_800.0..2_335_219_200.0;
pub const PAUSED_STEP_FPS: u32 = 30;
pub const PAUSED_BACK_FRAMES: u32 = PAUSED_STEP_FPS;
pub const CLIP_FPS: [u32; 2] = [30, 60];

/// A shareable weather choice. Changing samples the original time-varying
/// inlet at each instant, including intervening steering ticks.
#[derive(Clone, Copy, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "lowercase", try_from = "String")]
pub enum Weather {
    Changing,
    Cycle,
    #[serde(untagged)]
    Steady(crate::season::Front),
}

impl Weather {
    pub fn check_cycle(weather: Option<Self>, minute: Option<u16>) -> Result<()> {
        ensure!(
            matches!(weather, Some(Self::Cycle)) == minute.is_some()
                && minute.is_none_or(|v| u64::from(v) <= fjord::weather::CATCH_UP_TICKS),
            "use --weather cycle with --weather-minute from 0 to 720"
        );
        Ok(())
    }
}

impl TryFrom<String> for Weather {
    type Error = String;

    fn try_from(value: String) -> Result<Self, Self::Error> {
        Self::from_str(&value, false)
    }
}

impl ValueEnum for Weather {
    fn value_variants<'a>() -> &'a [Self] {
        use crate::season::Front::*;
        &[
            Self::Steady(Fair),
            Self::Steady(Mist),
            Self::Steady(Rain),
            Self::Steady(Clearing),
            Self::Changing,
            Self::Cycle,
        ]
    }

    fn to_possible_value(&self) -> Option<clap::builder::PossibleValue> {
        match self {
            Self::Steady(front) => front.to_possible_value(),
            Self::Cycle => Some(
                clap::builder::PossibleValue::new("cycle")
                    .help("Return to the seeded weather at --weather-minute"),
            ),
            Self::Changing => Some(
                clap::builder::PossibleValue::new("changing")
                    .help("Follow the inlet clock without a saved checkpoint"),
            ),
        }
    }
}

#[derive(Clone, Copy, Debug, ValueEnum, PartialEq, Eq)]
pub enum Task {
    #[value(help = "Open a Wayland window and follow the living world")]
    Watch,
    #[value(help = "Write one SDR PNG, with gaps between panels left black")]
    Still,
    #[value(help = "Write fixed-step RGBA frames to standard output or encode an MP4")]
    Record,
    #[value(help = "Measure serial Vulkan completions and write CSV to standard output")]
    Bench,
    #[value(help = "Trace bird centres on the GPU and write JSON lines")]
    Track,
    #[value(help = "Print the checked content manifest")]
    Inspect,
    #[value(help = "Write a replayable Fjord opening as JSON, or check one with --replay")]
    Scene,
}

#[derive(Parser)]
#[command(version, about = "Murmuration · The Fjord, Vulkan study")]
pub struct Options {
    #[arg(value_enum, default_value = "watch")]
    pub task: Task,
    #[arg(
        long,
        exclusive = true,
        help = "List local Wayland connectors and their pixel sizes as JSON, then exit"
    )]
    pub list_screens: bool,
    #[arg(
        long,
        exclusive = true,
        value_name = "SEED",
        help = "Print the first twelve hours of seeded weather by minute as JSON, then exit"
    )]
    pub forecast: Option<u32>,
    #[arg(
        long,
        exclusive = true,
        help = "Print option names and the maximum Studio capture offset as JSON, then exit"
    )]
    pub studio_info: bool,
    #[arg(
        long,
        help = "Scene data, defaults to Fjord.pack beside this executable"
    )]
    pub pack: Option<PathBuf>,
    #[arg(long, value_name = "DIRECTORY", conflicts_with_all = ["weather", "bookmarks", "replay"], help = "Remember Fjord weather across visits to this world and seed")]
    pub state: Option<PathBuf>,
    #[arg(long, value_enum, conflicts_with_all = ["bookmarks", "replay"], help = "Choose the weather for playback or capture")]
    pub weather: Option<Weather>,
    #[arg(
        long,
        requires = "weather",
        value_name = "MINUTE",
        help = "With --weather cycle, start 0–720 minutes into a fresh weather history"
    )]
    pub weather_minute: Option<u16>,
    #[arg(long, value_enum, conflicts_with_all = ["cue", "bookmarks", "replay"],
          help = "Use the calendar sky at the current UTC time or --moment seconds from 2026-01-01")]
    pub sky: Option<crate::sky::Sky>,
    #[arg(long, value_enum, conflicts_with_all = ["bookmarks", "replay"],
          help = "Hold a season or follow the date with --sky. Omit for the original landscape")]
    pub season: Option<crate::landscape::Season>,
    #[arg(
        long,
        value_name = "DIRECTORY",
        help = "Press H to keep the last submitted picture as a scene bookmark"
    )]
    pub bookmarks: Option<PathBuf>,
    #[arg(
        long,
        conflicts_with = "idle",
        help = "Press F12 to end an interactive flight and write its picture as PNG to stdout"
    )]
    pub snapshot: bool,
    #[arg(
        long,
        requires_all = ["snapshot", "ready"],
        conflicts_with_all = ["state", "bookmarks"],
        help = "Return a replayable paused time and camera on stderr after an F12 picture"
    )]
    pub snapshot_mark: bool,
    #[arg(
        long,
        conflicts_with = "stats",
        help = "Print ready once on standard error after the first standalone picture"
    )]
    pub ready: bool,
    #[arg(
        long,
        value_name = "SECONDS",
        value_parser = clap::value_parser!(u64).range(1..=86400),
        help = "End a standalone visit after this many real seconds from the first picture"
    )]
    pub stop_after: Option<u64>,
    #[arg(long, value_name = "FILE", conflicts_with_all = ["cue", "moment", "seed", "detail"], help = "Open a Studio scene or study bookmark, optionally shifted in world seconds by --at")]
    pub replay: Option<PathBuf>,
    #[arg(skip)]
    pub replay_time: Option<f64>,
    #[arg(
        long,
        value_name = "TIME",
        value_parser = crate::mark::Mark::parse,
        conflicts_with_all = ["at", "from_launch", "at_mark"],
        help = "With scene, suggest a time from launch (m:ss, m:ss.sss, m:ss:ff or m:ss:ff.cc, up to 20:00)"
    )]
    pub mark: Option<crate::mark::Mark>,
    #[arg(
        long,
        help = "With scene, list the scheduled spectacles in the first 20 minutes as JSON"
    )]
    pub spectacle_times: bool,
    #[arg(
        long,
        requires = "replay",
        conflicts_with_all = ["at", "from_launch", "sample_at", "idle"],
        help = "Steer from launch to the saved time in still, record or watch (opens paused)"
    )]
    pub at_mark: bool,
    #[arg(long, value_parser=parse_size, value_name="WxH", help="Canvas in pixels, default 1280x720 in a window or 1920x1080 offline")]
    pub size: Option<[u32; 2]>,
    #[arg(long,value_parser=parse_panel,value_delimiter=',',value_name="WxH+X+Y,...",help="Crops on a single canvas, measured from top left")]
    pub panels: Vec<[u32; 4]>,
    #[arg(long, value_parser=parse_panel, value_name="WxH+X+Y", help="Choose a panel for portraits and flight paths in still, record or track")]
    pub portrait_area: Option<[u32; 4]>,
    #[arg(
        long,
        value_parser = parse_size,
        value_name = "WxH",
        help = "Write just one crop at its output resolution in still or record"
    )]
    pub panel_size: Option<[u32; 2]>,
    #[arg(
        long,
        help = "Direct a flight, e.g. gathering, awakening, gaze, catchlight or answer"
    )]
    pub cue: Option<String>,
    #[arg(long, value_parser=time,allow_hyphen_values=true,help="Override the light and time at the start of a cue, in world seconds")]
    pub moment: Option<f64>,
    #[arg(long,default_value="0",value_parser=time,allow_hyphen_values=true,help="Start this many world seconds into the flight")]
    pub at: f64,
    #[arg(
        long,
        help = "Advance the flock through --at (0–1200 world seconds) in still, record, track or paused watch"
    )]
    pub from_launch: bool,
    #[arg(
        long,
        conflicts_with_all = ["replay", "bookmarks", "idle", "panels", "portrait_area"],
        help = "Keep a still, 30 or 60 fps MP4 preview (up to 30 s) or marked F12 frame for new views on a private stdin pipe"
    )]
    pub hold_shot: bool,
    #[arg(long, default_value_t = 9801)]
    pub seed: u32,
    #[arg(long, default_value_t = 0, value_parser = clap::value_parser!(u32).range(0..=fjord::flock::STAGGER_ABOVE as i64), conflicts_with_all = ["bookmarks","replay"], help = "Add a steering bank of up to 8192 birds, 0 for the original study")]
    pub flock: u32,
    #[arg(long, help = "Hold the camera still")]
    pub locked: bool,
    #[arg(
        long,
        value_name = "ZOOM,LEFT,TOP",
        value_parser = parse_framing,
        conflicts_with_all = ["bookmarks", "replay"],
        help = "Frame a fixed view with 100–200% zoom and horizontal and vertical positions from 0 to 100"
    )]
    pub framing: Option<crate::framing::Framing>,
    #[arg(long, help = "Open on the selected instant and wait for Space")]
    pub paused: bool,
    #[arg(long, help = "Omit spectacles")]
    pub natural: bool,
    #[arg(
        long,
        value_enum,
        value_delimiter = ',',
        value_name = "NAMES",
        conflicts_with = "bookmarks",
        help = "Skip these spectacles and their shortcuts (comma-separated)"
    )]
    pub exclude: Vec<crate::world::Spectacle>,
    #[arg(long, help = "Use the slower, fixed, reduced-motion choreography")]
    pub gentle: bool,
    #[arg(
        long,
        default_value = "100",
        value_name = "PERCENT",
        conflicts_with = "bookmarks",
        help = "Limit flight speed without changing the camera or flock (25–100)"
    )]
    pub speed: crate::speed::Speed,
    #[arg(long, help = "Lower brightness")]
    pub dim: bool,
    #[arg(
        long,
        help = "Soften the change in light during The Eclipse and The Passage"
    )]
    pub soft_light: bool,
    #[arg(
        long,
        default_value = "100",
        value_name = "PERCENT",
        help = "Limit the brightest SDR channel after composition (1–100)"
    )]
    pub highlights: fjord::highlights::Highlights,
    #[arg(long,default_value_t=60,value_parser=clap::value_parser!(u32).range(1..=360),help="Frame cap or fixed capture rate")]
    pub fps: u32,
    #[arg(long, help = "Limit watch to 30 fps while a system battery discharges")]
    pub follow_power: bool,
    #[arg(long, default_value_t = 1, value_parser=clap::value_parser!(u32).range(1..=256), help="Instants of linear light per picture in still or record")]
    pub exposures: u32,
    #[arg(
        long,
        value_name = "DEGREES",
        help = "Shutter angle for multiple exposures, default 168"
    )]
    pub shutter: Option<f64>,
    #[arg(long, help = "Serial completion trial without frame pacing")]
    pub uncapped: bool,
    #[arg(long,default_value_t=300,value_parser=clap::value_parser!(u32).range(1..),help="Frames in a recording or measured trial")]
    pub frames: u32,
    #[arg(
        long, value_name = "0,S,...", value_delimiter = ',', value_parser = time,
        conflicts_with_all = ["fps", "frames", "mp4", "exposures", "shutter", "from_launch"],
        help = "Sample a flight at increasing world offsets from 0 to 1200 seconds in track or raw record"
    )]
    pub sample_at: Vec<f64>,
    #[arg(
        long,
        default_value_t = 60,
        help = "Warmup frames before a measured trial"
    )]
    pub warmup: u32,
    #[arg(long, help = "Use a single sample in the foreground")]
    pub single_sample: bool,
    #[arg(
        long,
        value_enum,
        default_value = "full",
        help = "Cloud, reflection and distant flock detail (Low also uses one foreground sample)"
    )]
    pub detail: crate::quality::Detail,
    #[arg(long, help = "Adjust detail and live frame rate under sustained load")]
    pub adaptive: bool,
    #[arg(
        long,
        default_value = "Fjord.png",
        help = "PNG destination for a still"
    )]
    pub output: PathBuf,
    #[arg(
        long,
        value_name = "FILE",
        conflicts_with = "output",
        help = "Encode H.264 with local FFmpeg, silent by default"
    )]
    pub mp4: Option<PathBuf>,
    #[arg(
        long,
        value_name = "WATER,WIND,WINGS",
        requires = "mp4",
        conflicts_with_all = ["idle", "audio"],
        value_parser = parse_mix,
        help = "Add synthesized ambience to this MP4 only (0 to 100 per layer, up to 30 seconds)"
    )]
    pub clip_mix: Option<[u8; 3]>,
    #[arg(long, help = "Open a borderless fullscreen window")]
    pub fullscreen: bool,
    #[arg(
        long,
        help = "Open one fullscreen view per Wayland output, in layout order"
    )]
    pub span: bool,
    #[arg(
        long,
        conflicts_with_all = ["span", "panels", "fullscreen"],
        help = "Fit the same uncropped picture on every Wayland output"
    )]
    pub mirror: bool,
    #[arg(
        long,
        conflicts_with = "panels",
        value_delimiter = ',',
        value_name = "OUTPUT,...",
        help = "Show the flight only on these Wayland outputs, leaving the others black"
    )]
    pub show_on: Vec<String>,
    #[arg(
        long,
        requires = "span",
        conflicts_with_all = ["panels", "size", "bookmarks"],
        value_name = "OUTPUT,LEFT,TOP,WIDTH,HEIGHT",
        help = "Place one panorama screen by its lit edges in millimetres. Repeat for each screen"
    )]
    pub screen_mm: Vec<crate::calibration::Measurement>,
    #[arg(
        long,
        help = "Use the idle opening in watch, still, record or track. Live playback fades in and dismisses on input"
    )]
    pub idle: bool,
    #[arg(
        long,
        requires = "idle",
        help = "Keep an idle preview playing when the pointer moves. Click or press a key to return"
    )]
    pub ignore_pointer_motion: bool,
    #[arg(
        long,
        help = "Play quiet environmental sound with pw-cat during watch (ignored in idle)"
    )]
    pub audio: bool,
    #[arg(
        long,
        value_name = "WATER,WIND,WINGS",
        requires = "audio",
        value_parser = parse_mix,
        help = "Environmental levels as three percentages from 0 to 100 (default 100,100,100)"
    )]
    pub mix: Option<[u8; 3]>,
    #[arg(long, help = "Accept one v1 idle session on a private stdin pipe")]
    pub desktop_v1: bool,
    #[arg(long, help = "Print window and frame statistics on standard error")]
    pub stats: bool,
    #[arg(
        long,
        value_name = "FILE",
        help = "Log per-window queue presentation calls in CSV"
    )]
    pub timings: Option<PathBuf>,
    #[arg(
        long,
        value_name = "FILE",
        help = "Log CPU phases and asynchronous GPU time to a new CSV during watch"
    )]
    pub diagnostics: Option<PathBuf>,
    #[arg(
        long,
        value_name = "FILE",
        requires = "timings",
        help = "Log Wayland presentation feedback and discarded frames in a second CSV"
    )]
    pub feedback: Option<PathBuf>,
}

pub(crate) fn parse_size(text: &str) -> Result<[u32; 2]> {
    let (w, h) = text.split_once('x').context("use WIDTHxHEIGHT")?;
    let result = [w.parse()?, h.parse()?];
    ensure!(
        result.iter().all(|&v| (1..=16384).contains(&v)),
        "dimensions must be 1–16384"
    );
    ensure!(result[0] * result[1] <= 48_000_000, "canvas exceeds 48 MP");
    Ok(result)
}

fn percentages(text: &str) -> Result<[u8; 3]> {
    let mut parts = text.split(',');
    let mut levels = [0; 3];
    for level in &mut levels {
        *level = parts
            .next()
            .and_then(|p| p.parse().ok())
            .context("expected three whole percentages")?;
    }
    ensure!(parts.next().is_none(), "expected exactly three percentages");
    Ok(levels)
}

fn parse_mix(text: &str) -> Result<[u8; 3]> {
    let levels = percentages(text)?;
    ensure!(
        levels.iter().all(|&n| n <= 100),
        "use water,wind,wings percentages from 0 to 100"
    );
    Ok(levels)
}

fn parse_framing(text: &str) -> Result<crate::framing::Framing> {
    percentages(text)?.try_into()
}

fn parse_panel(text: &str) -> Result<[u32; 4]> {
    let (size, origin) = text.split_once('+').context("use WIDTHxHEIGHT+X+Y")?;
    let [w, h] = parse_size(size)?;
    let (x, y) = origin.split_once('+').context("expected two offsets")?;
    Ok([x.parse()?, y.parse()?, w, h])
}

pub fn time(s: &str) -> Result<f64> {
    let t = s.parse::<f64>()?;
    ensure!(t.abs() < 1e10, "time is outside the supported range");
    Ok(t)
}

pub fn epoch() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs_f64()
        - 1767225600.
}

impl Options {
    pub fn cli() -> clap::Command {
        // Keep new Studio switches out of the desktop session by default.
        Self::command().mut_args(|arg| match arg.get_id().as_str() {
            "task" | "desktop_v1" | "pack" | "state" | "stats" => arg,
            _ => arg.conflicts_with("desktop_v1"),
        })
    }

    pub fn studio_info() -> serde_json::Value {
        let options: Vec<_> = Self::cli()
            .get_arguments()
            .filter_map(|arg| arg.get_long())
            .map(|name| format!("--{name}"))
            .collect();
        serde_json::json!({
            "options": options,
            "max_lead_seconds": MAX_LEAD_SECONDS as u32,
            "watch_from_launch": true,
            "held_advance": true,
            "held_rewind": true,
            "held_snapshot": true,
            "held_clip": true,
            "held_clip_fps": CLIP_FPS,
            "clip_mix": true,
            "pause_after_playback": true,
            "paused_step_fps": PAUSED_STEP_FPS,
            "paused_half_steps": true,
            "mark_subframes": crate::mark::SUBFRAMES,
            "paused_back_frames": PAUSED_BACK_FRAMES,
            "paused_history_keys": true,
        })
    }

    pub fn multi_output(&self) -> bool {
        self.span || self.mirror
    }

    pub fn selected_output(&self, name: Option<&str>) -> bool {
        self.show_on.is_empty() || self.show_on.iter().any(|n| Some(n.as_str()) == name)
    }

    pub fn allowed_cue(&self) -> Option<String> {
        self.cue
            .as_ref()
            .filter(|name| !crate::world::Spectacle::excluded(name, &self.exclude))
            .cloned()
    }

    pub fn check(&self) -> Result<()> {
        crate::calibration::check(&self.screen_mm)?;
        Weather::check_cycle(self.weather, self.weather_minute)?;
        if !self.show_on.is_empty() {
            ensure!(self.multi_output(), "--show-on requires --span or --mirror");
            ensure!(
                self.show_on.len() <= 8
                    && self.show_on.iter().enumerate().all(|(i, name)| {
                        crate::calibration::valid_name(name) && !self.show_on[..i].contains(name)
                    }),
                "choose up to eight distinct Wayland output names"
            );
        }
        ensure!(
            self.speed.normal() || (self.task != Task::Inspect && self.bookmarks.is_none()),
            "--speed needs playback or capture without study bookmarks"
        );
        crate::world::Spectacle::check(&self.exclude)?;
        ensure!(
            self.exclude.is_empty() || (self.task != Task::Inspect && self.bookmarks.is_none()),
            "--exclude needs playback or capture without study bookmarks"
        );
        ensure!(
            !self.soft_light || (self.task != Task::Inspect && self.bookmarks.is_none()),
            "--soft-light needs a flight without study bookmarks"
        );
        ensure!(
            self.highlights.full()
                || (self.bookmarks.is_none()
                    && matches!(
                        self.task,
                        Task::Watch | Task::Still | Task::Record | Task::Scene
                    )),
            "--highlights needs a flight or capture without study bookmarks"
        );
        ensure!(
            self.framing.is_none() || (self.task != Task::Inspect && (self.locked || self.gentle)),
            "--framing needs a fixed camera (--locked or --gentle)"
        );
        if let Some(season) = self.season {
            ensure!(
                self.task != Task::Inspect && self.bookmarks.is_none(),
                "--season needs a flight without study bookmarks"
            );
            ensure!(
                season != crate::landscape::Season::Calendar || self.sky.is_some(),
                "--season calendar requires --sky"
            );
        }
        if self.hold_shot {
            let clip = self.task == Task::Record
                && self.mp4.is_some()
                && CLIP_FPS.contains(&self.fps)
                && self.frames <= 30 * self.fps;
            ensure!(
                (((self.task == Task::Still || clip) && self.from_launch)
                    || (self.task == Task::Watch && self.snapshot_mark))
                    && self.flock > 0
                    && self.exposures == 1
                    && self.sky != Some(crate::sky::Sky::Local),
                "--hold-shot needs a --from-launch still or short 30 or 60 fps MP4, or --snapshot-mark, with a flock and an unused stdin pipe"
            );
        }
        if self.snapshot_mark {
            ensure!(
                !self.desktop_v1
                    && self.replay_time.is_none()
                    && (self.from_launch || self.at == 0.)
                    && self.sky != Some(crate::sky::Sky::Local)
                    && self.weather.is_some()
                    && (self.moment.is_some() || self.allowed_cue().is_some())
                    && crate::mark::Mark::stepped(self.at, 0).is_some(),
                "--snapshot-mark needs chosen light, weather and an exact time in 1/6000 s from launch"
            );
        }
        if let Some(sky) = self.sky {
            ensure!(
                self.task != Task::Inspect && self.cue.is_none() && self.bookmarks.is_none(),
                "--sky requires an undirected flight without study bookmarks"
            );
            ensure!(
                self.task != Task::Scene || sky == crate::sky::Sky::Fjord,
                "a private sky cannot be shared"
            );
            let moment = self.moment.unwrap_or_else(epoch);
            ensure!(
                CALENDAR.contains(&moment) && CALENDAR.contains(&(moment + self.at)),
                "choose a calendar opening from 2000 through 2099 UTC"
            );
        }
        if !self.sample_at.is_empty() {
            ensure!(
                matches!(self.task, Task::Track | Task::Record),
                "--sample-at requires track or raw record"
            );
            ensure!(
                self.sample_at[0] == 0.
                    && self
                        .sample_at
                        .windows(2)
                        .all(|p| p[0] < p[1] && p[1] <= MAX_LEAD_SECONDS),
                "start --sample-at at zero and increase up to {MAX_LEAD_SECONDS} world seconds"
            );
        }
        ensure!(
            !self.idle
                || matches!(
                    self.task,
                    Task::Watch | Task::Still | Task::Record | Task::Track
                ),
            "--idle requires watch, still, record or track"
        );
        ensure!(
            self.mark.is_none() || self.task == Task::Scene,
            "--mark requires scene"
        );
        ensure!(
            !self.at_mark
                || (self.from_launch
                    && matches!(self.task, Task::Watch | Task::Still | Task::Record)),
            "--at-mark needs a marked Studio scene for watch, still or record"
        );
        if self.from_launch {
            ensure!(
                matches!(self.task, Task::Still | Task::Record | Task::Track)
                    || (self.task == Task::Watch
                        && self.paused
                        && !self.idle
                        && self.state.is_none()
                        && self.replay_time.is_none()),
                "--from-launch requires still, record, track or watch --paused without idle, state or a study bookmark"
            );
            ensure!(
                (0.0..=MAX_LEAD_SECONDS).contains(&self.at),
                "--from-launch needs --at between 0 and {MAX_LEAD_SECONDS} world seconds"
            );
        }
        ensure!(
            self.flock == 0 || self.task != Task::Inspect,
            "--flock requires playback or capture"
        );
        ensure!(
            self.state.is_none() || self.task == Task::Watch,
            "--state requires watch"
        );
        ensure!(
            self.weather.is_none() || self.task != Task::Inspect,
            "--weather requires playback or capture"
        );
        ensure!(
            self.bookmarks.is_none() || (self.task == Task::Watch && !self.idle),
            "--bookmarks requires an interactive window"
        );
        ensure!(
            self.replay.is_none()
                || matches!(
                    self.task,
                    Task::Watch | Task::Still | Task::Record | Task::Scene
                ),
            "--replay requires watch, still, record or scene"
        );
        ensure!(
            !self.spectacle_times || (self.task == Task::Scene && self.cue.is_none()),
            "--spectacle-times needs a scene without a directed cue"
        );
        if self.task == Task::Scene {
            ensure!(
                self.at == 0.
                    && self.weather.is_some()
                    && (self.moment.is_some() || self.cue.is_some()),
                "a Studio scene needs --weather and either --moment or --cue, at launch"
            );
        }
        if let Some(replay) = &self.replay {
            ensure!(
                self.timings.as_ref() != Some(replay)
                    && self.feedback.as_ref() != Some(replay)
                    && !(self.task == Task::Still && &self.output == replay),
                "keep the bookmark separate from the output files"
            );
        }
        ensure!(
            self.feedback.is_none() || self.feedback != self.timings,
            "use separate files for frame submissions and compositor feedback"
        );
        if let Some(trace) = &self.diagnostics {
            ensure!(self.task == Task::Watch, "--diagnostics requires watch");
            ensure!(
                [&self.timings, &self.feedback, &self.replay, &self.pack]
                    .into_iter()
                    .all(|path| path.as_ref() != Some(trace)),
                "use a separate new file for --diagnostics"
            );
        }
        ensure!(
            self.task == Task::Watch
                || (!self.fullscreen
                    && !self.multi_output()
                    && !self.snapshot
                    && !self.follow_power
                    && !self.ignore_pointer_motion
                    && !self.ready
                    && self.stop_after.is_none()
                    && !self.audio
                    && !self.paused
                    && self.timings.is_none()),
            "window options require watch"
        );
        ensure!(
            self.task != Task::Watch || self.panels.is_empty() || self.span,
            "watch with explicit crops requires --span"
        );
        ensure!(
            !self.uncapped || self.task == Task::Bench,
            "--uncapped requires bench"
        );
        ensure!(
            !self.adaptive || matches!(self.task, Task::Bench | Task::Watch),
            "--adaptive requires watch or bench"
        );
        ensure!(
            self.panel_size.is_none()
                || (matches!(self.task, Task::Still | Task::Record) && self.panels.len() == 1),
            "--panel-size requires still or record and exactly one crop in --panels"
        );
        ensure!(
            self.exposures == 1 || matches!(self.task, Task::Still | Task::Record),
            "--exposures requires still or record"
        );
        if let Some(angle) = self.shutter {
            ensure!(self.exposures > 1, "--shutter requires multiple exposures");
            ensure!(
                angle > 0. && angle <= 360.,
                "shutter angle must be greater than zero and at most 360 degrees"
            );
        }
        let layout = self.layout()?;
        if let Some(levels) = self.clip_mix {
            // A held request enters here without going through clap.
            ensure!(
                self.mp4.is_some() && !self.idle && self.frames <= 30 * self.fps,
                "--clip-mix needs a non-idle MP4 of up to 30 seconds"
            );
            ensure!(
                levels != [0; 3] && levels.iter().all(|&level| level <= 100),
                "choose water, wind and wings from 0 to 100 with at least one above zero"
            );
        }
        if let Some(path) = &self.mp4 {
            ensure!(self.task == Task::Record, "--mp4 requires record");
            let size = self.panel_size.unwrap_or(layout.size);
            ensure!(
                size.iter().all(|v| v % 2 == 0),
                "MP4 dimensions must be even"
            );
            ensure!(
                path.extension()
                    .is_some_and(|v| v.eq_ignore_ascii_case("mp4")),
                "use a .mp4 destination"
            );
        }
        if let Some(area) = self.portrait_area {
            ensure!(
                matches!(self.task, Task::Still | Task::Record | Task::Track),
                "--portrait-area requires still, record or track"
            );
            check_portrait(layout.size, area)?;
        }
        Ok(())
    }

    pub fn layout(&self) -> Result<Layout> {
        let default = if self.task == Task::Watch {
            [1280, 720]
        } else {
            [1920, 1080]
        };
        Layout::new(self.size.unwrap_or(default), self.panels.clone())
    }

    pub fn samples(&self) -> u32 {
        if self.single_sample { 1 } else { 4 }
    }

    pub fn frame_count(&self) -> u32 {
        if self.task == Task::Still {
            1
        } else if self.sample_at.is_empty() {
            self.frames
        } else {
            self.sample_at.len() as u32
        }
    }

    pub fn exposure_offset(&self, tap: u32) -> f64 {
        crate::shutter::offset(tap, self.exposures, self.shutter.unwrap_or(168.), self.fps)
    }

    pub fn pack_path(&self) -> Result<PathBuf> {
        if let Some(path) = &self.pack {
            return Ok(path.clone());
        }
        Ok(std::env::current_exe()?.with_file_name("Fjord.pack"))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clip_mix_is_a_separate_choice_for_one_offline_mp4() {
        let accepts = |extra: &[&str]| {
            let args = [
                "fjord",
                "record",
                "--mp4",
                "film.mp4",
                "--clip-mix",
                "70,40,0",
            ];
            Options::try_parse_from(args.into_iter().chain(extra.iter().copied()))
                .is_ok_and(|o| o.check().is_ok())
        };
        assert!(accepts(&[]));
        assert!(accepts(&[
            "--fps", "30", "--frames", "900", "--speed", "37"
        ]));
        assert!(accepts(&[
            "--fps",
            "24",
            "--frames",
            "24",
            "--exposures",
            "4"
        ]));
        assert!(!accepts(&["--fps", "30", "--frames", "901"]));
        for arg in ["--audio", "--idle"] {
            assert!(!accepts(&[arg]), "{arg}");
        }
        assert!(
            Options::cli()
                .try_get_matches_from([
                    "fjord",
                    "--desktop-v1",
                    "--clip-mix",
                    "10,90,30",
                    "--mp4",
                    "film.mp4"
                ])
                .is_err()
        );
        for bad in ["0,0,0", "3,101,0", "3,4", "0,-1,0", "2,3,4,5"] {
            assert!(
                !Options::try_parse_from([
                    "fjord",
                    "record",
                    "--mp4",
                    "film.mp4",
                    "--clip-mix",
                    bad
                ])
                .is_ok_and(|o| o.check().is_ok())
            );
        }
        for task in [
            "record", "watch", "still", "scene", "bench", "track", "inspect",
        ] {
            assert!(
                !Options::try_parse_from(["fjord", task, "--clip-mix", "10,90,30"])
                    .is_ok_and(|o| o.check().is_ok())
            );
        }
        assert_eq!(Options::studio_info()["clip_mix"], true);
    }

    #[test]
    fn a_time_mark_is_only_for_explicit_scene_work() {
        assert!(Options::try_parse_from(["fjord", "watch", "--at-mark"]).is_err());
        for flags in [
            &["--mark", "0:09:01"][..],
            &["--replay", "turn.json", "--at-mark"],
        ] {
            assert!(
                Options::cli()
                    .try_get_matches_from(
                        ["fjord", "watch", "--desktop-v1"]
                            .into_iter()
                            .chain(flags.iter().copied())
                    )
                    .is_err()
            );
        }
    }

    #[test]
    fn idle_openings_can_be_recorded_without_window_controls() {
        let accepts = |task, flags: &[&str]| {
            Options::try_parse_from(
                ["fjord", task, "--idle"]
                    .into_iter()
                    .chain(flags.iter().copied()),
            )
            .is_ok_and(|opts| opts.check().is_ok())
        };
        assert!(accepts("watch", &[]));
        assert!(accepts(
            "watch",
            &["--ready", "--ignore-pointer-motion", "--stop-after", "15"]
        ));
        assert!(Options::try_parse_from(["fjord", "watch", "--ignore-pointer-motion"]).is_err());
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--ignore-pointer-motion"])
                .is_err()
        );
        for task in ["still", "record", "track"] {
            assert!(accepts(task, &["--flock", "1024", "--moment", "209076"]));
            for switch in [
                "--fullscreen",
                "--audio",
                "--ready",
                "--ignore-pointer-motion",
                "--snapshot",
                "--paused",
            ] {
                assert!(!accepts(task, &[switch]));
            }
        }
        assert!(!accepts(
            "scene",
            &["--moment", "209076", "--weather", "mist"]
        ));
        for task in ["inspect", "bench"] {
            assert!(!accepts(task, &[]));
        }
    }

    #[test]
    fn hold_shot_keeps_one_replayable_flock_without_taking_over_a_private_pipe() {
        let accepts = |task, flags: &[&str]| {
            Options::try_parse_from(
                [
                    "fjord",
                    task,
                    "--hold-shot",
                    "--from-launch",
                    "--at",
                    "19.5",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .is_ok_and(|opts| opts.check().is_ok())
        };
        assert!(accepts("still", &["--flock", "2048", "--sky", "fjord"]));
        let paused = [
            "--paused",
            "--ready",
            "--snapshot",
            "--snapshot-mark",
            "--moment",
            "691",
            "--weather",
            "fair",
            "--flock",
            "2048",
        ];
        assert!(accepts("watch", &paused));
        let live = Options::try_parse_from(
            ["fjord", "watch", "--hold-shot"]
                .into_iter()
                .chain(paused.into_iter().skip(1)),
        )
        .unwrap();
        live.check().unwrap();
        assert!(!live.from_launch && !live.paused);
        let still =
            Options::try_parse_from(["fjord", "still", "--hold-shot", "--flock", "16"]).unwrap();
        assert!(still.check().is_err());
        for flag in ["--paused", "--snapshot", "--snapshot-mark", "--ready"] {
            let missing = paused
                .into_iter()
                .filter(|&s| s != flag)
                .collect::<Vec<_>>();
            assert!(!accepts("watch", &missing), "{flag}");
        }
        assert!(!accepts("watch", &paused[..8]));
        for flags in [
            &["--sky", "local"][..],
            &["--idle"],
            &["--desktop-v1"],
            &["--panels", "320x180+0+0", "--span"],
        ] {
            assert!(!accepts("watch", &[&paused[..], flags].concat()));
        }
        for task in ["watch", "record", "bench", "scene", "track", "inspect"] {
            assert!(!accepts(task, &["--flock", "2048"]));
        }
        assert!(!accepts("still", &[]));
        for flags in [
            &["--idle"][..],
            &["--exposures", "3"],
            &["--sky", "local"],
            &["--panels", "320x180+0+0"],
            &["--portrait-area", "320x180+0+0"],
        ] {
            let extra = [&["--flock", "2048"][..], flags].concat();
            assert!(!accepts("still", &extra));
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--hold-shot"])
                .is_err()
        );
    }

    #[test]
    fn held_clip_is_a_short_studio_mp4_with_a_private_request_pipe() {
        let accepts = |flags: &[&str]| {
            Options::try_parse_from(
                [
                    "fjord",
                    "record",
                    "--hold-shot",
                    "--from-launch",
                    "--flock",
                    "16",
                ]
                .into_iter()
                .chain(flags.iter().copied()),
            )
            .is_ok_and(|opts| opts.check().is_ok())
        };
        let clip = ["--mp4", "preview.mp4", "--fps", "30"];
        assert!(accepts(&clip));
        assert!(accepts(&[&clip[..], &["--frames", "900"]].concat()));
        for extra in [
            &["--frames", "901"][..],
            &["--sky", "local"],
            &["--exposures", "2"],
            &["--idle"],
            &["--panels", "640x360+0+0"],
        ] {
            assert!(!accepts(&[&clip[..], extra].concat()), "{extra:?}");
        }
        assert!(!accepts(&["--fps", "30"]));
        let fast = ["--mp4", "preview.mp4", "--fps", "60"];
        assert!(accepts(&[&fast[..], &["--frames", "1800"]].concat()));
        assert!(!accepts(&[&fast[..], &["--frames", "1801"]].concat()));
        for fps in ["24", "48", "120"] {
            assert!(!accepts(&["--mp4", "preview.mp4", "--fps", fps]));
        }
        assert_eq!(
            Options::studio_info()["held_clip_fps"],
            serde_json::json!([30, 60])
        );
        assert_eq!(Options::studio_info()["held_clip"], true);
    }

    #[test]
    fn studio_can_check_the_player_without_starting_a_visit() {
        let info = Options::studio_info();
        assert_eq!(info["max_lead_seconds"], 1200);
        for name in [
            "--from-launch",
            "--follow-power",
            "--ignore-pointer-motion",
            "--hold-shot",
            "--soft-light",
            "--spectacle-times",
        ] {
            assert!(
                info["options"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .any(|s| s == name)
            );
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--studio-info"])
                .is_ok()
        );
        for flag in [
            "--desktop-v1",
            "watch",
            "scene",
            "--list-screens",
            "--stats",
        ] {
            assert!(
                Options::cli()
                    .try_get_matches_from(["fjord", "--studio-info", flag])
                    .is_err()
            );
        }
    }

    #[test]
    fn listing_screens_is_separate_from_playback_and_the_desktop() {
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--list-screens"])
                .is_ok()
        );
        for flag in ["--span", "--stats", "--desktop-v1", "scene", "watch"] {
            assert!(
                Options::cli()
                    .try_get_matches_from(["fjord", "--list-screens", flag])
                    .is_err()
            );
        }
    }

    #[test]
    fn only_selected_outputs_join_the_flight() {
        let opts = Options::try_parse_from(["fjord", "--span"]).unwrap();
        assert!(opts.selected_output(None) && opts.selected_output(Some("new")));
        for mode in ["--span", "--mirror"] {
            let opts = Options::try_parse_from(["fjord", mode, "--show-on", "A-1,B-2"]).unwrap();
            opts.check().unwrap();
            assert!(opts.selected_output(Some("A-1")) && opts.selected_output(Some("B-2")));
            assert!(!opts.selected_output(Some("A-12")) && !opts.selected_output(None));
        }
        for selection in [
            "a,,b",
            "a,a",
            "a b",
            "a/b",
            "a,b,c,d,e,f,g,h,i",
            &"a".repeat(129),
        ] {
            assert!(
                Options::try_parse_from(["fjord", "--span", "--show-on", selection])
                    .unwrap()
                    .check()
                    .is_err()
            );
        }
        assert!(
            Options::try_parse_from(["fjord", "--show-on", "a"])
                .unwrap()
                .check()
                .is_err()
        );
        for flags in [
            vec!["--desktop-v1"],
            vec!["--span", "--panels", "800x600+0+0"],
        ] {
            assert!(
                Options::cli()
                    .try_get_matches_from(["fjord", "--show-on", "a"].into_iter().chain(flags))
                    .is_err()
            );
        }
    }

    #[test]
    fn mirrors_are_an_alternative_to_a_span_in_standalone_watch() {
        let parse = |args: &[&str]| {
            Options::cli().try_get_matches_from(
                ["fjord", "watch", "--mirror"]
                    .into_iter()
                    .chain(args.iter().copied()),
            )
        };
        assert!(parse(&["--size", "1920x1080", "--paused"]).is_ok());
        for flags in [
            vec!["--fullscreen"],
            vec!["--span"],
            vec!["--panels", "800x600+0+0"],
            vec!["--desktop-v1"],
        ] {
            assert!(parse(&flags).is_err());
        }
        for task in ["record", "track", "still", "scene", "inspect", "bench"] {
            let options = Options::try_parse_from(["fjord", task, "--mirror"]).unwrap();
            assert!(options.check().is_err());
        }
    }

    #[test]
    fn speed_stays_bounded_and_out_of_desktop_v1_and_study_bookmarks() {
        let accepts = |args: &[&str]| {
            Options::cli()
                .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
                .is_ok()
        };
        for speed in ["25", "48", "75", "100"] {
            assert!(accepts(&["watch", "--speed", speed]));
            assert!(accepts(&["record", "--speed", speed, "--gentle"]));
            assert!(accepts(&["track", "--speed", speed, "--sample-at", "0,1"]));
            assert!(!accepts(&["watch", "--desktop-v1", "--speed", speed]));
            assert!(!accepts(&[
                "watch",
                "--bookmarks",
                "pins",
                "--speed",
                speed
            ]));
        }
        for speed in ["0", "24", "101", "302", "0.5", "50%", "fast", "-5"] {
            assert!(!accepts(&["watch", "--speed", speed]));
        }
        assert!(
            Options::try_parse_from(["fjord", "inspect", "--speed", "50"])
                .unwrap()
                .check()
                .is_err()
        );
    }

    #[test]
    fn exclusions_are_distinct_spectacles_and_never_desktop_policy() {
        let accepts = |task, names, extra: &[&str]| {
            Options::try_parse_from(
                ["fjord", task, "--exclude", names]
                    .into_iter()
                    .chain(extra.iter().copied()),
            )
            .is_ok_and(|options| options.check().is_ok())
        };
        let all = "great,eclipse,passage,plume,still,inversion,leviathan,awakening,last";
        for task in ["watch", "still", "record", "track", "bench"] {
            assert!(accepts(task, all, &[]));
            assert!(accepts(task, "passage", &["--gentle", "--natural"]));
        }
        assert!(!accepts("inspect", "passage", &[]));
        assert!(!accepts("watch", "still", &["--bookmarks", "album"]));
        for names in [
            "",
            "Passage",
            "great,great",
            "plume,",
            "last, eclipse",
            "gaze",
            "free",
        ] {
            assert!(!accepts("watch", names, &[]), "{names}");
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--exclude", "last"])
                .is_err()
        );
    }

    #[test]
    fn held_seasons_and_calendar_dates_have_separate_inputs() {
        let accepts = |extra: &[&str]| {
            Options::try_parse_from(["fjord"].into_iter().chain(extra.iter().copied()))
                .is_ok_and(|o| o.check().is_ok())
        };
        for season in ["winter", "summer", "autumn", "spring"] {
            for task in ["watch", "still", "record", "bench", "track"] {
                assert!(accepts(&[task, "--season", season]));
            }
            assert!(accepts(&["--cue", "great", "--season", season]));
            assert!(accepts(&["--sky", "fjord", "--season", season]));
            assert!(!accepts(&["inspect", "--season", season]));
            assert!(!accepts(&["--bookmarks", "file", "--season", season]));
            assert!(!accepts(&["--replay", "file", "--season", season]));
            assert!(
                Options::cli()
                    .try_get_matches_from(["fjord", "--desktop-v1", "--season", season])
                    .is_err()
            );
        }
        assert!(accepts(&["--season", "calendar", "--sky", "local"]));
        assert!(accepts(&["--season", "calendar", "--sky", "fjord"]));
        assert!(!accepts(&["--season", "calendar", "--moment", "100"]));
        assert!(!accepts(&["--season", "snow"]));
    }

    #[test]
    fn calendar_light_needs_a_valid_opening_and_stays_out_of_idle_sessions() {
        let accepts = |task, sky, extra: &[&str]| {
            Options::try_parse_from(
                ["fjord", task, "--sky", sky]
                    .into_iter()
                    .chain(extra.iter().copied()),
            )
            .is_ok_and(|o| o.check().is_ok())
        };
        for sky in ["local", "fjord"] {
            for task in ["watch", "still", "record", "track", "bench"] {
                assert!(accepts(task, sky, &[]));
                assert!(accepts(task, sky, &["--moment", "-820540800"]));
                assert!(!accepts(task, sky, &["--moment", "-820540801"]));
                assert!(!accepts(task, sky, &["--moment", "2335219200"]));
                assert!(!accepts(
                    task,
                    sky,
                    &["--moment", "2335219199", "--at", "1"]
                ));
            }
            for extra in [
                &["--cue", "great"][..],
                &["--replay", "scene"],
                &["--bookmarks", "place"],
            ] {
                assert!(!accepts("watch", sky, extra));
            }
            assert!(!accepts("inspect", sky, &[]));
            assert!(!accepts("scene", sky, &["--weather", "fair"]));
            assert_eq!(
                accepts("scene", sky, &["--weather", "fair", "--moment", "5"]),
                sky == "fjord"
            );
            assert!(
                Options::cli()
                    .try_get_matches_from(["fjord", "--desktop-v1", "--sky", sky])
                    .is_err()
            );
        }
    }

    #[test]
    fn sparse_samples_always_begin_at_the_first_exposure() {
        let accepts = |task, times, extra: &[&str]| {
            Options::try_parse_from(
                ["fjord", task, "--sample-at", times]
                    .into_iter()
                    .chain(extra.iter().copied()),
            )
            .is_ok_and(|o| o.check().is_ok())
        };
        for task in [
            "watch", "bench", "still", "inspect", "scene", "track", "record",
        ] {
            assert_eq!(
                accepts(task, "0,0.008,1.3,120,460.5,1060.3,1200", &[]),
                matches!(task, "track" | "record")
            );
        }
        for times in [
            "",
            "3",
            "0,1,1",
            "0,3,1",
            "0,-1",
            "0,1200.01",
            "0,NaN",
            "0,inf",
        ] {
            assert!(!accepts("track", times, &[]));
        }
        for extra in [
            &["--frames", "1"][..],
            &["--fps", "60"],
            &["--exposures", "2"],
            &["--from-launch"],
            &["--mp4", "test.mp4"],
        ] {
            assert!(!accepts("record", "0,1", extra));
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--sample-at", "0,1"])
                .is_err()
        );
    }

    #[test]
    fn only_an_even_recording_can_be_sent_to_an_encoder() {
        let check = |args: &[&str]| {
            Options::try_parse_from(["fjord"].into_iter().chain(args.iter().copied()))
                .is_ok_and(|o| o.check().is_ok())
        };
        for task in ["watch", "bench", "still", "inspect", "scene", "track"] {
            assert!(!check(&[task, "--mp4", "clip.mp4"]));
        }
        assert!(!check(&["record", "--mp4", "clip.png"]));
        assert!(!check(&[
            "record",
            "--mp4",
            "clip.mp4",
            "--output",
            "frame.png"
        ]));
        assert!(!check(&[
            "record", "--mp4", "clip.mp4", "--size", "495x270"
        ]));
        assert!(check(&["record", "--mp4", "clip.MP4"]));
        assert!(check(&["record", "--size", "495x270"]));
        for (size, valid) in [("248x136", true), ("248x135", false)] {
            assert_eq!(
                check(&[
                    "record",
                    "--mp4",
                    "clip.mp4",
                    "--size",
                    "495x270",
                    "--panels",
                    "495x270+0+0",
                    "--panel-size",
                    size
                ]),
                valid
            );
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--mp4", "out.mp4"])
                .is_err()
        );
    }

    #[test]
    fn a_lead_in_is_bounded_and_never_part_of_a_desktop_launch() {
        for task in ["still", "record", "track", "bench", "watch", "inspect"] {
            for offset in [
                "-1",
                "0",
                "19.5",
                "120",
                "120.1",
                "1060.3",
                "1200",
                "1200.01",
                "999999999",
            ] {
                let opts =
                    Options::try_parse_from(["fjord", task, "--at", offset, "--from-launch"])
                        .unwrap();
                assert_eq!(
                    opts.check().is_ok(),
                    matches!(task, "still" | "record" | "track")
                        && matches!(offset, "0" | "19.5" | "120" | "120.1" | "1060.3" | "1200")
                );
            }
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--from-launch"])
                .is_err()
        );
    }

    #[test]
    fn spectacle_times_never_launch_a_window_or_request_a_private_sky() {
        let check = |extra: &[&str]| {
            Options::try_parse_from(["fjord"].into_iter().chain(extra.iter().copied()).chain([
                "--spectacle-times",
                "--weather",
                "mist",
                "--moment",
                "165900",
            ]))
            .is_ok_and(|o| o.check().is_ok())
        };
        assert!(check(&["scene", "--sky", "fjord"]));
        for task in ["watch", "record", "still", "track", "bench", "inspect"] {
            assert!(!check(&[task]));
        }
        assert!(!check(&["scene", "--cue", "passage"]));
        assert!(!check(&["scene", "--sky", "local"]));
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--spectacle-times"])
                .is_err()
        );
    }

    #[test]
    fn watch_from_launch_is_a_paused_visit_without_a_live_checkpoint() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(
                ["fjord", "watch", "--from-launch", "--paused"]
                    .into_iter()
                    .chain(args.iter().copied()),
            )
            .is_ok_and(|opts| opts.check().is_ok())
        };
        assert!(accepts(&[
            "--at",
            "1200",
            "--flock",
            "2048",
            "--ready",
            "--snapshot"
        ]));
        assert!(accepts(&[
            "--replay",
            "visit.json",
            "--at",
            "19.5",
            "--mirror"
        ]));
        assert!(accepts(&["--at", "0", "--speed", "25", "--gentle"]));
        assert!(!accepts(&["--idle"]));
        assert!(!accepts(&["--state", "inlet"]));
        assert!(!accepts(&["--at", "-0.5"]));
        assert!(!accepts(&["--at", "1200.01"]));
        assert_eq!(Options::studio_info()["watch_from_launch"], true);
        assert_eq!(Options::studio_info()["paused_step_fps"], 30);
        assert_eq!(Options::studio_info()["paused_half_steps"], true);
        assert_eq!(Options::studio_info()["mark_subframes"], 200);
        assert_eq!(Options::studio_info()["paused_back_frames"], 30);
        assert_eq!(Options::studio_info()["paused_history_keys"], true);
        assert_eq!(Options::studio_info()["held_rewind"], true);
    }

    #[test]
    fn steering_is_explicit_and_never_silently_lost_in_a_bookmark() {
        for task in ["watch", "still", "track", "record", "bench"] {
            let args = Options::try_parse_from(["fjord", task, "--flock", "8192"]).unwrap();
            args.check().unwrap();
            assert_eq!(args.flock, 8192);
        }
        assert_eq!(Options::try_parse_from(["fjord"]).unwrap().flock, 0);
        assert!(
            Options::try_parse_from(["fjord", "inspect", "--flock", "1"])
                .unwrap()
                .check()
                .is_err()
        );
        assert!(Options::try_parse_from(["fjord", "--flock", "8193"]).is_err());
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--flock", "512"])
                .is_err()
        );
        for option in ["--replay", "--bookmarks"] {
            assert!(Options::try_parse_from(["fjord", "--flock", "512", option, "place"]).is_err());
        }
    }

    #[test]
    fn invalid_requests_do_not_reach_the_driver() {
        for arg in [
            ["--at", "NaN"],
            ["--size", "0x600"],
            ["--panel-size", "0x600"],
            ["--panel-size", "8192x8192"],
            ["--size", "32768x32768"],
            ["--fps", "0"],
            ["--panels", "100x100+1"],
            ["--feedback", "feedback.csv"],
        ] {
            assert!(Options::try_parse_from(["fjord", arg[0], arg[1]]).is_err());
        }
        let diagnostics =
            Options::try_parse_from(["fjord", "bench", "--diagnostics", "trace.csv"]).unwrap();
        assert!(diagnostics.check().is_err());
        let diagnostics =
            Options::try_parse_from(["fjord", "watch", "--diagnostics", "trace.csv"]).unwrap();
        assert!(diagnostics.check().is_ok());
        let args = Options::try_parse_from([
            "fjord",
            "still",
            "--size",
            "7680x2160",
            "--panels",
            "3840x2160+0+0,3840x2160+3840+0",
        ])
        .unwrap();
        assert_eq!(args.layout().unwrap().panels.len(), 2);
    }

    #[test]
    fn only_standalone_visits_can_follow_power() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(["fjord"].iter().chain(args))
                .is_ok_and(|options| options.check().is_ok())
        };
        assert!(accepts(&[
            "watch",
            "--follow-power",
            "--adaptive",
            "--fps",
            "60"
        ]));
        assert!(accepts(&["--follow-power", "--idle", "--ready", "--span"]));
        assert!(accepts(&["watch", "--follow-power", "--fps", "24"]));
        for task in ["record", "still", "bench", "track", "inspect", "scene"] {
            assert!(!accepts(&[task, "--follow-power"]));
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--follow-power"])
                .is_err()
        );
    }

    #[test]
    fn ready_is_only_for_standalone_launchers() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(["fjord"].iter().chain(args))
                .is_ok_and(|options| options.check().is_ok())
        };
        assert!(accepts(&["watch", "--ready", "--paused"]));
        assert!(accepts(&["--snapshot", "--ready", "--state", "inlet"]));
        assert!(accepts(&["watch", "--idle", "--ready"]));
        assert!(!accepts(&["watch", "--idle", "--ready", "--snapshot"]));
        for arg in [
            "--stats", "record", "still", "bench", "track", "inspect", "scene",
        ] {
            assert!(!accepts(&[arg, "--ready"]));
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--ready"])
                .is_err()
        );
    }

    #[test]
    fn a_snapshot_mark_needs_an_explicit_replayable_opening() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(
                [
                    "fjord",
                    "watch",
                    "--snapshot-mark",
                    "--ready",
                    "--snapshot",
                    "--paused",
                ]
                .into_iter()
                .chain(args.iter().copied()),
            )
            .is_ok_and(|o| o.check().is_ok())
        };
        assert!(accepts(&["--moment", "0", "--weather", "clearing"]));
        assert!(accepts(&[
            "--cue",
            "still",
            "--weather",
            "fair",
            "--from-launch",
            "--at",
            "9.1"
        ]));
        assert!(accepts(&[
            "--sky",
            "fjord",
            "--moment",
            "36",
            "--weather",
            "changing"
        ]));
        for args in [
            &["--weather", "rain"][..],
            &["--moment", "36"],
            &["--moment", "36", "--weather", "mist", "--at", "5"],
            &["--moment", "36", "--weather", "mist", "--sky", "local"],
            &[
                "--moment",
                "36",
                "--weather",
                "mist",
                "--bookmarks",
                "shots",
            ],
            &["--moment", "36", "--state", "weather"],
            &["--sky", "fjord", "--weather", "changing"],
            &["--moment", "36", "--weather", "fair", "--idle"],
        ] {
            assert!(!accepts(args), "{args:?}");
        }
        let args = [
            "fjord",
            "watch",
            "--ready",
            "--snapshot",
            "--snapshot-mark",
            "--paused",
            "--weather",
            "rain",
            "--moment",
            "0",
        ];
        let moving =
            Options::try_parse_from(args.into_iter().filter(|arg| *arg != "--paused")).unwrap();
        moving.check().unwrap();
        assert_eq!(Options::studio_info()["pause_after_playback"], true);
        for flag in ["--ready", "--snapshot"] {
            assert!(
                !Options::try_parse_from(args.into_iter().filter(|arg| *arg != flag))
                    .is_ok_and(|o| o.check().is_ok()),
                "{flag}"
            );
        }
        assert!(
            Options::cli()
                .try_get_matches_from(args.into_iter().chain(["--desktop-v1"]))
                .is_err()
        );
    }

    #[test]
    fn snapshots_need_a_deliberate_interactive_flight() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(["fjord"].iter().chain(args))
                .is_ok_and(|options| options.check().is_ok())
        };
        assert!(accepts(&["watch", "--snapshot", "--state", "inlet"]));
        assert!(accepts(&["--snapshot", "--mirror", "--show-on", "A"]));
        assert!(accepts(&["--snapshot", "--sky", "local", "--paused"]));
        assert!(accepts(&["--snapshot", "--replay", "flight.json"]));
        for arg in [
            "--idle", "record", "still", "bench", "track", "inspect", "scene",
        ] {
            assert!(!accepts(&[arg, "--snapshot"]));
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "watch", "--desktop-v1", "--snapshot"])
                .is_err()
        );
    }

    #[test]
    fn bookmarks_are_explicit_and_only_saved_while_watching() {
        let parse = |args| Options::try_parse_from(args).map(|options| options.check());
        assert!(
            parse(vec!["fjord", "--bookmarks", "shots"])
                .unwrap()
                .is_ok()
        );
        for task in ["still", "record", "track", "bench", "inspect"] {
            assert!(
                parse(vec!["fjord", task, "--bookmarks", "shots"])
                    .unwrap()
                    .is_err()
            );
        }
        assert!(
            parse(vec!["fjord", "--idle", "--bookmarks", "shots"])
                .unwrap()
                .is_err()
        );
        for task in ["watch", "still", "record"] {
            assert!(
                parse(vec!["fjord", task, "--replay", "wing.json", "--at", "-30"])
                    .unwrap()
                    .is_ok()
            );
        }
        for task in ["inspect", "track", "bench"] {
            assert!(
                parse(vec!["fjord", task, "--replay", "wing.json"])
                    .unwrap()
                    .is_err()
            );
        }
        for (name, value) in [
            ("--cue", "great"),
            ("--moment", "100"),
            ("--seed", "1"),
            ("--detail", "low"),
        ] {
            assert!(parse(vec!["fjord", "--replay", "wing.json", name, value]).is_err());
        }
    }

    #[test]
    fn a_seeded_weather_cycle_has_one_start_and_no_path_to_private_state() {
        use clap::FromArgMatches;
        let accepts = |args: &[&str]| {
            Options::cli()
                .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
                .and_then(|matches| Options::from_arg_matches(&matches))
                .is_ok_and(|options| options.check().is_ok())
        };
        for task in ["watch", "record", "still", "track"] {
            for minute in ["0", "60", "240", "720"] {
                assert!(accepts(&[
                    task,
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    minute
                ]));
            }
            assert!(!accepts(&[task, "--weather", "cycle"]));
            assert!(!accepts(&[task, "--weather-minute", "240"]));
            for bad in ["-1", "721", "60s", "65536", "4.5"] {
                assert!(!accepts(&[
                    task,
                    "--weather",
                    "cycle",
                    "--weather-minute",
                    bad
                ]));
            }
            for name in ["mist", "changing", "clearing"] {
                assert!(!accepts(&[
                    task,
                    "--weather",
                    name,
                    "--weather-minute",
                    "0"
                ]));
            }
        }
        for option in ["--state", "--replay", "--bookmarks"] {
            assert!(!accepts(&[
                "watch",
                "--weather",
                "cycle",
                "--weather-minute",
                "7",
                option,
                "file"
            ]));
        }
        assert!(!accepts(&[
            "watch",
            "--desktop-v1",
            "--weather",
            "cycle",
            "--weather-minute",
            "0"
        ]));
    }

    #[test]
    fn weather_is_explicit_and_persistent_state_belongs_to_a_single_live_world() {
        for task in ["still", "record", "track", "bench", "inspect"] {
            assert!(
                Options::try_parse_from(["fjord", task, "--state", "state"])
                    .unwrap()
                    .check()
                    .is_err()
            );
        }
        for arg in ["--replay", "--bookmarks", "--weather"] {
            assert!(Options::try_parse_from(["fjord", "--state", "state", arg, "mist"]).is_err());
        }
        for task in ["still", "record", "track", "bench", "watch"] {
            assert!(
                Options::try_parse_from(["fjord", task, "--weather", "rain"])
                    .unwrap()
                    .check()
                    .is_ok()
            );
        }
        assert!(
            Options::try_parse_from(["fjord", "--state", "state"])
                .unwrap()
                .check()
                .is_ok()
        );
    }

    #[test]
    fn presentation_feedback_has_a_separate_stream() {
        let parse = |path| {
            Options::try_parse_from(["fjord", "--timings", "queue.csv", "--feedback", path])
                .unwrap()
                .check()
        };
        assert!(parse("queue.csv").is_err());
        assert!(parse("feedback.csv").is_ok());
    }

    #[test]
    fn diagnostics_have_their_own_output_file() {
        for args in [
            vec!["--timings", "trace.csv"],
            vec!["--timings", "times.csv", "--feedback", "trace.csv"],
            vec!["--replay", "trace.csv"],
            vec!["--pack", "trace.csv"],
        ] {
            let options = Options::try_parse_from(
                ["fjord", "watch", "--diagnostics", "trace.csv"]
                    .into_iter()
                    .chain(args),
            )
            .unwrap();
            assert!(options.check().is_err());
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--diagnostics", "trace.csv"])
                .is_err()
        );
    }

    #[test]
    fn only_stills_and_recordings_can_hold_the_shutter_open() {
        for bad in ["0", "257", "-1"] {
            assert!(Options::try_parse_from(["fjord", "still", "--exposures", bad]).is_err());
        }
        for task in ["watch", "bench", "track", "inspect"] {
            let options = Options::try_parse_from(["fjord", task, "--exposures", "7"]).unwrap();
            assert!(options.check().is_err());
        }
        for task in ["still", "record"] {
            for angle in ["0", "360.001", "NaN", "inf"] {
                let options = Options::try_parse_from([
                    "fjord",
                    task,
                    "--exposures",
                    "7",
                    "--shutter",
                    angle,
                ])
                .unwrap();
                assert!(options.check().is_err());
            }
            for count in ["2", "7", "256"] {
                let options = Options::try_parse_from([
                    "fjord",
                    task,
                    "--exposures",
                    count,
                    "--shutter",
                    "360",
                ])
                .unwrap();
                options.check().unwrap();
            }
            let bare = Options::try_parse_from(["fjord", task, "--shutter", "84"]).unwrap();
            assert!(bare.check().is_err());
        }
    }

    #[test]
    fn only_a_standalone_watch_can_end_on_a_timer() {
        use clap::FromArgMatches;
        let accepts = |args: &[&str]| {
            Options::cli()
                .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
                .and_then(|m| Options::from_arg_matches(&m))
                .is_ok_and(|o| o.check().is_ok())
        };
        assert!(accepts(&["--stop-after", "1", "--paused"]));
        assert!(accepts(&["watch", "--span", "--stop-after", "86400"]));
        assert!(accepts(&["watch", "--idle", "--stop-after", "20"]));
        for value in ["0", "-1", "1.5", "86401"] {
            assert!(!accepts(&["--stop-after", value]));
        }
        for mode in ["still", "record", "bench", "track", "scene", "--desktop-v1"] {
            assert!(!accepts(&[mode, "--stop-after", "20"]), "{mode}");
        }
    }

    #[test]
    fn portraits_are_independent_of_capture_crops() {
        let parse = |task, cue, area| {
            Options::try_parse_from([
                "fjord",
                task,
                "--cue",
                cue,
                "--size",
                "3840x2560",
                "--portrait-area",
                area,
            ])
            .unwrap()
        };
        let area = "2400x1350+1440+100";
        for task in ["still", "record"] {
            for cue in ["profile", "lookout"] {
                let mut opts = parse(task, cue, area);
                opts.check().unwrap();
                opts.panels.push([0, 0, 1440, 2560]);
                opts.panel_size = Some([720, 1280]);
                opts.check().unwrap();
                assert_eq!(opts.portrait_area, Some([1440, 100, 2400, 1350]));
                for invalid in ["2400x1350+1441+100", "2400x1350+0+1211", "1x1+4294967295+0"] {
                    assert!(parse(task, cue, invalid).check().is_err());
                }
            }
            let clock = Options::try_parse_from([
                "fjord",
                task,
                "--moment",
                "292.25",
                "--size",
                "3840x2560",
                "--portrait-area",
                area,
            ])
            .unwrap();
            clock.check().unwrap();
            assert_eq!(clock.portrait_area, Some([1440, 100, 2400, 1350]));
            parse(task, "great", area).check().unwrap();
            assert!(parse(task, "great", "2400x1350+1441+100").check().is_err());
        }
        let mut tracking = parse("track", "great", area);
        tracking.panels.push([1440, 0, 2400, 1350]);
        tracking.check().unwrap();
        assert!(
            parse("track", "great", "2400x1350+1441+100")
                .check()
                .is_err()
        );
        tracking.panel_size = Some([1200, 675]);
        assert!(tracking.check().is_err());
        for task in ["watch", "bench", "inspect"] {
            assert!(parse(task, "profile", area).check().is_err());
        }
    }

    #[test]
    fn one_panel_can_have_its_own_capture_resolution() {
        let parse = |task, panels| {
            Options::try_parse_from([
                "fjord",
                task,
                "--size",
                "9728x4096",
                "--panels",
                panels,
                "--panel-size",
                "1440x2560",
            ])
            .unwrap()
        };
        for task in ["still", "record"] {
            let options = parse(task, "2304x4096+7424+0");
            options.check().unwrap();
            let layout = options.layout().unwrap();
            assert_eq!(layout.size, [9728, 4096]);
            assert_eq!(options.panel_size, Some([1440, 2560]));
            assert_eq!(layout.panels, [[7424, 0, 2304, 4096]]);
            assert!(parse(task, "2304x4096+7425+0").check().is_err());
            assert!(
                parse(task, "2304x4096+0+0,2304x4096+7424+0")
                    .check()
                    .is_err()
            );
        }
        for task in ["watch", "track", "bench", "inspect"] {
            assert!(parse(task, "2304x4096+0+0").check().is_err());
        }
        let missing =
            Options::try_parse_from(["fjord", "still", "--panel-size", "1440x2560"]).unwrap();
        assert!(missing.check().is_err());
    }

    #[test]
    fn hold_the_first_picture_only_in_a_window() {
        let args =
            Options::try_parse_from(["fjord", "--paused", "--moment", "91280", "--at", "812.25"])
                .unwrap();
        args.check().unwrap();
        assert!(args.paused);
        assert!(!args.locked);
        assert_eq!(args.moment.unwrap() + args.at, 92092.25);
        for task in ["still", "record", "bench", "track"] {
            let request = Options::try_parse_from(["fjord", task, "--paused"]).unwrap();
            assert!(request.check().is_err());
        }
    }
}
