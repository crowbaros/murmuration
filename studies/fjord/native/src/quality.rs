use crate::{gpu::Renderer, timing::Timer, world::Scene};
use anyhow::Result;
use clap::ValueEnum;
use std::{sync::mpsc, time::Duration};

#[derive(
    Clone, Copy, Debug, Default, PartialEq, Eq, ValueEnum, serde::Serialize, serde::Deserialize,
)]
#[serde(rename_all = "lowercase")]
pub enum Detail {
    #[default]
    Full,
    Medium,
    Low,
}

impl Detail {
    pub fn samples(self, requested: u32) -> u32 {
        match self {
            Self::Low => 1,
            Self::Full | Self::Medium => requested,
        }
    }

    pub fn apply(self, scene: &mut Scene) {
        let scale = |size: &mut serde_json::Value, n: u64, d: u64| {
            for i in 0..2 {
                let extent = size[i].as_u64().unwrap();
                size[i] = serde_json::Value::from((extent * n).div_ceil(d).max(1));
            }
        };
        match self {
            Self::Full => {}
            Self::Medium => {
                scene.cloud_step = 1;
                scale(&mut scene.common["uMirrorPixels"], 3, 4);
            }
            Self::Low => {
                scene.cloud_step = 2;
                scale(&mut scene.common["uMirrorPixels"], 1, 2);
                let buffer = &mut scene.common["uBuffer"];
                scene.unscaled_buffer = Some([0, 1].map(|i| buffer[i].as_u64().unwrap() as u32));
                scale(buffer, 4, 5);
            }
        }
    }
}

#[derive(Default)]
pub struct Load {
    work: f64,
    budget: f64,
    streak: i8,
    periods: Vec<Duration>,
}

impl Load {
    fn limit(&mut self, fastest: Duration) -> Duration {
        if self.periods.first() != Some(&fastest) {
            self.periods.clear();
            self.periods.push(fastest);
            self.work = 0.;
            self.budget = 0.;
            self.streak = 0;
        }
        *self.periods.last().unwrap()
    }

    fn recover_below(&self) -> f64 {
        match self.periods.as_slice() {
            [.., previous, current] => 0.76 * previous.div_duration_f64(*current),
            _ => 0.57,
        }
    }

    pub fn observe(&mut self, detail: &mut Detail, work_ms: f64, budget_ms: f64) -> bool {
        if !work_ms.is_finite() || !budget_ms.is_finite() || work_ms < 0. || budget_ms <= 0. {
            return false;
        }
        self.work += work_ms;
        self.budget += budget_ms;
        if self.budget < 999.9 {
            return false;
        }
        let share = self.work / self.budget;
        self.work = 0.;
        self.budget = 0.;
        self.streak = if share > 0.93 {
            self.streak.max(0) + 1
        } else if share < self.recover_below() {
            self.streak.min(0) - 1
        } else {
            0
        };
        let before = *detail;
        if self.streak >= 2 {
            self.streak = 0;
            let slowest = Duration::from_secs_f64(1. / 30.);
            if before == Detail::Low
                && let Some(&current) = self.periods.last()
                && current < slowest
            {
                self.periods.push((current * 2).min(slowest));
                return true;
            }
            *detail = match before {
                Detail::Full => Detail::Medium,
                _ => Detail::Low,
            };
        } else if self.streak <= -8 {
            self.streak = 0;
            if self.periods.len() > 1 {
                self.periods.pop();
                return true;
            }
            *detail = match before {
                Detail::Low => Detail::Medium,
                _ => Detail::Full,
            };
        }
        before != *detail
    }
}

struct Reading {
    submission: u64,
    timer: Timer,
    cpu_ms: f64,
    budget_ms: f64,
    valid: bool,
}

pub struct GpuSample {
    pub submission: u64,
    pub gpu_ms: Option<f64>,
}

pub struct Monitor {
    free: Vec<Timer>,
    sender: mpsc::Sender<Reading>,
    receiver: mpsc::Receiver<Reading>,
    load: Load,
    in_flight: usize,
}

impl Monitor {
    pub fn new(renderer: &Renderer) -> Self {
        let (sender, receiver) = mpsc::channel();
        let free = (0..4).filter_map(|_| Timer::new(renderer)).collect();
        Self {
            free,
            sender,
            receiver,
            load: Load::default(),
            in_flight: 0,
        }
    }

    pub fn limit(&mut self, fastest: Duration) -> Duration {
        self.load.limit(fastest)
    }

    fn drain(&mut self, detail: &mut Detail, adapt: bool) -> Result<Vec<GpuSample>> {
        let mut samples = Vec::new();
        while let Ok(reading) = self.receiver.try_recv() {
            let gpu_ms = if reading.valid {
                Some(reading.timer.mapped_ms()?)
            } else {
                None
            };
            if adapt {
                self.load.observe(
                    detail,
                    reading.cpu_ms.max(gpu_ms.unwrap_or_default()),
                    reading.budget_ms,
                );
            }
            samples.push(GpuSample {
                submission: reading.submission,
                gpu_ms,
            });
            self.free.push(reading.timer);
            self.in_flight -= 1;
        }
        Ok(samples)
    }

    pub fn begin(
        &mut self,
        renderer: &Renderer,
        detail: &mut Detail,
        adapt: bool,
    ) -> Result<(Option<Timer>, Vec<GpuSample>)> {
        renderer.device.poll(wgpu::PollType::Poll)?;
        let samples = self.drain(detail, adapt)?;
        Ok((self.free.pop(), samples))
    }

    pub fn submitted(
        &mut self,
        timer: Option<Timer>,
        submission: u64,
        detail: &mut Detail,
        cpu_ms: f64,
        budget_ms: f64,
        adapt: bool,
    ) {
        if let Some(timer) = timer {
            self.in_flight += 1;
            let sender = self.sender.clone();
            let buffer = timer.result.clone();
            buffer
                .slice(..)
                .map_async(wgpu::MapMode::Read, move |result| {
                    let _ = sender.send(Reading {
                        submission,
                        timer,
                        cpu_ms,
                        budget_ms,
                        valid: result.is_ok(),
                    });
                });
        } else if adapt {
            self.load.observe(detail, cpu_ms, budget_ms);
        }
    }

    pub fn finish(
        &mut self,
        renderer: &Renderer,
        detail: &mut Detail,
        adapt: bool,
    ) -> Result<Vec<GpuSample>> {
        let mut samples = Vec::new();
        while self.in_flight > 0 {
            renderer.device.poll(wgpu::PollType::wait_indefinitely())?;
            samples.extend(self.drain(detail, adapt)?);
        }
        Ok(samples)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn a_spike_is_not_a_reason_to_change_detail() {
        let mut load = Load::default();
        let mut detail = Detail::Full;
        for k in 0..500 {
            load.observe(&mut detail, if k == 3 { 224. } else { 4. }, 10.);
        }
        assert_eq!(detail, Detail::Full);
        for _ in 0..200 {
            load.observe(&mut detail, 10., 10.);
        }
        assert_eq!(detail, Detail::Medium);
        for _ in 0..700 {
            load.observe(&mut detail, 3., 10.);
        }
        assert_eq!(detail, Detail::Medium);
        for _ in 0..100 {
            load.observe(&mut detail, 3., 10.);
        }
        assert_eq!(detail, Detail::Full);
    }

    fn run(
        load: &mut Load,
        detail: &mut Detail,
        work: f64,
        frames: usize,
        requested: Duration,
    ) -> Duration {
        for _ in 0..frames {
            let period = load.limit(requested);
            load.observe(detail, work, period.as_secs_f64() * 1000.);
        }
        load.limit(requested)
    }

    #[test]
    fn lower_detail_before_pacing_and_recover_without_oscillation() {
        let mut load = Load::default();
        let mut detail = Detail::Full;
        let fast = Duration::from_millis(5);
        let slower = fast * 2;
        assert_eq!(run(&mut load, &mut detail, 6., 400, fast), fast);
        assert_eq!(detail, Detail::Medium);
        assert_eq!(run(&mut load, &mut detail, 6., 400, fast), fast);
        assert_eq!(detail, Detail::Low);
        assert_eq!(run(&mut load, &mut detail, 6., 399, fast), fast);
        assert_eq!(run(&mut load, &mut detail, 6., 1, fast), slower);
        assert_eq!(run(&mut load, &mut detail, 5., 1600, fast), slower);
        assert_eq!(detail, Detail::Low);
        assert_eq!(run(&mut load, &mut detail, 3., 799, fast), slower);
        assert_eq!(run(&mut load, &mut detail, 3., 1, fast), fast);
        assert_eq!(detail, Detail::Low);
        assert_eq!(run(&mut load, &mut detail, 2., 3200, fast), fast);
        assert_eq!(detail, Detail::Full);
    }

    #[test]
    fn cadence_tracks_the_fastest_panel_and_respects_lower_caps() {
        let mut load = Load::default();
        let mut detail = Detail::Low;
        let at = |hz: f64| Duration::from_secs_f64(1. / hz);
        let limit = run(&mut load, &mut detail, 20., 288, at(144.));
        assert_eq!(limit, at(144.) * 2);
        assert_eq!(crate::timing::panel_period(limit, Some(60_000)), at(60.));
        assert_eq!(run(&mut load, &mut detail, 40., 500, at(144.)), at(30.));
        assert_eq!(load.limit(at(60.)), at(60.));
        assert_eq!(run(&mut load, &mut detail, 50., 240, at(60.)), at(30.));
        assert_eq!(run(&mut load, &mut detail, 80., 240, at(24.)), at(24.));
    }

    #[test]
    fn invalid_samples_cannot_poison_the_budget() {
        let mut load = Load::default();
        let mut detail = Detail::Full;
        for bad in [f64::INFINITY, f64::NAN, -100.] {
            load.observe(&mut detail, bad, 10.);
            load.observe(&mut detail, 10., bad);
        }
        for _ in 0..200 {
            load.observe(&mut detail, 10., 10.);
        }
        assert_eq!(detail, Detail::Medium);
    }

    #[test]
    fn lowering_detail_never_enlarges_the_high_cloud() {
        use crate::frame::Plan;
        let cloud = |detail: Detail, [w, h]: [u32; 2]| {
            let mut scene: Scene = serde_json::from_value(json!({
                "common": {
                    "uPixels": [w, h], "uFilm": [0, 0, w, h], "uBuffer": [w, h],
                    "uMirrorPixels": [w, h], "uSummit": [0, 0, 0, 1],
                    "uThermal": [0, 0, 1, 112]
                },
                "cast": [], "flocks": [], "framed": false
            }))
            .unwrap();
            detail.apply(&mut scene);
            let plan = Plan::new(&scene, &[], 4, 16384).unwrap();
            let size = |name| plan.passes.iter().find(|p| p.name == name).unwrap().size;
            assert_eq!(size("uPeaks"), plan.buffer);
            assert_eq!(size("uFlock"), plan.buffer);
            size("uShelf")
        };

        for (film, full, low) in [
            ([1920, 1200], [960, 600], [960, 600]),
            ([3840, 2160], [1280, 720], [1280, 720]),
            ([11520, 2160], [3840, 720], [3840, 720]),
            ([1920, 1080], [1920, 1080], [1536, 864]),
            ([2560, 1440], [1280, 720], [1024, 576]),
            ([2049, 1152], [1025, 576], [1025, 576]),
        ] {
            assert_eq!(cloud(Detail::Full, film), full);
            assert_eq!(cloud(Detail::Medium, film), full);
            assert_eq!(cloud(Detail::Low, film), low, "{film:?}");
        }
    }

    #[test]
    fn quality_preserves_output_and_population() {
        let mut scene: Scene = serde_json::from_value(json!({
            "common":{"uPixels":[3840,2160],"uBuffer":[3840,2160],"uMirrorPixels":[1501,801]},
            "flocks":[{"number":37000, "uFlockView":[25000, 0.17, 1.77, 1]}],"cast":[], "framed":true
        }))
        .unwrap();
        Detail::Low.apply(&mut scene);
        assert_eq!(scene.common["uPixels"], json!([3840, 2160]));
        assert_eq!(scene.common["uBuffer"], json!([3072, 1728]));
        assert_eq!(scene.common["uMirrorPixels"], json!([751, 401]));
        assert_eq!(scene.flocks[0]["number"], 37000);
        assert_eq!(scene.flocks[0]["uFlockView"], json!([25000, 0.17, 1.77, 1]));
        assert!(scene.framed);
    }

    #[test]
    fn low_detail_drops_multisampling_before_the_cadence_fallback() {
        assert_eq!(Detail::Full.samples(4), 4);
        assert_eq!(Detail::Medium.samples(4), 4);
        assert_eq!(Detail::Low.samples(4), 1);
        assert_eq!(Detail::Low.samples(1), 1);
    }
}
