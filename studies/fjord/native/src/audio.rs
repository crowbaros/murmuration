//! One listener for the whole wall. The window thread only publishes scene controls.
mod synth;

use crate::{options::Options, world::Scene};
use std::{
    io::{self, Write},
    os::{fd::OwnedFd, unix::net::UnixStream},
    process::{Child, Command, Stdio},
    sync::{
        Arc,
        atomic::{AtomicU64, Ordering},
        mpsc::{self, Receiver, SyncSender, TryRecvError},
    },
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use synth::{Mix, Synth};

const RATE: usize = 48_000;
const BLOCK: Duration = Duration::from_millis(10);
const FRAMES: usize = RATE * BLOCK.as_millis() as usize / 1000;

struct Frame {
    mix: Mix,
    expires: Instant,
    generation: u64,
}

pub struct Audio {
    frames: Option<SyncSender<Frame>>,
    worker: Option<JoinHandle<()>>,
    generation: Arc<AtomicU64>,
    timeout: Duration,
}

impl Audio {
    pub fn new(options: &Options, period: Duration) -> Option<Self> {
        if !options.audio || options.idle {
            return None;
        }
        Self::start(options.seed, period, Output::pipewire).ok()
    }

    fn start(
        seed: u32,
        period: Duration,
        open: impl FnMut() -> io::Result<Output> + Send + 'static,
    ) -> io::Result<Self> {
        let (send, receive) = mpsc::sync_channel(1);
        let generation = Arc::new(AtomicU64::new(0));
        let current = generation.clone();
        let worker = thread::Builder::new()
            .name("fjord-audio".into())
            .spawn(move || {
                if play(seed, receive, &current, open).is_err() {
                    eprintln!("Environmental audio unavailable. Continuing silently.");
                }
            })?;
        Ok(Self {
            frames: Some(send),
            worker: Some(worker),
            generation,
            // Wayland can withhold frame callbacks without an occlusion event.
            timeout: (period * 2).max(Duration::from_millis(250)),
        })
    }

    pub fn available(&self) -> bool {
        !self.worker.as_ref().unwrap().is_finished()
    }

    pub fn update(&self, paused: bool, visible: bool, scene: Option<&Scene>) {
        if paused || !visible {
            self.silence();
        } else if let Some(scene) = scene {
            let _ = self.frames.as_ref().unwrap().try_send(Frame {
                mix: Mix::from_scene(scene),
                expires: Instant::now() + self.timeout,
                generation: self.generation.load(Ordering::Relaxed),
            });
        }
    }

    pub fn silence(&self) {
        // Invalidate even a queued frame. A full channel must never drop a stop.
        self.generation.fetch_add(1, Ordering::Relaxed);
        self.worker.as_ref().unwrap().thread().unpark();
    }
}

impl Drop for Audio {
    fn drop(&mut self) {
        self.silence();
        drop(self.frames.take());
        let _ = self.worker.take().unwrap().join();
    }
}

fn play(
    seed: u32,
    frames: Receiver<Frame>,
    generation: &AtomicU64,
    mut open: impl FnMut() -> io::Result<Output>,
) -> io::Result<()> {
    let live = |frame: &Frame| {
        frame.generation == generation.load(Ordering::Relaxed) && Instant::now() < frame.expires
    };
    let mut pending = None;
    while let Some(mut frame) = pending.take().or_else(|| frames.recv().ok()) {
        if !live(&frame) {
            continue;
        }
        let mut output = open()?;
        let mut synth = Synth::new(seed);
        let mut produced_until = Instant::now();
        while live(&frame) {
            let pcm = synth.block(frame.mix);
            output.stream.write_all(bytemuck::cast_slice(&pcm))?;
            // Keep two blocks in reserve for scheduling jitter. Never try to
            // catch up a long interruption by queuing a burst of stale audio.
            let now = Instant::now();
            produced_until = (produced_until + BLOCK).max(now);
            thread::park_timeout(produced_until.saturating_duration_since(now + BLOCK * 2));
            match frames.try_recv() {
                // A quick resume may already have supplied the next scene.
                // Keep it, but close the old stream and its queued PCM first.
                Ok(update) if update.generation != frame.generation => {
                    pending = Some(update);
                    break;
                }
                Ok(update) => frame = update,
                Err(TryRecvError::Empty) => {}
                Err(TryRecvError::Disconnected) => return Ok(()),
            }
        }
    }
    Ok(())
}

struct Output {
    child: Child,
    stream: UnixStream,
}

impl Output {
    fn pipewire() -> io::Result<Self> {
        let mut command = Command::new("pw-cat");
        command
            .arg(format!("--rate={RATE}"))
            .args([
                "--playback",
                "--raw",
                "--format=s16",
                "--channels=2",
                "--latency=1024",
                "--media-role=Movie",
                "--properties={\"media.name\":\"Murmuration · The Fjord\"}",
                "-",
            ])
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        Self::spawn(command)
    }

    fn spawn(mut command: Command) -> io::Result<Self> {
        let (stream, input) = UnixStream::pair()?;
        stream.set_nonblocking(true)?;
        #[cfg(target_os = "linux")]
        {
            use rustix::process::{Signal, getpid, getppid, set_parent_process_death_signal};
            use std::os::unix::process::CommandExt;

            // An unconnected pw-cat may never read EOF if the player crashes.
            let parent = getpid();
            // SAFETY: only direct Linux syscalls between fork and exec, no locks
            // or allocation. Check for death before the signal was installed too.
            unsafe {
                command.pre_exec(move || {
                    set_parent_process_death_signal(Some(Signal::KILL))?;
                    if getppid() != Some(parent) {
                        return Err(rustix::io::Errno::SRCH.into());
                    }
                    Ok(())
                });
            }
        }
        let child = command.stdin(OwnedFd::from(input)).spawn()?;
        Ok(Self { child, stream })
    }
}

impl Drop for Output {
    fn drop(&mut self) {
        // Discard queued PCM on pause or dismissal, including a stuck reader.
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::Parser;
    use serde_json::json;
    use std::{io::Read, path::Path};

    const WAIT: Duration = Duration::from_secs(3);

    fn scene() -> Scene {
        serde_json::from_value(json!({
            "common": {}, "framed": false, "flocks": [], "cast": []
        }))
        .unwrap()
    }

    #[test]
    fn only_interactive_opt_in_can_start_a_listener() {
        for args in [vec!["fjord"], vec!["fjord", "--idle", "--audio"]] {
            let options = Options::try_parse_from(args).unwrap();
            options.check().unwrap();
            assert!(Audio::new(&options, BLOCK).is_none());
        }
        let watch = Options::try_parse_from(["fjord", "--paused", "--audio", "--span"]).unwrap();
        watch.check().unwrap();
        assert!(watch.audio);
        for task in ["still", "record", "bench", "track", "inspect"] {
            let options = Options::try_parse_from(["fjord", task, "--audio"]).unwrap();
            assert!(options.check().is_err());
        }
    }

    #[test]
    fn pause_hidden_suspend_and_expired_redraws_close_the_only_stream() {
        let (opened, streams) = mpsc::channel();
        let audio = Audio::start(9801, BLOCK, move || {
            let (read, write) = UnixStream::pair()?;
            read.set_read_timeout(Some(WAIT))?;
            let mut command = Command::new("cat");
            command.stdout(OwnedFd::from(write));
            let output = Output::spawn(command)?;
            opened.send((output.child.id(), read)).unwrap();
            Ok(output)
        })
        .unwrap();
        let scene = scene();
        audio.update(true, true, Some(&scene));
        audio.update(false, false, Some(&scene));
        audio.update(false, true, None);
        let mut children = Vec::new();
        for event in ["pause", "hidden", "suspend", "no callbacks", "exit"] {
            audio.update(false, true, Some(&scene));
            let (pid, mut stream) = streams.recv_timeout(WAIT).unwrap();
            children.push(pid);
            let mut pcm = [0; FRAMES * 4];
            stream.read_exact(&mut pcm).unwrap();
            assert!(pcm.iter().any(|&b| b != 0));
            audio.update(false, true, Some(&scene));
            match event {
                "pause" => audio.update(true, true, Some(&scene)),
                "hidden" => audio.update(false, false, None),
                "suspend" => audio.silence(),
                "no callbacks" => {}
                _ => break,
            }
            let limit = (RATE * 4) as u64;
            let drained = io::copy(&mut stream.take(limit), &mut io::sink()).unwrap();
            assert!(drained < limit, "stream kept playing after {event}");
            assert!(streams.try_recv().is_err());
        }
        drop(audio);
        for pid in children {
            assert!(
                !Path::new(&format!("/proc/{pid}")).exists(),
                "helper left behind"
            );
        }
    }

    #[test]
    fn a_full_queue_cannot_block_a_stop_or_play_a_stale_frame() {
        let (opening, started) = mpsc::channel();
        let (release, stalled) = mpsc::channel();
        let audio = Audio::start(7, BLOCK, move || {
            opening.send(()).unwrap();
            stalled.recv_timeout(WAIT).unwrap();
            let mut command = Command::new("sleep");
            command.arg("5");
            Output::spawn(command)
        })
        .unwrap();
        let scene = scene();
        audio.update(false, true, Some(&scene));
        started.recv_timeout(WAIT).unwrap();
        for _ in 0..1000 {
            audio.update(false, true, Some(&scene));
        }
        audio.silence();
        release.send(()).unwrap();
        drop(audio);
        assert!(started.try_recv().is_err());
    }

    #[test]
    #[cfg(target_os = "linux")]
    fn losing_the_audio_thread_also_stops_an_unconnected_helper() {
        use std::os::unix::process::ExitStatusExt;

        // Linux watches the thread that spawned the child. Keep the handle
        // alive here so that normal Drop cleanup cannot mask the failure.
        let mut output = thread::spawn(|| {
            let mut command = Command::new("sleep");
            command.arg("2");
            Output::spawn(command).unwrap()
        })
        .join()
        .unwrap();
        assert_eq!(
            output.child.wait().unwrap().signal(),
            Some(rustix::process::Signal::KILL.as_raw())
        );
    }

    #[test]
    fn missing_or_stalled_helper_cannot_block_writes_or_shutdown() {
        assert!(Output::spawn(Command::new("")).is_err());
        let mut command = Command::new("sleep");
        command.arg("5");
        let mut output = Output::spawn(command).unwrap();
        let pid = output.child.id();
        let error = loop {
            if let Err(error) = output.stream.write_all(&[0; FRAMES * 4]) {
                break error;
            }
        };
        assert_eq!(error.kind(), io::ErrorKind::WouldBlock);
        drop(output);
        assert!(!Path::new(&format!("/proc/{pid}")).exists());
    }
}
