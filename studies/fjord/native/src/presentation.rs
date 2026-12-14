use anyhow::{Context, Result, bail};
use std::{
    fs::File,
    io::{BufWriter, Write},
    path::Path,
};
use wayland_client::{
    Connection, Dispatch, EventQueue, Proxy, QueueHandle, WEnum,
    backend::{Backend, ObjectId},
    globals::{GlobalListContents, registry_queue_init},
    protocol::{wl_registry, wl_surface::WlSurface},
};
use wayland_protocols::wp::presentation_time::client::{
    wp_presentation::{self, WpPresentation},
    wp_presentation_feedback::{self, WpPresentationFeedback},
};
use winit::{
    event_loop::OwnedDisplayHandle,
    raw_window_handle::{HasDisplayHandle, HasWindowHandle, RawDisplayHandle, RawWindowHandle},
    window::Window,
};

#[derive(Clone, Copy)]
struct Frame {
    panel: usize,
    frame: u64,
    submission: u64,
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

pub struct Feedback {
    protocol: WpPresentation,
    queue: EventQueue<Events>,
    connection: Connection,
    events: Events,
    file: BufWriter<File>,
    origin: Option<i128>,
    _display: OwnedDisplayHandle,
}

impl Feedback {
    pub fn new(display: OwnedDisplayHandle, path: &Path) -> Result<Self> {
        let RawDisplayHandle::Wayland(raw) = display.display_handle()?.as_raw() else {
            bail!("presentation feedback requires a Wayland display")
        };
        let backend = unsafe { Backend::from_foreign_display(raw.display.as_ptr().cast()) };
        let connection = Connection::from_backend(backend);
        let (globals, queue) = registry_queue_init::<Events>(&connection)?;
        let protocol = globals
            .bind(&queue.handle(), 1..=2, ())
            .context("compositor does not expose wp_presentation")?;
        let mut file = BufWriter::new(File::create(path)?);
        writeln!(
            file,
            "panel,frame,submission,status,relative_ns,refresh_ns,flags"
        )?;
        Ok(Self {
            protocol,
            queue,
            connection,
            events: Events::default(),
            file,
            origin: None,
            _display: display,
        })
    }

    pub fn watch(&self, window: &Window, panel: usize, frame: u64, submission: u64) -> Result<()> {
        let RawWindowHandle::Wayland(raw) = window.window_handle()?.as_raw() else {
            bail!("presentation feedback requires a Wayland window")
        };
        let id =
            unsafe { ObjectId::from_ptr(WlSurface::interface(), raw.surface.as_ptr().cast()) }?;
        let surface = WlSurface::from_id(&self.connection, id)?;
        self.protocol.feedback(
            &surface,
            &self.queue.handle(),
            Frame {
                panel,
                frame,
                submission,
            },
        );
        Ok(())
    }

    pub fn dispatch(&mut self) -> Result<()> {
        self.queue.dispatch_pending(&mut self.events)?;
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

impl Drop for Feedback {
    fn drop(&mut self) {
        self.protocol.destroy();
    }
}
