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
}
