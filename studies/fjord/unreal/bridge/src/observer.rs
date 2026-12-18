use anyhow::{Context, Result, ensure};
use fjord::presentation::{Feedback, Frame, Timing, Timings};
use raw_window_handle::{
    DisplayHandle, HandleError, HasDisplayHandle, HasWindowHandle, WaylandDisplayHandle,
    WaylandWindowHandle, WindowHandle,
};
use std::{
    cell::RefCell,
    ffi::{CStr, c_char, c_void},
    path::Path,
    ptr::NonNull,
    time::Instant,
};

struct Display(NonNull<c_void>);
struct Surface(NonNull<c_void>);

impl HasDisplayHandle for Display {
    fn display_handle(&self) -> Result<DisplayHandle<'_>, HandleError> {
        let raw = WaylandDisplayHandle::new(self.0);
        Ok(unsafe { DisplayHandle::borrow_raw(raw.into()) })
    }
}

impl HasWindowHandle for Surface {
    fn window_handle(&self) -> Result<WindowHandle<'_>, HandleError> {
        let raw = WaylandWindowHandle::new(self.0);
        Ok(unsafe { WindowHandle::borrow_raw(raw.into()) })
    }
}

#[repr(C)]
struct Observation {
    display: *mut c_void,
    surface: *mut c_void,
    folder: *const c_char,
    frame: u64,
    world: f64,
    width: u32,
    height: u32,
    paths: u32,
}

struct Window {
    feedback: Feedback<Display>,
    log: Timings,
    origin: Instant,
    prior: Instant,
    frame: u64,
}

thread_local!(static WINDOW: RefCell<Option<Window>> = const { RefCell::new(None) });

impl Window {
    fn open(display: Display, path: &Path) -> Result<Self> {
        std::fs::create_dir(path)?;
        let feedback = Feedback::new(display, &path.join("feedback.csv"))?;
        let log = Timings::new(&path.join("windows.csv"))?;
        let origin = Instant::now();
        Ok(Self {
            feedback,
            log,
            origin,
            prior: origin,
            frame: 0,
        })
    }

    fn mark(&mut self, note: &Observation) -> Result<()> {
        ensure!(
            note.frame == self.frame + 1,
            "unexpected presentation order"
        );
        let surface = Surface(NonNull::new(note.surface).context("missing Wayland surface")?);
        self.feedback.dispatch()?;
        let id = Frame {
            panel: 0,
            frame: note.frame,
            submission: note.frame,
        };
        self.feedback.watch(&surface, id)?;
        let now = Instant::now();
        let timing = Timing {
            world_s: note.world,
            elapsed: now - self.origin,
            interval: now - self.prior,
            size: [note.width, note.height],
            paths: note.paths as usize,
        };
        self.prior = now;
        self.frame = note.frame;
        self.log.record(id, timing, "Full")
    }

    fn finish(mut self) -> Result<()> {
        self.log.flush()?;
        self.feedback.flush()
    }
}

#[unsafe(no_mangle)]
unsafe extern "C" fn fjord_observe(note: *const Observation) -> bool {
    let result = WINDOW.with_borrow_mut(|window| -> Result<()> {
        if note.is_null() {
            return window.take().context("no window")?.finish();
        }
        let note = unsafe { &*note };
        if note.frame == 1 {
            ensure!(window.is_none() && !note.folder.is_null(), "invalid window");
            let display = Display(NonNull::new(note.display).context("missing Wayland display")?);
            let path = unsafe { CStr::from_ptr(note.folder) }.to_str()?;
            *window = Some(Window::open(display, Path::new(path))?);
        }
        window.as_mut().context("no window")?.mark(note)
    });
    if let Err(err) = result {
        eprintln!("Fjord presentation failed: {err:#}");
        return false;
    }
    true
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn missing_wayland_handles_are_rejected_before_opening_files() {
        let note = Observation {
            display: std::ptr::null_mut(),
            surface: std::ptr::null_mut(),
            folder: c"unavailable".as_ptr(),
            frame: 1,
            world: 0.,
            width: 1920,
            height: 1080,
            paths: 100075,
        };
        assert!(!unsafe { fjord_observe(&note) });
        assert!(!unsafe { fjord_observe(std::ptr::null()) });
    }
}
