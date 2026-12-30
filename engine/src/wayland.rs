use anyhow::{Result, bail};
use wayland_client::{
    Connection, Dispatch, EventQueue,
    backend::Backend,
    globals::{GlobalList, GlobalListContents, registry_queue_init},
    protocol::wl_registry,
};
use winit::{
    event_loop::OwnedDisplayHandle,
    raw_window_handle::{HasDisplayHandle, RawDisplayHandle},
};

pub struct Client<S, D = OwnedDisplayHandle> {
    pub queue: EventQueue<S>,
    pub connection: Connection,
    _display: D,
}

impl<S, D> Client<S, D>
where
    S: Dispatch<wl_registry::WlRegistry, GlobalListContents> + 'static,
    D: HasDisplayHandle,
{
    pub fn open(display: D) -> Result<(Self, GlobalList)> {
        let RawDisplayHandle::Wayland(raw) = display.display_handle()?.as_raw() else {
            bail!("expected a Wayland display")
        };
        let backend = unsafe { Backend::from_foreign_display(raw.display.as_ptr().cast()) };
        let connection = Connection::from_backend(backend);
        let (globals, queue) = registry_queue_init(&connection)?;
        Ok((
            Self {
                queue,
                connection,
                _display: display,
            },
            globals,
        ))
    }
}
