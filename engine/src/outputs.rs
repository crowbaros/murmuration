use crate::wayland::Client;
use anyhow::Result;
use smithay_client_toolkit::{
    delegate_output, delegate_registry,
    output::{OutputHandler, OutputInfo, OutputState},
    registry::{ProvidesRegistryState, RegistryState},
    registry_handlers,
};
use wayland_client::{
    Connection, QueueHandle,
    globals::registry_queue_init,
    protocol::wl_output::{Transform, WlOutput},
};
use winit::{
    dpi::{LogicalSize, PhysicalSize},
    event_loop::OwnedDisplayHandle,
    monitor::MonitorHandle,
    platform::wayland::MonitorHandleExtWayland,
};

struct State {
    registry: RegistryState,
    outputs: OutputState,
}

impl ProvidesRegistryState for State {
    fn registry(&mut self) -> &mut RegistryState {
        &mut self.registry
    }
    registry_handlers!(OutputState);
}

impl OutputHandler for State {
    fn output_state(&mut self) -> &mut OutputState {
        &mut self.outputs
    }
    fn new_output(&mut self, _: &Connection, _: &QueueHandle<Self>, _: WlOutput) {}
    fn update_output(&mut self, _: &Connection, _: &QueueHandle<Self>, _: WlOutput) {}
    fn output_destroyed(&mut self, _: &Connection, _: &QueueHandle<Self>, _: WlOutput) {}
}

delegate_registry!(State);
delegate_output!(State);

/// Studio matches these local names to its logical display map. Keep
/// make, model, descriptions and other identifying information out.
#[derive(serde::Serialize)]
pub struct Screen {
    connector: Option<String>,
    pixels: [u32; 2],
}

pub fn screens() -> Result<Vec<Screen>> {
    let connection = Connection::connect_to_env()?;
    let (globals, mut queue) = registry_queue_init::<State>(&connection)?;
    let mut state = State {
        registry: RegistryState::new(&globals),
        outputs: OutputState::new(&globals, &queue.handle()),
    };
    queue.roundtrip(&mut state)?;
    let outputs = &state.outputs;
    let mut screens: Vec<_> = outputs
        .outputs()
        .filter_map(|output| {
            let info = outputs.info(&output)?;
            let (size, _) = current(&info)?;
            Some(Screen {
                connector: info.name,
                pixels: size.into(),
            })
        })
        .collect();
    screens.sort_by(|a, b| a.connector.cmp(&b.connector));
    Ok(screens)
}

pub struct Outputs {
    state: State,
    client: Client<State>,
}

impl Outputs {
    pub fn new(display: OwnedDisplayHandle) -> Result<Self> {
        let (client, globals) = Client::open(display)?;
        let state = State {
            registry: RegistryState::new(&globals),
            outputs: OutputState::new(&globals, &client.queue.handle()),
        };
        Ok(Self { state, client })
    }

    pub fn refresh(&mut self, changed: bool) -> Result<()> {
        self.client.queue.dispatch_pending(&mut self.state)?;
        if changed {
            self.client.queue.roundtrip(&mut self.state)?;
        }
        Ok(())
    }

    pub fn shared_geometry(
        &self,
        mut monitors: impl Iterator<Item = MonitorHandle>,
    ) -> Option<(PhysicalSize<u32>, f64)> {
        let first = self.geometry(&monitors.next()?)?;
        monitors
            .all(|monitor| self.geometry(&monitor) == Some(first))
            .then_some(first)
    }

    pub fn geometry(&self, monitor: &MonitorHandle) -> Option<(PhysicalSize<u32>, f64)> {
        let outputs = &self.state.outputs;
        let info = outputs
            .outputs()
            .filter_map(|o| outputs.info(&o))
            .find(|o| o.id == monitor.native_id())?;
        current(&info)
    }
}

fn current(info: &OutputInfo) -> Option<(PhysicalSize<u32>, f64)> {
    let mode = info.modes.iter().find(|m| m.current)?;
    geometry(
        mode.dimensions,
        info.transform,
        info.logical_size,
        info.scale_factor,
    )
}

fn geometry(
    (w, h): (i32, i32),
    rotation: Transform,
    logical: Option<(i32, i32)>,
    scale: i32,
) -> Option<(PhysicalSize<u32>, f64)> {
    if w <= 0 || h <= 0 {
        return None;
    }
    let (w, h) = match rotation {
        Transform::_90 | Transform::_270 | Transform::Flipped90 | Transform::Flipped270 => (h, w),
        _ => (w, h),
    };
    let pixels = PhysicalSize::new(w as u32, h as u32);
    if let Some((x, y)) = logical.filter(|&(x, y)| x > 0 && y > 0) {
        let ratio = if w > h {
            w as f64 / x as f64
        } else {
            h as f64 / y as f64
        };
        let density = (ratio * 120.).round() / 120.;
        if density > 0. {
            let size = LogicalSize::new(x, y).to_physical::<u32>(density);
            let rounding = density.ceil() as u32;
            if size.width.abs_diff(pixels.width) <= rounding
                && size.height.abs_diff(pixels.height) <= rounding
            {
                return Some((size, density));
            }
        }
    }
    Some((pixels, scale.max(1) as f64))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn fractional_and_rotated_modes_match_the_first_window() {
        let test = |rotation, logical| geometry((2560, 1440), rotation, logical, 2).unwrap();
        assert_eq!(
            test(Transform::Normal, Some((1706, 960))),
            ((2559, 1440).into(), 1.5)
        );
        assert_eq!(
            test(Transform::_90, Some((1152, 2048))),
            ((1440, 2560).into(), 1.25)
        );
        assert_eq!(test(Transform::Flipped270, None), ((1440, 2560).into(), 2.));
        assert_eq!(
            test(Transform::Normal, Some((1707, 960))),
            ((2561, 1440).into(), 1.5)
        );
        assert_eq!(
            test(Transform::Normal, Some((1024, 768))),
            ((2560, 1440).into(), 2.)
        );
        assert!(geometry((0, 0), Transform::Normal, None, 1).is_none());
    }
}
