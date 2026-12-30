mod check;
mod parse;
mod weather;

use crate::frame::Layout;
use anyhow::Result;
use clap::{CommandFactory, Parser, ValueEnum};
use parse::{parse_framing, parse_mix, parse_panel};
use std::path::PathBuf;

pub(crate) use parse::parse_size;
pub use parse::{epoch, time};
pub use weather::Weather;

pub const MAX_LEAD_SECONDS: f64 = 20. * 60.;
pub const CALENDAR: std::ops::Range<f64> = -820_540_800.0..2_335_219_200.0;
pub const PAUSED_STEP_FPS: u32 = 30;
pub const PAUSED_BACK_FRAMES: u32 = PAUSED_STEP_FPS;
pub const CLIP_FPS: [u32; 2] = [30, 60];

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
mod tests;
