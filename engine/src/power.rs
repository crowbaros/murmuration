//! A standalone visit can cap its own frame rate on battery. No desktop policy.
use std::{
    fs,
    path::Path,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
        mpsc::{SyncSender, sync_channel},
    },
    thread,
    time::{Duration, Instant},
};

const CHECK_EVERY: Duration = Duration::from_secs(5);
const ECO_FPS: u32 = 30;

fn discharging(supplies: &Path) -> bool {
    let Ok(mut entries) = fs::read_dir(supplies) else {
        return false;
    };
    entries.any(|entry| {
        let Ok(supply) = entry else { return false };
        let matches = |name: &str, value| {
            fs::read_to_string(supply.path().join(name)).is_ok_and(|s| s.trim() == value)
        };
        matches("type", "Battery")
            && !matches("scope", "Device")
            && matches("status", "Discharging")
    })
}

pub struct Supply {
    requested: Duration,
    on_battery: Arc<AtomicBool>,
    check: SyncSender<()>,
    next: Instant,
}

impl Supply {
    pub fn start(follow: bool, fps: u32) -> Option<Self> {
        if !follow || fps <= ECO_FPS {
            return None;
        }
        // Read once while graphics load. Stay at 30 until the first reading.
        // A slow driver must never block a frame or dismissal. There is no
        // timer on the worker, and dropping the sender ends an idle worker.
        let on_battery = Arc::new(AtomicBool::new(true));
        let state = on_battery.clone();
        let (check, requests) = sync_channel(0);
        thread::Builder::new()
            .name("fjord-power".into())
            .spawn(move || {
                loop {
                    let battery = discharging(Path::new("/sys/class/power_supply"));
                    state.store(battery, Ordering::Relaxed);
                    if requests.recv().is_err() {
                        break;
                    }
                }
            })
            .ok()?;
        Some(Self {
            requested: Duration::from_secs_f64(1. / f64::from(fps)),
            on_battery,
            check,
            next: Instant::now() + CHECK_EVERY,
        })
    }

    pub fn period(&mut self, now: Instant) -> Duration {
        if now >= self.next {
            self.next = now + CHECK_EVERY;
            // No backlog if the last read is still in progress.
            let _ = self.check.try_send(());
        }
        if self.on_battery.load(Ordering::Relaxed) {
            Duration::from_secs_f64(1. / f64::from(ECO_FPS))
        } else {
            self.requested
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_discharging_system_battery_counts() {
        let root = std::env::temp_dir().join(format!("fjord-power-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        assert!(!discharging(&root));
        let sample = |name: &str, kind: &str, status: &str| {
            let path = root.join(name);
            fs::create_dir(&path).unwrap();
            fs::write(path.join("type"), kind).unwrap();
            fs::write(path.join("status"), status).unwrap();
            path
        };
        sample("mains", "Mains", "Discharging");
        let mouse = sample("mouse", "Battery\n", "Discharging\n");
        fs::write(mouse.join("scope"), "Device\n").unwrap();
        let first = sample("first", "Battery", "Full");
        assert!(!discharging(&root));
        let second = sample("second", "Battery\n", "Discharging\n");
        assert!(discharging(&root));
        fs::write(second.join("scope"), "System\n").unwrap();
        assert!(discharging(&root));
        fs::write(second.join("status"), "Charging\n").unwrap();
        assert!(!discharging(&root));
        fs::write(first.join("status"), "Discharging").unwrap();
        assert!(discharging(&root));
        fs::remove_file(first.join("status")).unwrap();
        assert!(!discharging(&root));
        fs::remove_dir_all(&root).unwrap();
        assert!(!discharging(&root));
    }

    #[test]
    fn only_active_frames_request_refreshes_and_a_change_restores_the_chosen_rate() {
        assert!(Supply::start(false, 60).is_none());
        assert!(Supply::start(true, 24).is_none());
        assert!(Supply::start(true, 30).is_none());
        let (check, requests) = sync_channel(1);
        let requested = Duration::from_secs_f64(1. / 48.);
        let eco = Duration::from_secs_f64(1. / 30.);
        let now = Instant::now();
        let mut supply = Supply {
            requested,
            on_battery: Arc::new(AtomicBool::new(false)),
            check,
            next: now + CHECK_EVERY,
        };
        assert_eq!(supply.period(now), requested);
        assert!(requests.try_recv().is_err());
        let resume = now + CHECK_EVERY * 100;
        assert_eq!(supply.period(resume), requested);
        requests.try_recv().unwrap();
        supply.on_battery.store(true, Ordering::Relaxed);
        assert_eq!(supply.period(resume + requested), eco);
        assert!(requests.try_recv().is_err());
        assert_eq!(supply.period(resume + CHECK_EVERY), eco);
        requests.try_recv().unwrap();
        supply.on_battery.store(false, Ordering::Relaxed);
        assert_eq!(supply.period(resume + CHECK_EVERY + eco), requested);
    }
}
