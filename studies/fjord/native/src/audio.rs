//! One listener for the whole wall. The window thread only publishes scene controls.
pub mod clip;
mod synth;

use crate::{options::Options, world::Scene};
use std::{
    io::{self, PipeWriter, Write},
    process::{Child, Command, Stdio},
    sync::{Arc, Condvar, Mutex},
    thread::{self, JoinHandle},
    time::{Duration, Instant},
};
use synth::{Mix, Synth};

pub const RATE: usize = 48_000;
const BLOCK: Duration = Duration::from_millis(10);
const FRAMES: usize = RATE * BLOCK.as_millis() as usize / 1000;
const BYTES: usize = FRAMES * size_of::<[i16; 2]>();
const UNAVAILABLE: &str = "Environmental audio unavailable. Continuing silently.";
// Linux writes up to PIPE_BUF atomically, including on a nonblocking pipe.
const _: () = assert!(BYTES <= rustix::pipe::PIPE_BUF);

#[derive(Clone, Copy, Default)]
enum Playback {
    Playing {
        mix: Mix,
        expires: Instant,
    },
    Paused,
    #[default]
    Silent,
    Closed,
}

#[derive(Clone, Copy, Default)]
struct State {
    playback: Playback,
    generation: u64,
}

#[derive(Default)]
struct Listener {
    state: Mutex<State>,
    ready: Condvar,
}

impl Listener {
    fn start(&self) -> Option<u64> {
        let mut current = self.state.lock().unwrap();
        loop {
            match current.playback {
                Playback::Closed => return None,
                Playback::Playing { expires, .. } if Instant::now() < expires => {
                    return Some(current.generation);
                }
                _ => current = self.ready.wait(current).unwrap(),
            }
        }
    }

    fn latest(&self) -> State {
        *self.state.lock().unwrap()
    }
}

pub struct Audio {
    listener: Arc<Listener>,
    worker: Option<JoinHandle<()>>,
    timeout: Duration,
    levels: [u8; 3],
    volume: u8,
    muted: bool,
}

impl Audio {
    pub fn new(options: &Options, period: Duration) -> Option<Self> {
        let levels = options.mix.unwrap_or([100; 3]);
        if !options.audio || options.idle || levels == [0; 3] {
            return None;
        }
        let mut audio = Self::start(options.seed, period, Output::pipewire)
            .inspect_err(|_| eprintln!("{UNAVAILABLE}"))
            .ok()?;
        audio.levels = levels;
        Some(audio)
    }

    fn start(
        seed: u32,
        period: Duration,
        open: impl FnMut() -> io::Result<Output> + Send + 'static,
    ) -> io::Result<Self> {
        let listener = Arc::new(Listener::default());
        let current = listener.clone();
        let worker = thread::Builder::new()
            .name("fjord-audio".into())
            .spawn(move || {
                if play(seed, &current, open).is_err() {
                    eprintln!("{UNAVAILABLE}");
                }
            })?;
        Ok(Self {
            listener,
            worker: Some(worker),
            // Wayland can withhold frame callbacks without an occlusion event.
            timeout: (period * 2).max(Duration::from_millis(250)),
            levels: [100; 3],
            volume: 100,
            muted: false,
        })
    }

    pub fn available(&self) -> bool {
        !self.worker.as_ref().unwrap().is_finished()
    }

    pub fn update(&self, paused: bool, visible: bool, scene: Option<&Scene>) {
        if !visible {
            self.silence();
        } else if paused {
            self.pause();
        } else if !self.muted
            && let Some(scene) = scene
        {
            self.publish(Playback::Playing {
                mix: Mix::from_scene(scene).adjusted(self.levels, self.volume),
                expires: Instant::now() + self.timeout,
            });
        }
    }

    pub fn toggle_mute(&mut self) {
        self.muted = !self.muted;
        if self.muted {
            self.pause();
        }
        // Unmuting waits for the next visible, unpaused picture.
    }

    pub fn volume_step(&mut self, louder: bool) {
        self.volume = if louder {
            (self.volume + 10).min(100)
        } else {
            self.volume.saturating_sub(10).max(10)
        };
    }

    pub fn pause(&self) {
        self.publish(Playback::Paused);
    }

    pub fn silence(&self) {
        self.publish(Playback::Silent);
    }

    fn publish(&self, playback: Playback) {
        // Only copy controls under the lock. A busy sink never holds it.
        let mut state = self.listener.state.lock().unwrap();
        if !matches!(playback, Playback::Playing { .. }) {
            state.generation = state.generation.wrapping_add(1);
            self.worker.as_ref().unwrap().thread().unpark();
        }
        state.playback = playback;
        self.listener.ready.notify_one();
    }
}

impl Drop for Audio {
    fn drop(&mut self) {
        self.publish(Playback::Closed);
        let _ = self.worker.take().unwrap().join();
    }
}

fn play(
    seed: u32,
    listener: &Listener,
    mut open: impl FnMut() -> io::Result<Output>,
) -> io::Result<()> {
    while let Some(generation) = listener.start() {
        let mut output = open()?;
        let mut synth = Synth::new(seed);
        let mut produced_until = Instant::now();
        loop {
            let state = listener.latest();
            if matches!(state.playback, Playback::Paused) {
                output.fade(&mut synth, listener)?;
                break;
            }
            let Playback::Playing { mix, expires } = state.playback else {
                break;
            };
            if state.generation != generation || Instant::now() >= expires {
                break;
            }
            let sent = output.send(&mut synth, mix)?;
            let now = Instant::now();
            // The pipe sets the steady rate. Allow clock drift either way,
            // but cap generation even if a faulty consumer drains at full speed.
            let wait = if sent {
                produced_until = (produced_until + BLOCK.mul_f32(0.99)).max(now);
                produced_until.saturating_duration_since(now + BLOCK * 4)
            } else {
                Duration::from_millis(4)
            };
            thread::park_timeout(wait);
        }
    }
    Ok(())
}

struct Output {
    child: Child,
    stream: PipeWriter,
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

    fn send(&mut self, synth: &mut Synth, mix: Mix) -> io::Result<bool> {
        self.enqueue(synth, |next| next.block(mix))
    }

    fn fade(&mut self, synth: &mut Synth, listener: &Listener) -> io::Result<()> {
        // A visible pause may drain one ramp. Hiding, dismissal, quick
        // resumption and shutdown interrupt it, even if the device stalls.
        let until = Instant::now() + BLOCK * 12;
        let mut sent = false;
        let mut drained = None;
        while Instant::now() < until && matches!(listener.latest().playback, Playback::Paused) {
            if !sent {
                sent = self.enqueue(synth, |next| {
                    let mut tail = next.block(Mix::default());
                    for (i, frame) in tail.iter_mut().enumerate() {
                        let gain = (FRAMES - 1 - i) as f32 / (FRAMES - 1) as f32;
                        *frame = frame.map(|x| (x as f32 * gain).round() as i16);
                    }
                    tail
                })?;
            } else if rustix::io::ioctl_fionread(&self.stream)? == 0 {
                // Allow two 1024-frame device periods after the last read.
                let empty = drained.get_or_insert_with(Instant::now);
                if empty.elapsed() >= Duration::from_millis(45) {
                    break;
                }
            }
            thread::park_timeout(Duration::from_millis(4));
        }
        Ok(())
    }

    fn enqueue(
        &mut self,
        synth: &mut Synth,
        block: impl FnOnce(&mut Synth) -> [[i16; 2]; FRAMES],
    ) -> io::Result<bool> {
        // Linux FIONREAD also works on the write end. Cap our contribution
        // to latency at four 10 ms blocks regardless of the kernel pipe size.
        if rustix::io::ioctl_fionread(&self.stream)? > (3 * BYTES) as u64 {
            if self.child.try_wait()?.is_some() {
                return Err(io::ErrorKind::BrokenPipe.into());
            }
            return Ok(false);
        }
        // A partly read page can leave no room for an atomic write even
        // when few bytes remain. Only advance the oscillators on success.
        let mut next = synth.clone();
        let pcm = block(&mut next);
        match self.stream.write(bytemuck::cast_slice(&pcm)) {
            Ok(BYTES) => {
                *synth = next;
                Ok(true)
            }
            Err(e) if e.kind() == io::ErrorKind::WouldBlock => Ok(false),
            Ok(_) => Err(io::ErrorKind::WriteZero.into()),
            Err(e) => Err(e),
        }
    }

    fn spawn(mut command: Command) -> io::Result<Self> {
        let (input, stream) = io::pipe()?;
        rustix::io::ioctl_fionbio(&stream, true)?;
        let child = crate::helper::spawn(command.stdin(input))?;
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
    use std::sync::mpsc;
    use std::{
        io::Read,
        os::{fd::OwnedFd, unix::net::UnixStream},
        path::Path,
    };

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
    fn mixing_requires_opt_in_and_three_bounded_local_controls() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(["fjord"].into_iter().chain(args.iter().copied()))
                .is_ok_and(|options| options.check().is_ok())
        };
        for levels in ["0,0,0", "100,100,100", "0,34,100", "100,0,7"] {
            assert!(accepts(&["watch", "--audio", "--mix", levels]));
            assert!(!accepts(&["watch", "--mix", levels]));
            for task in ["record", "still", "scene", "track", "bench", "inspect"] {
                assert!(!accepts(&[task, "--audio", "--mix", levels]));
            }
        }
        for invalid in [
            "", "1", "1,2", "0,1,2,3", "101,0,0", "1,-1,0", "0,,1", "1,2,0.4",
        ] {
            assert!(!accepts(&["--audio", "--mix", invalid]));
        }
        for extra in [["--mix", "0,0,0"], ["--idle", "--mix=20,40,60"]] {
            let options =
                Options::try_parse_from(["fjord", "--audio", extra[0], extra[1]]).unwrap();
            options.check().unwrap();
            assert!(Audio::new(&options, BLOCK).is_none());
        }
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--audio", "--mix", "0,0,0"])
                .is_err()
        );
    }

    #[test]
    fn mute_does_not_restart_on_a_frame_or_unpause_and_volume_only_attenuates() {
        let (opened, streams) = mpsc::channel();
        let mut audio = Audio::start(7, BLOCK, move || {
            let (read, write) = UnixStream::pair()?;
            read.set_read_timeout(Some(WAIT))?;
            let mut command = Command::new("cat");
            command.stdout(OwnedFd::from(write));
            let output = Output::spawn(command)?;
            opened.send(read).unwrap();
            Ok(output)
        })
        .unwrap();
        audio.levels = [75, 35, 0];
        for _ in 0..15 {
            audio.volume_step(false);
        }
        assert_eq!(audio.volume, 10);
        audio.toggle_mute();
        let frame = scene();
        audio.update(false, true, Some(&frame));
        audio.update(true, true, Some(&frame));
        audio.update(false, true, Some(&frame));
        assert!(matches!(audio.listener.latest().playback, Playback::Paused));
        for _ in 0..15 {
            audio.volume_step(true);
        }
        assert!(audio.muted);
        assert_eq!(audio.volume, 100);
        audio.toggle_mute();
        audio.volume_step(false);
        audio.update(true, true, Some(&frame));
        audio.update(false, true, None);
        assert!(matches!(audio.listener.latest().playback, Playback::Paused));
        assert!(streams.try_recv().is_err());
        audio.update(false, true, Some(&frame));
        let mut stream = streams.recv_timeout(WAIT).unwrap();
        let mut pcm = [0; BYTES];
        stream.read_exact(&mut pcm).unwrap();
        let expected = Synth::new(7).block(Mix::from_scene(&frame).adjusted([75, 35, 0], 90));
        assert!(pcm == bytemuck::cast_slice::<_, u8>(&expected));
        assert!(streams.try_recv().is_err());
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
            let mut tail = Vec::new();
            let drained = stream.take(limit).read_to_end(&mut tail).unwrap();
            assert!(
                drained < limit as usize,
                "stream kept playing after {event}"
            );
            if event == "pause" {
                assert!(tail.len() >= BYTES);
                assert!(tail.ends_with(&[0; 4]), "pause cut through a waveform");
            }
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
    fn a_slow_start_opens_on_the_latest_rendered_weather() {
        let (opening, started) = mpsc::channel();
        let (release, stalled) = mpsc::channel();
        let audio = Audio::start(7, Duration::from_secs(2), move || {
            let (read, write) = UnixStream::pair()?;
            read.set_read_timeout(Some(WAIT))?;
            opening.send(read).unwrap();
            stalled.recv_timeout(WAIT).unwrap();
            let mut command = Command::new("cat");
            command.stdout(OwnedFd::from(write));
            Output::spawn(command)
        })
        .unwrap();
        let mut current = scene();
        audio.update(false, true, Some(&current));
        let mut sound = started.recv_timeout(WAIT).unwrap();
        audio.update(false, true, Some(&current));
        current.common["uLight"] = json!([0, 0, 1, 0]);
        audio.update(false, true, Some(&current));
        release.send(()).unwrap();
        let mut pcm = [0; BYTES];
        sound.read_exact(&mut pcm).unwrap();
        let expected = Synth::new(7).block(Mix::from_scene(&current));
        assert!(pcm == bytemuck::cast_slice::<_, u8>(&expected));
    }

    #[test]
    fn rapid_updates_cannot_block_a_stop_or_play_a_stale_frame() {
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
    fn a_delayed_reader_resumes_with_a_bounded_pcm_backlog() {
        let (opened, streams) = mpsc::channel();
        let audio = Audio::start(9801, Duration::from_secs(2), move || {
            let (read, write) = UnixStream::pair()?;
            read.set_read_timeout(Some(WAIT))?;
            let mut command = Command::new("sh");
            command
                .args(["-c", "sleep 1.2 && exec cat"])
                .stdout(OwnedFd::from(write));
            let output = Output::spawn(command)?;
            opened.send(read).unwrap();
            Ok(output)
        })
        .unwrap();
        audio.update(false, true, Some(&scene()));
        let mut stream = streams.recv_timeout(WAIT).unwrap();
        // The fifth block cannot have been queued during the stall.
        let mut pcm = [0; 5 * BYTES];
        stream.read_exact(&mut pcm).unwrap();
        assert!(pcm[4 * BYTES..].iter().any(|&b| b != 0));
        assert!(audio.available());
        assert!(streams.try_recv().is_err());
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_partial_read_never_skips_a_block_of_sound() {
        let (mut read, mut stream) = io::pipe().unwrap();
        rustix::io::ioctl_fionbio(&stream, true).unwrap();
        let page = rustix::pipe::fcntl_setpipe_size(&stream, 1).unwrap();
        stream.write_all(&vec![0; page]).unwrap();
        // The final byte pins this page. FIONREAD reports ample nominal
        // room but the kernel cannot fit a new atomic write yet.
        read.read_exact(&mut vec![0; page - 1]).unwrap();
        let mut output = Output {
            stream,
            child: Command::new("sleep").arg("5").spawn().unwrap(),
        };
        let mix = Mix::from_scene(&scene());
        let mut synth = Synth::new(7);
        assert!(!output.send(&mut synth, mix).unwrap());
        read.read_exact(&mut [0u8; 1]).unwrap();
        assert!(output.send(&mut synth, mix).unwrap());
        let mut block = [0; BYTES];
        read.read_exact(&mut block).unwrap();
        let expected = Synth::new(7).block(mix);
        assert!(block == bytemuck::cast_slice::<_, u8>(&expected));
    }

    #[test]
    fn missing_or_stalled_helper_cannot_block_writes_or_shutdown() {
        assert!(Output::spawn(Command::new("")).is_err());
        let mut command = Command::new("sleep");
        command.arg("5");
        let mut output = Output::spawn(command).unwrap();
        let pid = output.child.id();
        let mut synth = Synth::new(2);
        let mut queued = 0;
        while output.send(&mut synth, Mix::default()).unwrap() {
            queued += 1;
            assert!(queued <= 4, "{queued} queued blocks");
        }
        assert!(queued > 0);
        assert!(rustix::io::ioctl_fionread(&output.stream).unwrap() <= (4 * BYTES) as u64);
        drop(output);
        assert!(!Path::new(&format!("/proc/{pid}")).exists());
    }
}
