use crate::wayland::Client;
use anyhow::{Context, Result, bail};
use std::{
    fmt::Display,
    fs::File,
    io::{BufWriter, Write},
    path::Path,
    time::Duration,
};
use wayland_client::{
    Connection, Dispatch, Proxy, QueueHandle, WEnum,
    backend::ObjectId,
    globals::GlobalListContents,
    protocol::{wl_registry, wl_surface::WlSurface},
};
use wayland_protocols::wp::presentation_time::client::{
    wp_presentation::{self, WpPresentation},
    wp_presentation_feedback::{self, WpPresentationFeedback},
};
use winit::{
    event_loop::OwnedDisplayHandle,
    raw_window_handle::{HasDisplayHandle, HasWindowHandle, RawWindowHandle},
};

#[derive(Clone, Copy)]
pub struct Frame {
    pub panel: usize,
    pub frame: u64,
    pub submission: u64,
}

pub struct Timing {
    pub world_s: f64,
    pub elapsed: Duration,
    pub interval: Duration,
    pub size: [u32; 2],
    pub paths: usize,
}

pub struct Timings<W: Write = File>(BufWriter<W>);

impl Timings {
    pub fn new(path: &Path) -> Result<Self> {
        let mut file = BufWriter::new(File::create(path)?);
        writeln!(
            file,
            "panel,frame,submission,world_s,elapsed_ms,interval_ms,width,height,paths,detail"
        )?;
        Ok(Self(file))
    }
}

impl<W: Write> Timings<W> {
    pub fn record(&mut self, id: Frame, time: Timing, detail: impl Display) -> Result<()> {
        writeln!(
            self.0,
            "{},{},{},{},{:.5},{:.5},{},{},{},{}",
            id.panel,
            id.frame,
            id.submission,
            time.world_s,
            time.elapsed.as_secs_f64() * 1000.,
            time.interval.as_secs_f64() * 1000.,
            time.size[0],
            time.size[1],
            time.paths,
            detail
        )?;
        if id.frame.is_multiple_of(60) {
            self.flush()?;
        }
        Ok(())
    }

    pub fn flush(&mut self) -> Result<()> {
        Ok(self.0.flush()?)
    }
}

struct Stamp {
    time: i128,
    refresh: u32,
    flags: u32,
}

#[derive(Default)]
struct Events(Vec<(Frame, Option<Stamp>)>);

impl Dispatch<wl_registry::WlRegistry, GlobalListContents> for Events {
    fn event(
        _: &mut Self,
        _: &wl_registry::WlRegistry,
        _: wl_registry::Event,
        _: &GlobalListContents,
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<WpPresentation, ()> for Events {
    fn event(
        _: &mut Self,
        _: &WpPresentation,
        _: wp_presentation::Event,
        _: &(),
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
    }
}

impl Dispatch<WpPresentationFeedback, Frame> for Events {
    fn event(
        events: &mut Self,
        _: &WpPresentationFeedback,
        event: wp_presentation_feedback::Event,
        frame: &Frame,
        _: &Connection,
        _: &QueueHandle<Self>,
    ) {
        match event {
            wp_presentation_feedback::Event::Presented {
                tv_sec_hi,
                tv_sec_lo,
                tv_nsec,
                refresh,
                flags,
                ..
            } => {
                let seconds = u64::from(tv_sec_hi) << 32 | u64::from(tv_sec_lo);
                let time = i128::from(seconds) * 1_000_000_000 + i128::from(tv_nsec);
                let flags = match flags {
                    WEnum::Value(kind) => kind.bits(),
                    WEnum::Unknown(bits) => bits,
                };
                events.0.push((
                    *frame,
                    Some(Stamp {
                        time,
                        refresh,
                        flags,
                    }),
                ));
            }
            wp_presentation_feedback::Event::Discarded => events.0.push((*frame, None)),
            _ => {}
        }
    }
}

pub struct Feedback<D = OwnedDisplayHandle> {
    protocol: WpPresentation,
    events: Events,
    file: BufWriter<File>,
    origin: Option<i128>,
    client: Client<Events, D>,
}

impl<D: HasDisplayHandle> Feedback<D> {
    pub fn new(display: D, path: &Path) -> Result<Self> {
        let (client, globals) = Client::open(display)?;
        let protocol = globals
            .bind(&client.queue.handle(), 1..=2, ())
            .context("compositor does not expose wp_presentation")?;
        let mut file = BufWriter::new(File::create(path)?);
        writeln!(
            file,
            "panel,frame,submission,status,relative_ns,refresh_ns,flags"
        )?;
        Ok(Self {
            protocol,
            events: Events::default(),
            file,
            origin: None,
            client,
        })
    }

    pub fn watch(&self, window: &impl HasWindowHandle, id: Frame) -> Result<()> {
        let RawWindowHandle::Wayland(raw) = window.window_handle()?.as_raw() else {
            bail!("presentation feedback requires a Wayland window")
        };
        let surface_id =
            unsafe { ObjectId::from_ptr(WlSurface::interface(), raw.surface.as_ptr().cast()) }?;
        let surface = WlSurface::from_id(&self.client.connection, surface_id)?;
        self.protocol
            .feedback(&surface, &self.client.queue.handle(), id);
        Ok(())
    }

    pub fn dispatch(&mut self) -> Result<()> {
        self.client.queue.dispatch_pending(&mut self.events)?;
        for (frame, result) in self.events.0.drain(..) {
            write!(
                self.file,
                "{},{},{},",
                frame.panel, frame.frame, frame.submission
            )?;
            match result {
                Some(stamp) => {
                    let origin = *self.origin.get_or_insert(stamp.time);
                    let relative = stamp.time - origin;
                    writeln!(
                        self.file,
                        "presented,{relative},{},{}",
                        stamp.refresh, stamp.flags
                    )?;
                }
                None => writeln!(self.file, "discarded,,,")?,
            }
        }
        Ok(())
    }

    pub fn flush(&mut self) -> Result<()> {
        self.dispatch()?;
        self.file.flush()?;
        Ok(())
    }
}

impl<D> Drop for Feedback<D> {
    fn drop(&mut self) {
        self.protocol.destroy();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_logged_picture_keeps_the_world_instant() {
        let mut bytes = Vec::new();
        let id = Frame {
            panel: 0,
            frame: 60,
            submission: 60,
        };
        let instants = [701.416126984, 387108. + 1466. / 60., 358914. + 1331. / 60.];
        {
            let mut log = Timings(BufWriter::new(&mut bytes));
            for world_s in instants {
                let timing = Timing {
                    world_s,
                    elapsed: Duration::from_secs(1),
                    interval: Duration::from_nanos(16_666_667),
                    size: [3840, 2160],
                    paths: 100_000,
                };
                log.record(id, timing, "Full").unwrap();
            }
        }
        let text = std::str::from_utf8(&bytes).unwrap();
        let times: Vec<f64> = text
            .lines()
            .map(|line| line.split(',').nth(3).unwrap().parse().unwrap())
            .collect();
        assert_eq!(times, instants);
    }
}
