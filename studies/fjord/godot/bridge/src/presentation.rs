use anyhow::{Context, Result, ensure};
use fjord::presentation::{Feedback, Frame, Timing, Timings};
use godot::{classes::Engine, prelude::*};
use raw_window_handle::{
    DisplayHandle, HandleError, HasDisplayHandle, HasWindowHandle, WaylandDisplayHandle,
    WaylandWindowHandle, WindowHandle,
};
use std::{ffi::c_void, path::Path, ptr::NonNull, time::Instant};

struct Display(NonNull<c_void>);
struct Surface(NonNull<c_void>);

impl HasDisplayHandle for Display {
    fn display_handle(&self) -> Result<DisplayHandle<'_>, HandleError> {
        let handle = WaylandDisplayHandle::new(self.0);
        Ok(unsafe { DisplayHandle::borrow_raw(handle.into()) })
    }
}

impl HasWindowHandle for Surface {
    fn window_handle(&self) -> Result<WindowHandle<'_>, HandleError> {
        let handle = WaylandWindowHandle::new(self.0);
        Ok(unsafe { WindowHandle::borrow_raw(handle.into()) })
    }
}

struct MainWindow(Gd<Object>);

impl MainWindow {
    fn wayland() -> Result<Self> {
        let mut server = Engine::singleton()
            .get_singleton("DisplayServer")
            .context("no display server")?;
        let name = server.call("get_name", &[]).to::<GString>();
        ensure!(
            name.to_string().eq_ignore_ascii_case("wayland"),
            "expected Wayland"
        );
        Ok(Self(server))
    }

    fn handle(&mut self, kind: i64) -> Result<NonNull<c_void>> {
        let address = self
            .0
            .call("window_get_native_handle", &[kind.to_variant()])
            .to::<i64>();
        NonNull::new(address as *mut c_void).context("missing Wayland handle")
    }

    fn display(&mut self) -> Result<Display> {
        const DISPLAY_HANDLE: i64 = 0;
        Ok(Display(self.handle(DISPLAY_HANDLE)?))
    }

    fn surface(&mut self) -> Result<Surface> {
        const WINDOW_HANDLE: i64 = 1;
        Ok(Surface(self.handle(WINDOW_HANDLE)?))
    }
}

pub struct Observer {
    feedback: Feedback<Display>,
    window: MainWindow,
    log: Timings,
    start: Instant,
    last: Option<Instant>,
    frame: u64,
}

impl Observer {
    pub fn open(dir: &Path) -> Result<Self> {
        let mut window = MainWindow::wayland()?;
        std::fs::create_dir(dir)?;
        let feedback = Feedback::new(window.display()?, &dir.join("feedback.csv"))?;
        let log = Timings::new(&dir.join("windows.csv"))?;
        Ok(Self {
            feedback,
            window,
            log,
            start: Instant::now(),
            last: None,
            frame: 0,
        })
    }

    pub fn mark(&mut self, world_s: f64, size: [u32; 2], paths: i64) -> Result<()> {
        ensure!(world_s.is_finite() && !size.contains(&0), "invalid view");
        let paths = paths.try_into()?;
        self.feedback.dispatch()?;
        self.frame += 1;
        let id = Frame {
            panel: 0,
            frame: self.frame,
            submission: self.frame,
        };
        self.feedback.watch(&self.window.surface()?, id)?;
        let now = Instant::now();
        let time = Timing {
            world_s,
            elapsed: now - self.start,
            interval: now - self.last.unwrap_or(now),
            size,
            paths,
        };
        self.last = Some(now);
        self.log.record(id, time, "Full")
    }

    pub fn finish(mut self) -> Result<()> {
        self.log.flush()?;
        self.feedback.flush()
    }
}
