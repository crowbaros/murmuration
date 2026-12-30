//! One temporary composition for all panels of a paused Studio picture.

use winit::keyboard::{Key, NamedKey};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Crop {
    zoom: u32,
    left: u32,
    top: u32,
}

impl Default for Crop {
    fn default() -> Self {
        Self {
            zoom: 100,
            left: 50,
            top: 50,
        }
    }
}

impl Crop {
    pub fn framing(self) -> Option<crate::framing::Framing> {
        crate::framing::Framing::try_from([self.zoom as u8, self.left as u8, self.top as u8]).ok()
    }

    // A pan at the edge is still a pan. Don't let it fall through to a
    // seek or a change of playback speed.
    pub fn adjust(mut self, key: &Key, shift: bool) -> Option<Self> {
        let Key::Named(key) = key else { return None };
        match key {
            NamedKey::Home => return Some(Self::default()),
            NamedKey::PageUp => self.zoom = (self.zoom + 25).min(200),
            NamedKey::PageDown => self.zoom = (self.zoom - 25).max(100),
            NamedKey::ArrowLeft if shift => self.left = self.left.saturating_sub(10),
            NamedKey::ArrowRight if shift => self.left = (self.left + 10).min(100),
            NamedKey::ArrowUp if shift => self.top = self.top.saturating_sub(10),
            NamedKey::ArrowDown if shift => self.top = (self.top + 10).min(100),
            _ => return None,
        }
        Some(if self.zoom == 100 {
            Self::default()
        } else {
            self
        })
    }

    pub fn wall(self, [w, h]: [u32; 2], base: Option<[u32; 6]>) -> Option<[u32; 6]> {
        if self.zoom == 100 {
            return base;
        }
        // Start inside the chosen view, even if Studio has already framed
        // the camera. Project both edges before rounding to avoid drifting
        // outside an odd-sized film at the far edge.
        let [x, y, _, _, width, height] = base.unwrap_or([0, 0, w, h, w, h]);
        let percent = |n: u32, p: u32| (n * p + 50) / 100;
        let scale = |n| percent(n, self.zoom);
        let place = |start, size, fraction| {
            let edge = scale(start);
            edge + percent(scale(start + size) - edge - size, fraction)
        };
        Some([
            place(x, w, self.left),
            place(y, h, self.top),
            w,
            h,
            scale(width),
            scale(height),
        ])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{flight::Flight, framing::Framing, options::Options, world::World};
    use clap::Parser;

    fn press(crop: Crop, key: NamedKey) -> Crop {
        crop.adjust(&Key::Named(key), true).unwrap()
    }

    #[test]
    fn pans_use_spare_film_and_leave_the_plain_arrows_alone() {
        let start = Crop::default();
        let size = [961, 541];
        for arrow in [
            NamedKey::ArrowLeft,
            NamedKey::ArrowRight,
            NamedKey::ArrowUp,
            NamedKey::ArrowDown,
        ] {
            assert_eq!(start.adjust(&Key::Named(arrow), false), None);
            assert_eq!(press(start, arrow), start);
        }
        let mut crop = press(press(start, NamedKey::PageUp), NamedKey::PageUp);
        crop = press(crop, NamedKey::ArrowUp);
        for _ in 0..7 {
            crop = press(crop, NamedKey::ArrowRight);
        }
        let preset = Framing::try_from([150, 100, 40]).unwrap();
        assert_eq!(crop.wall(size, None), preset.wall(size));
        assert_eq!(press(crop, NamedKey::Home).wall(size, None), None);
        assert_eq!(
            press(press(crop, NamedKey::PageDown), NamedKey::PageDown),
            start
        );
    }

    #[test]
    fn nested_views_remain_inside_the_initial_composition_after_resize() {
        for size in [
            [1, 1],
            [961, 541],
            [2311, 1280],
            [900, 1440],
            [65536, 65535],
        ] {
            let [w, h] = size;
            for base in [[100, 50, 50], [123, 0, 100], [154, 45, 87], [200, 100, 0]] {
                let original = Framing::try_from(base).unwrap().wall(size);
                let [x, y, _, _, width, height] = original.unwrap_or([0, 0, w, h, w, h]);
                let mut crop = Crop::default();
                for _ in 0..6 {
                    crop = press(crop, NamedKey::PageUp);
                    assert!(crop.zoom <= 200);
                    let project = |p| (p * crop.zoom + 50) / 100;
                    for (left, top) in [(0, 0), (100, 100), (0, 100), (100, 0), (50, 50)] {
                        let view = Crop { left, top, ..crop };
                        let [l, t, a, b, span, rise] = view.wall(size, original).unwrap();
                        assert_eq!([a, b, span, rise], [w, h, project(width), project(height)]);
                        assert!(l >= project(x) && l + w <= project(x + w));
                        assert!(t >= project(y) && t + h <= project(y + h));
                    }
                    assert_eq!(press(crop, NamedKey::Home).wall(size, original), original);
                }
            }
        }
    }

    #[test]
    fn composing_a_paused_view_preserves_the_turn_and_resume_restores_the_lens() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for locked in [false, true] {
            let mut options = Options::try_parse_from([
                "fjord",
                "watch",
                "--snapshot",
                "--flock",
                "128",
                "--moment",
                "383600",
                "--paused",
                "--natural",
            ])
            .unwrap();
            options.locked = locked;
            if locked {
                options.framing = Some(Framing::try_from([127, 35, 18]).unwrap());
            }
            let mut flight = Flight::new(&options, &world, 8192).unwrap();
            let size = [1920, 1080];
            let shot = flight.picture(size, 0.);
            flight.scene(&world, &shot).unwrap();
            let tick = flight.steering_tick();
            let poses = flight.instances().to_vec();
            assert!(!poses.is_empty());
            for key in [NamedKey::PageUp, NamedKey::ArrowRight, NamedKey::ArrowDown] {
                flight.crop = press(flight.crop, key);
                let picture = flight.picture(size, flight.elapsed());
                assert_ne!(picture.wall, shot.wall);
                assert_eq!(picture.time, shot.time);
                assert_eq!(picture.locked, locked);
                flight.scene(&world, &picture).unwrap();
                assert_eq!(flight.steering_tick(), tick);
                assert!(poses == flight.instances());
            }
            assert!(flight.handle(' '));
            assert!(!flight.paused);
            assert_eq!(flight.picture(size, 0.).wall, shot.wall);
        }
    }
}
