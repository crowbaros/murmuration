use crate::{gpu::Renderer, timing::Timer, world::Scene};
use anyhow::Result;
use clap::ValueEnum;
use std::sync::mpsc;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, ValueEnum)]
pub enum Detail {
    #[default]
    Full,
    Medium,
    Low,
}

impl Detail {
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
                scale(&mut scene.common["uBuffer"], 4, 5);
            }
        }
    }
}

#[derive(Default)]
pub struct Load {
    work: f64,
    budget: f64,
    streak: i8,
}

impl Load {
    pub fn observe(&mut self, detail: &mut Detail, work_ms: f64, budget_ms: f64) -> bool {
        if !work_ms.is_finite() || budget_ms <= 0.0 {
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
        } else if share < 0.57 {
            self.streak.min(0) - 1
        } else {
            0
        };
        let before = *detail;
        if self.streak >= 2 {
            *detail = match before {
                Detail::Full => Detail::Medium,
                _ => Detail::Low,
            };
            self.streak = 0;
        } else if self.streak <= -8 {
            *detail = match before {
                Detail::Low => Detail::Medium,
                _ => Detail::Full,
            };
            self.streak = 0;
        }
        before != *detail
    }
}

struct Reading {
    timer: Timer,
    cpu_ms: f64,
    budget_ms: f64,
    valid: bool,
}

pub struct Monitor {
    free: Vec<Timer>,
    sender: mpsc::Sender<Reading>,
    receiver: mpsc::Receiver<Reading>,
    load: Load,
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
        }
    }

    pub fn begin(&mut self, renderer: &Renderer, detail: &mut Detail) -> Result<Option<Timer>> {
        renderer.device.poll(wgpu::PollType::Poll)?;
        while let Ok(reading) = self.receiver.try_recv() {
            let gpu_ms = if reading.valid {
                reading.timer.mapped_ms()?
            } else {
                0.
            };
            self.load
                .observe(detail, reading.cpu_ms.max(gpu_ms), reading.budget_ms);
            self.free.push(reading.timer);
        }
        Ok(self.free.pop())
    }

    pub fn submitted(
        &mut self,
        timer: Option<Timer>,
        detail: &mut Detail,
        cpu_ms: f64,
        budget_ms: f64,
    ) {
        if let Some(timer) = timer {
            let sender = self.sender.clone();
            let buffer = timer.result.clone();
            buffer
                .slice(..)
                .map_async(wgpu::MapMode::Read, move |result| {
                    let _ = sender.send(Reading {
                        timer,
                        cpu_ms,
                        budget_ms,
                        valid: result.is_ok(),
                    });
                });
        } else {
            self.load.observe(detail, cpu_ms, budget_ms);
        }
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

    #[test]
    fn quality_preserves_output_and_population() {
        let mut scene: Scene = serde_json::from_value(json!({
            "common":{"uPixels":[3840,2160],"uBuffer":[3840,2160],"uMirrorPixels":[1501,801]},
            "flocks":[{"number":37000}],"cast":[]
        }))
        .unwrap();
        Detail::Low.apply(&mut scene);
        assert_eq!(scene.common["uPixels"], json!([3840, 2160]));
        assert_eq!(scene.common["uBuffer"], json!([3072, 1728]));
        assert_eq!(scene.common["uMirrorPixels"], json!([751, 401]));
        assert_eq!(scene.flocks[0]["number"], 37000);
    }
}
