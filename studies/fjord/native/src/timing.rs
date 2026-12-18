use crate::gpu::Renderer;
use anyhow::Result;
use std::{
    sync::mpsc,
    time::{Duration, Instant},
};
use wgpu as w;

pub struct Timer {
    query: w::QuerySet,
    resolve: w::Buffer,
    pub result: w::Buffer,
    period: f64,
}

impl Timer {
    pub fn new(renderer: &Renderer) -> Option<Self> {
        let device = &renderer.device;
        if !device.features().contains(w::Features::TIMESTAMP_QUERY) {
            return None;
        }
        let buffer = |usage| {
            device.create_buffer(&w::BufferDescriptor {
                label: Some("timing"),
                size: 16,
                usage,
                mapped_at_creation: false,
            })
        };
        Some(Self {
            query: device.create_query_set(&w::QuerySetDescriptor {
                label: Some("scene"),
                ty: w::QueryType::Timestamp,
                count: 2,
            }),
            resolve: buffer(w::BufferUsages::QUERY_RESOLVE | w::BufferUsages::COPY_SRC),
            result: buffer(w::BufferUsages::COPY_DST | w::BufferUsages::MAP_READ),
            period: renderer.queue.get_timestamp_period() as f64,
        })
    }

    pub fn query(&self) -> &w::QuerySet {
        &self.query
    }

    pub fn capture(&self, cmd: &mut w::CommandEncoder) {
        cmd.resolve_query_set(&self.query, 0..2, &self.resolve, 0);
        cmd.copy_buffer_to_buffer(&self.resolve, 0, &self.result, 0, 16);
    }

    pub fn read_ms(&self, device: &w::Device) -> Result<f64> {
        let (tx, rx) = mpsc::channel();
        self.result.slice(..).map_async(w::MapMode::Read, move |r| {
            let _ = tx.send(r);
        });
        device.poll(w::PollType::wait_indefinitely())?;
        rx.recv()??;
        self.mapped_ms()
    }

    pub fn mapped_ms(&self) -> Result<f64> {
        let range = self.result.slice(..).get_mapped_range()?;
        let values: &[u64] = bytemuck::cast_slice(&range);
        let elapsed = values[1].wrapping_sub(values[0]) as f64 * self.period * 1e-6;
        drop(range);
        self.result.unmap();
        Ok(elapsed)
    }
}

pub fn ms(duration: Duration) -> f64 {
    duration.as_secs_f64() * 1000.
}

pub fn deadline(previous: Instant, now: Instant, period: Duration) -> Instant {
    let target = previous + period;
    if now >= target + period {
        now + period
    } else {
        target
    }
}

pub fn panel_period(cap: Duration, refresh_mhz: Option<u32>) -> Duration {
    match refresh_mhz {
        Some(rate) if rate > 0 => cap.max(Duration::from_secs_f64(1000. / f64::from(rate))),
        _ => cap,
    }
}

pub fn panel_deadline(epoch: Instant, now: Instant, period: Duration) -> Instant {
    let elapsed = now.duration_since(epoch);
    let phase = Duration::from_nanos((elapsed.as_nanos() % period.as_nanos()) as u64);
    now - phase
        + if phase > period / 2 {
            period * 2
        } else {
            period
        }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn no_backlog_after_suspend() {
        let t = Instant::now();
        let step = Duration::from_millis(16);
        assert_eq!(deadline(t, t + Duration::from_millis(2), step), t + step);
        let wake = t + Duration::from_secs(300);
        assert_eq!(deadline(t, wake, step), wake + step);
    }

    #[test]
    fn slower_outputs_keep_independent_periods_below_the_cap() {
        let cap = Duration::from_secs_f64(1. / 120.);
        assert_eq!(
            panel_period(cap, Some(60_000)),
            Duration::from_secs_f64(1. / 60.)
        );
        assert_eq!(
            panel_period(cap, Some(75_000)),
            Duration::from_secs_f64(1. / 75.)
        );
        assert_eq!(
            panel_period(cap, Some(59_940)),
            Duration::from_secs_f64(1. / 59.94)
        );
        for refresh in [None, Some(0), Some(144_000)] {
            assert_eq!(panel_period(cap, refresh), cap);
        }
    }

    #[test]
    fn equal_panels_return_to_one_deadline_after_a_delayed_callback() {
        let start = Instant::now();
        let ms = Duration::from_millis;
        let slot = ms(20);
        let due = |t| panel_deadline(start, start + ms(t), slot);
        assert_eq!(due(1000), due(1003));
        assert_eq!(due(1000), due(999));
        assert_eq!(due(1003), start + ms(1020));
        assert_eq!(due(400_004), start + ms(400_020));
    }
}
