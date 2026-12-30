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

// At a 60 fps cap a 59.94 Hz screen and a 119.88 Hz screen would
// otherwise drift through a full request slot every 16.7 seconds.
// Only align near-equal budgets. Never request a faster cadence.
pub fn pair_periods(a: Duration, b: Duration) -> [Duration; 2] {
    if a.abs_diff(b) <= a.min(b) / 500 {
        [a.max(b); 2]
    } else {
        [a, b]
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

// A single window can follow the compositor as its callbacks drift away
// from the launch clock. Recover at most a quarter of a period at once.
pub fn single_deadline(previous: Instant, now: Instant, period: Duration) -> Instant {
    if previous > now || now >= previous + period {
        now + period
    } else {
        (previous + period).max(now + period * 3 / 4)
    }
}

// At 60 fps the 120 Hz window can already have its callback when the
// 60 Hz window is still waiting. Keep drawing each as soon as it is ready.
// If that splits a request, move the *next* pair towards the later callback.
pub fn mixed_deadlines(
    now: Instant,
    period: Duration,
    refresh: [Option<u32>; 2],
    due: [Instant; 2],
    ready: [bool; 2],
) -> Option<[Instant; 2]> {
    if period != Duration::from_secs_f64(1. / 60.) {
        return None;
    }
    let (slow, fast) = match refresh {
        [Some(60_000), Some(120_000)] => (0, 1),
        [Some(120_000), Some(60_000)] => (1, 0),
        _ => return None,
    };
    // Keep one phase even when a callback misses a whole slot. Starting
    // each view from its last draw can leave them permanently out of step.
    let epoch = due[0].min(due[1]);
    // A resize, suspend, or adaptive cadence change can reset one panel to
    // the launch phase while the other still carries the paired phase. If
    // their deadlines are not congruent, let both callers fall back to the
    // launch clock rather than perpetuating split submissions.
    if !due[0]
        .max(due[1])
        .duration_since(epoch)
        .as_nanos()
        .is_multiple_of(period.as_nanos())
    {
        return None;
    }
    if now < epoch {
        return None;
    }
    let next = panel_deadline(epoch, now, period);
    // Only move a future request for the very next slot. Spread larger
    // corrections over several frames to leave room for compositor jitter.
    if ready[slow] && !ready[fast] && due[fast] == due[slow] + period && due[fast] == next {
        return Some([next + (now - epoch).min(period / 32); 2]);
    }
    Some(std::array::from_fn(
        |i| if ready[i] { next } else { due[i] },
    ))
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
    fn a_single_window_recovers_small_delays_without_a_burst() {
        let start = Instant::now();
        let ms = Duration::from_millis;
        let due = |late| single_deadline(start, start + ms(late), ms(16));
        assert_eq!(due(0), start + ms(16));
        assert_eq!(due(2), start + ms(16));
        assert_eq!(due(7), start + ms(19));
        assert_eq!(due(15), start + ms(27));
        assert_eq!(due(16), start + ms(32));
    }

    #[test]
    fn a_slow_frame_callback_does_not_cost_a_second_wait() {
        let start = Instant::now();
        let period = Duration::from_millis(16);
        let mut due = start;
        for i in 1..128 {
            // A compositor a little slower than the advertised refresh
            // drifts in and out of phase with the first submission.
            let callback = start + Duration::from_micros(i * 16_300);
            due = single_deadline(due, callback, period);
            assert!(due <= callback + period, "extra wait at callback {i}");
            assert!(due > callback, "immediate backlog at callback {i}");
        }
        // A drawing request due to resize can arrive early. Restart the
        // cap there and after suspend without inheriting a backlog.
        let early = due - Duration::from_millis(5);
        assert_eq!(single_deadline(due, early, period), early + period);
        let late = due + Duration::from_secs(10);
        assert_eq!(single_deadline(due, late, period), late + period);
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
    fn a_fractional_pair_keeps_one_deadline_across_a_twenty_minute_visit() {
        let cap = Duration::from_secs_f64(1. / 60.);
        let period = |hz| panel_period(cap, Some(hz));
        let slow = period(59_940);
        let fast = period(119_880);
        let start = Instant::now();
        for [left, right] in [[slow, fast], [fast, slow]] {
            let [a, b] = pair_periods(left, right);
            for second in [1, 8, 16, 24, 60, 1200] {
                let now = start + Duration::from_secs(second);
                assert_eq!(panel_deadline(start, now, a), panel_deadline(start, now, b));
            }
            assert_eq!([a, b], [slow; 2]);
        }
        assert_eq!(pair_periods(cap, cap), [cap; 2]);
        let lower = period(50_000);
        assert_eq!(pair_periods(lower, cap), [lower, cap]);
        assert_eq!(pair_periods(cap, lower), [cap, lower]);
    }

    #[test]
    fn pair_limit_is_two_parts_per_thousand_of_the_shorter_period() {
        let fast = Duration::from_millis(20);
        let edge = fast + Duration::from_micros(40);
        let beyond = edge + Duration::from_nanos(1);
        assert_eq!(pair_periods(fast, edge), [edge; 2]);
        assert_eq!(pair_periods(edge, fast), [edge; 2]);
        assert_eq!(pair_periods(fast, beyond), [fast, beyond]);
        assert_eq!(pair_periods(beyond, fast), [beyond, fast]);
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

    #[test]
    fn incongruent_pair_deadlines_fall_back_to_the_launch_clock() {
        let start = Instant::now();
        let period = Duration::from_secs_f64(1. / 60.);
        let rates = [Some(60_000), Some(120_000)];
        let due = [start + period, start + period + Duration::from_millis(4)];
        assert_eq!(
            mixed_deadlines(start + period * 2, period, rates, due, [true, true]),
            None
        );
    }

    #[test]
    fn a_stable_callback_offset_stops_splitting_redraws() {
        let start = Instant::now();
        let period = Duration::from_secs_f64(1. / 60.);
        let rates = [Some(60_000), Some(120_000)];
        let mut next = [start; 2];
        let mut splits = 0;
        for slot in 0..120 {
            // The 60 Hz callback arrives 2 ms after the launch clock
            // on each cycle. The fast panel never waits for it.
            let callback = start + period * slot + Duration::from_millis(2);
            let [slow, fast] = next;
            assert_eq!(slow, fast);
            if fast < callback {
                next = mixed_deadlines(fast, period, rates, next, [false, true]).unwrap();
                assert_eq!(next, [slow, fast + period]);
                next = mixed_deadlines(callback, period, rates, next, [true, false]).unwrap();
                splits += 1;
            } else {
                assert_eq!(fast, callback);
                next = mixed_deadlines(callback, period, rates, next, [true; 2]).unwrap();
            }
        }
        assert_eq!(splits, 4);
        assert_eq!(next, [start + period * 120 + Duration::from_millis(2); 2]);
    }

    #[test]
    fn the_adjustment_is_bounded_and_does_not_wait_for_a_missing_view() {
        let rates = [Some(120_000), Some(60_000)];
        let period = Duration::from_secs_f64(1. / 60.);
        let start = Instant::now();
        let split = [start + period, start];
        let later = start + period / 3;
        let next = mixed_deadlines(later, period, rates, split, [false, true]).unwrap();
        assert_eq!(next, [start + period + period / 32; 2]);
        // Just beyond half a period, the slow view skips a slot. The
        // fast one keeps its request and they rejoin on the following slot.
        let late = start + period / 2 + Duration::from_nanos(1);
        let next = mixed_deadlines(late, period, rates, split, [false, true]).unwrap();
        assert_eq!(next, [start + period, start + period * 2]);
        let next = mixed_deadlines(next[0], period, rates, next, [true, false]).unwrap();
        assert_eq!(next, [start + period * 2; 2]);
        // A missing slow callback must not block the fast view. A late
        // return must not move a request that is already due.
        let mut due = split;
        for slot in 1..=3 {
            let now = start + period * slot;
            due = mixed_deadlines(now, period, rates, due, [true, false]).unwrap();
            assert_eq!(due, [now + period, start]);
        }
        let now = start + period * 4;
        let due = mixed_deadlines(now, period, rates, due, [false, true]).unwrap();
        assert_eq!(due, [now, now + period]);
        let due = mixed_deadlines(now + period / 3, period, rates, due, [true, false]).unwrap();
        assert_eq!(due, [now + period; 2]);
    }

    #[test]
    fn other_modes_and_caps_keep_their_normal_schedule() {
        let now = Instant::now();
        let period = Duration::from_secs_f64(1. / 60.);
        let split = [now, now + period];
        let adjust = |p, rates| mixed_deadlines(now, p, rates, split, [true, false]);
        for rates in [
            [Some(60_000); 2],
            [Some(120_000); 2],
            [Some(59_940), Some(119_880)],
            [Some(60_000), Some(144_000)],
            [Some(60_000), None],
            [None, Some(120_000)],
        ] {
            assert_eq!(adjust(period, rates), None);
        }
        for fps in [30., 90., 120.] {
            assert_eq!(
                adjust(
                    Duration::from_secs_f64(1. / fps),
                    [Some(60_000), Some(120_000)]
                ),
                None
            );
        }
    }
}
