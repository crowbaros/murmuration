//! The illuminated parts of flat screens, measured from a common origin.
//! These measurements belong to a local panorama, never to a flight or pack.

use crate::{
    frame::View,
    wall::{Panel, Wall},
};
use anyhow::{Result, ensure};
use std::str::FromStr;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rect {
    start: [i32; 2],
    length: [i32; 2],
}

impl Rect {
    fn end(self, axis: usize) -> i32 {
        self.start[axis] + self.length[axis]
    }

    fn overlaps(self, other: Self) -> bool {
        (0..2).all(|i| self.start[i] < other.end(i) && other.start[i] < self.end(i))
    }

    fn fits(self, [width, height]: [u32; 2]) -> bool {
        // Allow two percent for measuring the lit edges by hand. A rotation
        // or a different aspect ratio must not stretch a paused picture.
        let x = i64::from(width) * i64::from(self.length[1]);
        let y = i64::from(height) * i64::from(self.length[0]);
        x > 0 && y > 0 && (x - y).abs() * 50 <= x.max(y)
    }
}

#[derive(Clone)]
pub struct Measurement {
    name: String,
    rect: Rect,
}

pub fn valid_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 128
        && name
            .bytes()
            .all(|c| c.is_ascii_alphanumeric() || b"-_.".contains(&c))
}

impl FromStr for Measurement {
    type Err = anyhow::Error;

    fn from_str(input: &str) -> Result<Self> {
        let mut fields = input.split(',');
        let name = fields.next().unwrap_or_default();
        ensure!(valid_name(name), "use a Wayland output name");
        let mut next = || fields.next().unwrap_or_default().parse::<i32>();
        let start = [next()?, next()?];
        let length = [next()?, next()?];
        ensure!(
            fields.next().is_none()
                && start.iter().all(|n| (-65536..=65536).contains(n))
                && length.iter().all(|n| (1..=65536).contains(n)),
            "use OUTPUT,LEFT,TOP,WIDTH,HEIGHT in whole millimetres"
        );
        Ok(Self {
            name: name.to_owned(),
            rect: Rect { start, length },
        })
    }
}

pub fn check(values: &[Measurement]) -> Result<()> {
    if values.is_empty() {
        return Ok(());
    }
    ensure!(
        (2..=8).contains(&values.len()),
        "measure two to eight screens"
    );
    for (i, item) in values.iter().enumerate() {
        for prior in &values[..i] {
            ensure!(prior.name != item.name, "measure each screen only once");
            ensure!(!prior.rect.overlaps(item.rect), "measured screens overlap");
        }
    }
    Ok(())
}

pub fn lookup(values: &[Measurement], name: &str) -> Option<Rect> {
    values.iter().find(|m| m.name == name).map(|m| m.rect)
}

// Use a single physical coordinate system or none. In particular never
// interpret the compositor's logical coordinates for a new output as mm.
pub fn panorama(panels: &[Panel], measured: impl Iterator<Item = Option<Rect>>) -> Option<Wall> {
    if panels.len() < 2 {
        return None;
    }
    let areas = measured.collect::<Option<Vec<_>>>()?;
    if panels.len() != areas.len() {
        return None;
    }
    let mut density = 0.0_f64;
    for (i, (area, panel)) in areas.iter().zip(panels).enumerate() {
        if !area.fits(panel.size) || areas[..i].contains(area) {
            return None;
        }
        for axis in 0..2 {
            density = density.max(f64::from(panel.size[axis]) / f64::from(area.length[axis]));
        }
    }

    let start = [0, 1].map(|i| areas.iter().map(|area| area.start[i]).min().unwrap());
    let end = [0, 1].map(|i| areas.iter().map(|area| area.end(i)).max().unwrap());
    // Use the densest screen as the film grid. Keep large gaps inside the
    // same canvas limit as automatic spanning, preserving native buffers.
    for i in 0..2 {
        density = density.min(65536. / f64::from(end[i] - start[i]));
    }
    let edge = |i: usize, mm: i32| (f64::from(mm - start[i]) * density).round() as u32;
    let size = [0, 1].map(|i| edge(i, end[i]));
    let mut views = Vec::with_capacity(panels.len());
    for (id, (area, panel)) in areas.iter().zip(panels).enumerate() {
        let mut rect = [0; 4];
        for i in 0..2 {
            // Project the common edge before rounding so abutting screens
            // share it even at a fractional number of pixels per mm.
            rect[i] = edge(i, area.start[i]);
            rect[i + 2] = edge(i, area.end(i)) - rect[i];
            if rect[i + 2] == 0 {
                return None;
            }
        }
        views.push(View {
            id,
            size: panel.size,
            rect,
        });
    }
    Some(Wall { size, views })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::options::Options;
    use clap::FromArgMatches;

    fn panel(size: [u32; 2], scale: f64) -> Panel {
        Panel {
            origin: [0, 0],
            size,
            scale,
        }
    }

    fn parse(s: &str) -> Measurement {
        s.parse().unwrap()
    }

    #[test]
    fn measured_joins_keep_a_real_gap_and_native_buffers_in_either_order() {
        let marks = [parse("A,-500,40,480,270"), parse("B,0,0,200,320")];
        check(&marks).unwrap();
        let left = panel([1920, 1080], 1.);
        let right = panel([900, 1440], 1.25);
        for reverse in [false, true] {
            let mut panels = [left, right];
            let mut names = ["A", "B"];
            if reverse {
                panels.reverse();
                names.reverse();
            }
            let wall = panorama(&panels, names.into_iter().map(|n| lookup(&marks, n))).unwrap();
            assert_eq!(wall.size, [3150, 1440]);
            let a = usize::from(reverse);
            let b = 1 - a;
            assert_eq!(wall.views[a].rect, [0, 180, 2160, 1215]);
            assert_eq!(wall.views[b].rect, [2250, 0, 900, 1440]);
            assert_eq!(wall.views[a].size, left.size);
            assert_eq!(wall.views[b].size, right.size);
            assert_eq!(wall.views[a].id, a);
            assert_eq!(wall.views[b].id, b);
            assert_eq!(wall.portrait_area(), Some(wall.views[a].rect));
        }
    }

    #[test]
    fn adjacent_edges_agree_in_both_axes_at_fractional_density() {
        let marks = [
            parse("A,0,-333,519,333"),
            parse("B,0,0,373,233"),
            parse("C,373,0,373,233"),
        ];
        check(&marks).unwrap();
        let panels = [
            panel([1557, 999], 1.),
            panel([1920, 1200], 1.25),
            panel([1440, 900], 2.),
        ];
        let wall = panorama(&panels, marks.iter().map(|m| Some(m.rect))).unwrap();
        let [top, bottom, side] = std::array::from_fn(|i| wall.views[i].rect);
        assert_eq!(top[1] + top[3], bottom[1]);
        assert_eq!(bottom[0] + bottom[2], side[0]);
        assert_eq!(side[0] + side[2], wall.size[0]);
        assert_eq!(side[1] + side[3], wall.size[1]);
        assert_eq!(bottom[1], side[1]);
        assert_eq!(wall.views[2].size, panels[2].size);
    }

    #[test]
    fn a_missing_rotated_or_ambiguous_panel_restores_the_whole_automatic_layout() {
        let marks = [parse("A,0,0,480,270"), parse("B,500,0,480,270")];
        let available = |names: [&str; 2]| names.map(|n| lookup(&marks, n)).into_iter();
        let fixed = panel([1920, 1080], 1.25);
        let both = [fixed; 2];
        assert!(panorama(&both, available(["A", "B"])).is_some());
        assert!(panorama(&both, available(["A", "A"])).is_none());
        assert!(panorama(&both, available(["A", "C"])).is_none());
        assert!(panorama(&both[..1], available(["A", "B"]).take(1)).is_none());
        for mismatch in [[1080, 1920], [1440, 900], [0, 0]] {
            assert!(panorama(&[fixed, panel(mismatch, 1.)], available(["A", "B"])).is_none());
        }
        // A change in resolution or compositor scale alone is harmless.
        let lower = panel([1279, 720], 2.);
        let wall = panorama(&[fixed, lower], available(["A", "B"])).unwrap();
        assert_eq!(wall.views[1].rect, [2000, 0, 1920, 1080]);
        assert_eq!(wall.views[1].size, [1279, 720]);
    }

    #[test]
    fn a_wide_gap_never_exceeds_the_world_extent() {
        let marks = [
            parse("A,-65536,-65536,480,270"),
            parse("B,65536,65536,480,270"),
        ];
        let panels = [panel([3840, 2160], 1.); 2];
        let wall = panorama(&panels, marks.iter().map(|m| Some(m.rect))).unwrap();
        assert_eq!(wall.size[0], 65536);
        assert!(wall.size[1] <= 65536);
        assert!(
            wall.views
                .iter()
                .all(|v| v.rect[2] > 0 && v.rect[3] > 0 && v.size == panels[0].size)
        );
    }

    #[test]
    fn only_distinct_non_overlapping_panoramas_can_be_measured() {
        let a = "A,0,0,480,270";
        let b = "B,480,0,480,270";
        let accepts = |args: &[&str]| {
            Options::cli()
                .try_get_matches_from(["fjord"].into_iter().chain(args.iter().copied()))
                .and_then(|m| Options::from_arg_matches(&m))
                .is_ok_and(|opts| opts.check().is_ok())
        };
        assert!(accepts(&["--span", "--screen-mm", a, "--screen-mm", b]));
        assert!(accepts(&[
            "--span",
            "--screen-mm",
            a,
            "--screen-mm",
            b,
            "--idle",
            "--ready"
        ]));
        assert!(accepts(&[
            "--span",
            "--screen-mm",
            b,
            "--screen-mm",
            a,
            "--show-on",
            "B",
            "--snapshot"
        ]));
        assert!(!accepts(&["--screen-mm", a, "--screen-mm", b]));
        assert!(!accepts(&["--span", "--screen-mm", a]));
        for wrong in [
            "A,480,0,480,270",
            "B,479,0,480,270",
            "B,20,269,10,20",
            "B,0,0",
            "B,0,0,2,2,2",
            "B,480,0,0,270",
            "B,480,0,480,-1",
            "B,65537,0,480,270",
            "B,-2147483648,0,480,270",
            "B,480,0,1.5,1",
            "B,480,0,65537,1",
            "B,480,0,1,1,",
            "B C,480,0,1,1",
            ",480,0,1,1",
        ] {
            assert!(
                !accepts(&["--span", "--screen-mm", a, "--screen-mm", wrong]),
                "{wrong}"
            );
        }
        for extra in [
            vec!["--mirror"],
            vec!["--desktop-v1"],
            vec!["--size", "3840x1080"],
            vec!["--panels", "1920x1080+0+0"],
            vec!["--bookmarks", "marks"],
            vec!["still"],
            vec!["record"],
            vec!["scene"],
        ] {
            let mut args = vec!["--span", "--screen-mm", a, "--screen-mm", b];
            args.extend(extra);
            assert!(!accepts(&args), "{args:?}");
        }
        let mut nine = (0..9)
            .map(|i| parse(&format!("P-{i},{i},0,1,1")))
            .collect::<Vec<_>>();
        assert!(check(&nine).is_err());
        nine.pop();
        check(&nine).unwrap();
    }
}
