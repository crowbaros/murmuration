//! Place one fixed view on a larger film before dividing it across displays.
use anyhow::{Result, ensure};
use serde::{Deserialize, Serialize};

/// Zoom, then the share of spare film to leave at the left and top, in percent.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(try_from = "[u8; 3]")]
pub struct Framing([u8; 3]);

impl TryFrom<[u8; 3]> for Framing {
    type Error = anyhow::Error;

    fn try_from(values: [u8; 3]) -> Result<Self> {
        let [zoom, left, top] = values;
        ensure!(
            (100..=200).contains(&zoom) && left <= 100 && top <= 100,
            "choose zoom from 100 to 200 and positions from 0 to 100"
        );
        Ok(Self(values))
    }
}

impl Framing {
    pub fn wall(self, [w, h]: [u32; 2]) -> Option<[u32; 6]> {
        let [zoom, left, top] = self.0;
        if zoom == 100 {
            return None;
        }
        // The largest Wayland wall is 65536 pixels on each axis. Keep
        // the edges on whole pixels, even at an odd size or fractional scale.
        let percent = |size: u32, value: u8| (size * u32::from(value) + 50) / 100;
        let width = percent(w, zoom);
        let height = percent(h, zoom);
        let x = percent(width - w, left);
        let y = percent(height - h, top);
        Some([x, y, w, h, width, height])
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::options::Options;
    use clap::Parser;

    #[test]
    fn the_frame_needs_a_fixed_camera_and_a_bounded_position() {
        let accepts = |args: &[&str]| {
            Options::try_parse_from(["fjord"].into_iter().chain(args.iter().copied()))
                .is_ok_and(|options| options.check().is_ok())
        };
        for levels in ["100,50,50", "200,0,100", "127,81,3"] {
            assert!(accepts(&["--locked", "--framing", levels]));
            assert!(accepts(&["--gentle", "--framing", levels]));
            assert!(!accepts(&["--framing", levels]));
            for extra in [["--bookmarks", "out"], ["--replay", "in.json"]] {
                assert!(!accepts(&[
                    "--locked",
                    "--framing",
                    levels,
                    extra[0],
                    extra[1]
                ]));
            }
        }
        for levels in [
            "50,0,0",
            "201,0,0",
            "150,101,0",
            "150,0,101",
            "150,0,-1",
            "150.5,0,0",
            "150,0",
            "150,0,0,0",
            "",
            "150,,0",
        ] {
            assert!(!accepts(&["--locked", "--framing", levels]));
        }
        assert!(!accepts(&["inspect", "--locked", "--framing", "150,10,10"]));
        assert!(
            Options::cli()
                .try_get_matches_from(["fjord", "--desktop-v1", "--framing", "150,0,0"])
                .is_err()
        );
    }

    #[test]
    fn the_edges_stay_inside_the_film_at_every_zoom() {
        for size @ [w, h] in [[1, 1], [1919, 1079], [7680, 2160], [65536, 65536]] {
            assert_eq!(Framing([100, 1, 99]).wall(size), None);
            for zoom in 101..=200 {
                for offset in [0, 1, 50, 99, 100] {
                    let [x, y, a, b, width, height] =
                        Framing([zoom, offset, 100 - offset]).wall(size).unwrap();
                    assert_eq!([a, b], size);
                    assert!(x + w <= width && y + h <= height);
                    if offset == 0 {
                        assert_eq!([x, y + h], [0, height]);
                    }
                    if offset == 100 {
                        assert_eq!([x + w, y], [width, 0]);
                    }
                }
            }
        }
    }
}
