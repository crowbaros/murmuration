//! Reject options that clap accepts but that cannot work together.
use super::{CALENDAR, CLIP_FPS, MAX_LEAD_SECONDS, Options, Task, Weather, epoch};
use crate::frame::check_portrait;
use anyhow::{Result, ensure};

impl Options {
    /// The first failure is the one reported, so the order matters.
    pub fn check(&self) -> Result<()> {
        crate::calibration::check(&self.screen_mm)?;
        Weather::check_cycle(self.weather, self.weather_minute)?;
        self.check_shown_outputs()?;
        self.check_flight()?;
        self.check_snapshots()?;
        self.check_sky()?;
        self.check_timeline()?;
        self.check_opening()?;
        self.check_files()?;
        self.check_playback()?;
        self.check_capture()?;
        Ok(())
    }

    fn check_shown_outputs(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_flight(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_snapshots(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_sky(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_timeline(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_opening(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_files(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_playback(&self) -> Result<()> {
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
        Ok(())
    }

    fn check_capture(&self) -> Result<()> {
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
}
