//! One private pipe per idle session. Only the launch record is ever consumed.
use crate::options::{Options, Task};
use anyhow::{Context, Result, bail, ensure};
use rustix::{
    event::{PollFd, PollFlags, poll},
    fs::{FileType, fstat},
    io::read,
};
use std::{
    io::{Write, stdin, stdout},
    os::fd::AsFd,
    time::{Duration, Instant},
};
use winit::event_loop::EventLoopProxy;

const READY: &[u8] = b"murmuration/1 ready\n";
const MAX_START: usize = b"murmuration/1 start balanced fixed=1 gentle=1 dim=1 natural=1\n".len();

pub fn start(options: &mut Options) -> Result<bool> {
    ensure!(options.task == Task::Watch, "--desktop-v1 requires watch");
    let pipe = stdin();
    ensure!(
        FileType::from_raw_mode(fstat(&pipe)?.st_mode) == FileType::Fifo,
        "--desktop-v1 requires a private pipe"
    );
    if signalled(&pipe, Some(Duration::ZERO))? {
        return Ok(false);
    }
    let mut out = stdout().lock();
    out.write_all(READY)?;
    out.flush()?;
    receive(&pipe, options, Duration::from_secs(2))
}

fn signalled(pipe: &impl AsFd, timeout: Option<Duration>) -> Result<bool> {
    Ok(wait_for_signal(timeout, |remaining| {
        let ts = remaining
            .map(TryInto::try_into)
            .transpose()
            .map_err(|_| rustix::io::Errno::OVERFLOW)?;
        poll(&mut [PollFd::new(pipe, PollFlags::IN)], ts.as_ref()).map(|n| n != 0)
    })?)
}

fn wait_for_signal(
    timeout: Option<Duration>,
    mut attempt: impl FnMut(Option<Duration>) -> rustix::io::Result<bool>,
) -> rustix::io::Result<bool> {
    let start = Instant::now();
    rustix::io::retry_on_intr(|| attempt(timeout.map(|t| t.saturating_sub(start.elapsed()))))
}

fn receive(pipe: &impl AsFd, options: &mut Options, timeout: Duration) -> Result<bool> {
    let deadline = Instant::now() + timeout;
    let mut buf = [0; MAX_START];
    let mut len = 0;
    loop {
        let left = deadline.saturating_duration_since(Instant::now());
        ensure!(
            !left.is_zero() && signalled(pipe, Some(left))? && Instant::now() < deadline,
            "desktop start timed out"
        );
        // Read directly from the fd. Buffered stdin could hide a queued cancellation.
        let n = match read(pipe, &mut buf[len..]) {
            Err(rustix::io::Errno::INTR) => continue,
            result => result?,
        };
        if n == 0 {
            return Ok(false);
        }
        len += n;
        if let Some(end) = buf[..len].iter().position(|&b| b == b'\n') {
            parse(&buf[..end], options)?;
            return Ok(end + 1 == len && !signalled(pipe, Some(Duration::ZERO))?);
        }
        ensure!(len < buf.len(), "desktop start too long");
    }
}

fn parse(line: &[u8], options: &mut Options) -> Result<()> {
    let mut fields = std::str::from_utf8(line)?.split(' ');
    ensure!(
        fields.next() == Some("murmuration/1") && fields.next() == Some("start"),
        "expected a v1 desktop start"
    );
    options.fps = match fields.next() {
        Some("eco") => 30,
        Some("balanced") => 60,
        _ => bail!("unknown desktop profile"),
    };
    let mut flag = |name: &str| -> Result<bool> {
        let field = fields.next().context("missing desktop preference")?;
        match field.strip_prefix(name) {
            Some("=0") => Ok(false),
            Some("=1") => Ok(true),
            _ => bail!("invalid desktop preference"),
        }
    };
    options.locked = flag("fixed")?;
    options.gentle = flag("gentle")?;
    options.dim = flag("dim")?;
    options.natural = flag("natural")?;
    ensure!(fields.next().is_none(), "extra desktop field");
    options.flock = if options.fps == 30 { 1024 } else { 2048 };
    options.idle = true;
    options.span = true;
    options.adaptive = true;
    Ok(())
}

// After start, any byte, hangup or error is terminal. Leave the signal on the
// pipe so startup and presentation can check it even before winit delivers ().
pub fn cancelled(options: &Options) -> bool {
    options.desktop_v1 && signalled(&stdin(), Some(Duration::ZERO)).unwrap_or(true)
}

// Workers check the same pipe without consuming the stop signal. Unwind the
// load normally so driver objects and upload buffers are released on return.
pub fn load<T>(
    options: &Options,
    prepare: impl FnOnce(&crate::pack::LoadCheck<'_>) -> Result<T>,
) -> Result<Option<T>> {
    let result = prepare(&|| {
        ensure!(!cancelled(options), "desktop withdrew the visit");
        Ok(())
    });
    match result {
        Err(_) if cancelled(options) => Ok(None),
        other => other.map(Some),
    }
}

pub fn wake_on_stop(proxy: EventLoopProxy<()>) -> Result<()> {
    watch(stdin(), move || {
        let _ = proxy.send_event(());
    })
}

fn watch(pipe: impl AsFd + Send + 'static, wake: impl FnOnce() + Send + 'static) -> Result<()> {
    std::thread::Builder::new().spawn(move || {
        let _ = signalled(&pipe, None);
        wake();
    })?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::FromArgMatches;
    use std::io::pipe;

    const ECO: &str = "murmuration/1 start eco fixed=1 gentle=0 dim=1 natural=0\n";
    const BALANCED: &str = "murmuration/1 start balanced fixed=0 gentle=1 dim=0 natural=1\n";

    fn options() -> Options {
        let matches = Options::cli()
            .try_get_matches_from([
                "fjord",
                "watch",
                "--desktop-v1",
                "--pack",
                "world",
                "--state",
                "season",
                "--stats",
            ])
            .unwrap();
        Options::from_arg_matches(&matches).unwrap()
    }

    #[test]
    fn interrupted_waits_keep_the_original_budget() {
        for timeout in [None, Some(Duration::ZERO), Some(Duration::from_secs(5))] {
            let mut count = 0;
            let ready = wait_for_signal(timeout, |remaining| {
                if count == 0 {
                    count += 1;
                    std::thread::sleep(Duration::from_millis(5));
                    return Err(rustix::io::Errno::INTR);
                }
                if let Some(t) = timeout {
                    assert!(remaining.unwrap() <= t.saturating_sub(Duration::from_millis(4)));
                } else {
                    assert!(remaining.is_none());
                }
                Ok(true)
            });
            assert_eq!(ready, Ok(true));
        }
        assert_eq!(
            wait_for_signal(None, |_| Err(rustix::io::Errno::BADF)),
            Err(rustix::io::Errno::BADF)
        );
    }

    #[test]
    fn a_byte_or_eof_wakes_a_waiting_player_without_a_frame_or_monitor_scan() {
        for eof in [false, true] {
            let (reader, mut writer) = pipe().unwrap();
            let (send, receive) = std::sync::mpsc::channel();
            watch(reader, move || {
                send.send(()).unwrap();
            })
            .unwrap();
            assert!(matches!(
                receive.recv_timeout(Duration::from_millis(15)),
                Err(std::sync::mpsc::RecvTimeoutError::Timeout)
            ));
            if eof {
                drop(writer);
            } else {
                writer.write_all(b"!").unwrap();
            }
            receive.recv_timeout(Duration::from_secs(2)).unwrap();
        }
    }

    #[test]
    fn desktop_excludes_studio_and_capture_switches() {
        for extra in [
            &["--paused"][..],
            &["--fps", "60"],
            &["--idle"],
            &["--audio"],
            &["--weather", "rain"],
            &["--cue", "answer"],
            &["--bookmarks", "dir"],
            &["--replay", "scene"],
            &["--timings", "stats"],
            &["--panels", "20x20+0+0"],
        ] {
            let args = ["fjord", "--desktop-v1"]
                .into_iter()
                .chain(extra.iter().copied());
            assert!(Options::cli().try_get_matches_from(args).is_err());
        }
        let mut request = options();
        request.task = Task::Record;
        assert!(start(&mut request).is_err());
    }

    #[test]
    fn profiles_set_the_cap_and_four_independent_preferences() {
        for (line, fps, flags) in [
            (ECO, 30, [true, false, true, false]),
            (BALANCED, 60, [false, true, false, true]),
        ] {
            let (reader, mut writer) = pipe().unwrap();
            writer.write_all(line.as_bytes()).unwrap();
            let mut opts = options();
            assert!(receive(&reader, &mut opts, Duration::from_secs(1)).unwrap());
            opts.check().unwrap();
            assert!(opts.desktop_v1 && opts.idle && opts.span && opts.adaptive);
            assert_eq!(opts.fps, fps);
            assert_eq!(opts.flock, if fps == 30 { 1024 } else { 2048 });
            assert_eq!([opts.locked, opts.gentle, opts.dim, opts.natural], flags);
        }
    }

    #[test]
    fn only_exact_v1_fields_are_accepted() {
        let good = ECO.trim_end();
        for bad in [
            good.replace("/1", "/2"),
            good.replace("start", "resume"),
            good.replace("eco", "ultra"),
            good.replace("fixed=1", "gentle=1"),
            good.replace("gentle=0", "gentle=false"),
            good.replace("dim=1", "dim=2"),
            good.replace(" natural=0", ""),
            good.replace(" eco", "  eco"),
            format!("{good} extra=1"),
            format!("{good}\r"),
        ] {
            assert!(parse(bad.as_bytes(), &mut options()).is_err());
        }
        assert!(parse(&[0xff], &mut options()).is_err());
    }

    #[test]
    fn bounded_start_cannot_outlive_a_cancelled_pipe() {
        let launch = |bytes: &[u8], close| {
            let (reader, mut writer) = pipe().unwrap();
            writer.write_all(bytes).unwrap();
            if close {
                drop(writer);
            }
            receive(&reader, &mut options(), Duration::from_millis(50))
        };
        assert!(!launch(b"", true).unwrap());
        assert!(!launch(b"murmuration/1", true).unwrap());
        assert!(!launch(ECO.as_bytes(), true).unwrap());
        assert!(!launch(format!("{ECO}stop\n").as_bytes(), false).unwrap());
        assert!(!launch(format!("{BALANCED}?").as_bytes(), false).unwrap());
        assert!(
            launch(&[b'x'; MAX_START], false)
                .unwrap_err()
                .to_string()
                .contains("too long")
        );
        assert!(
            launch(b"murmuration/1 ", false)
                .unwrap_err()
                .to_string()
                .contains("timed out")
        );
    }
}
