use crate::frame::View;
use anyhow::{Result, ensure};

#[derive(Clone, Copy, Debug)]
pub struct Panel {
    pub origin: [i32; 2],
    pub size: [u32; 2],
    pub scale: f64,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Wall {
    pub size: [u32; 2],
    pub views: Vec<View>,
}

impl Wall {
    pub fn portrait_area(&self) -> Option<[u32; 4]> {
        let [width, height] = self.size;
        self.views
            .iter()
            .map(|view| view.rect)
            .min_by_key(|&[x, y, w, h]| {
                let aperture = (5 * w).min(12 * h);
                let dx = u64::from((2 * x + w).abs_diff(width));
                let dy = u64::from((2 * y + h).abs_diff(height));
                (std::cmp::Reverse(aperture), dx * dx + dy * dy, x, y, w, h)
            })
            .filter(|area| *area != [0, 0, width, height])
    }

    pub fn fit(panels: &[Panel]) -> Result<Self> {
        ensure!(
            !panels.is_empty() && panels.len() <= 8,
            "use one to eight panels"
        );
        let min = [0, 1].map(|i| panels.iter().map(|p| p.origin[i]).min().unwrap());
        let scale = panels.iter().map(|p| p.scale).fold(1., f64::max);
        let mut views = vec![];
        let mut size = [0, 0];
        for (id, panel) in panels.iter().enumerate() {
            let mut rect = [0; 4];
            for i in 0..2 {
                let start = f64::from(panel.origin[i]) - f64::from(min[i]);
                let end = start + f64::from(panel.size[i]) / panel.scale;
                let a = (scale * start).round() as u32;
                let b = (scale * end).round() as u32;
                ensure!(b > a && b <= 65536, "invalid monitor extent");
                size[i] = size[i].max(b);
                rect[i] = a;
                rect[i + 2] = b - a;
            }
            views.push(View {
                id,
                rect,
                size: panel.size,
            });
        }
        Ok(Self { size, views })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn mixed_pixel_density_shares_one_horizon() {
        let a = Panel {
            origin: [-1920, 80],
            size: [1920, 1080],
            scale: 1.,
        };
        let b = Panel {
            origin: [0, 0],
            size: [1440, 2560],
            scale: 1.25,
        };
        let wall = Wall::fit(&[a, b]).unwrap();
        assert_eq!(wall.size, [3840, 2560]);
        assert_eq!(wall.views[0].rect, [0, 100, 2400, 1350]);
        assert_eq!(wall.views[1].rect, [2400, 0, 1440, 2560]);
        assert_eq!(wall.views[0].size, [1920, 1080]);
        assert_eq!(wall.portrait_area(), Some([0, 100, 2400, 1350]));
        for panels in [[b, a], [a, b]] {
            assert_eq!(
                Wall::fit(&panels).unwrap().portrait_area(),
                wall.portrait_area()
            );
        }
        let reverse = Panel {
            origin: [1152, 80],
            ..a
        };
        assert_eq!(
            Wall::fit(&[b, reverse]).unwrap().portrait_area(),
            Some([1440, 100, 2400, 1350])
        );
        assert_eq!(Wall::fit(&[a]).unwrap().size, [1920, 1080]);
    }
    #[test]
    fn a_lens_fits_one_panel_and_prefers_the_centre() {
        let a = Panel {
            origin: [0, 0],
            size: [3840, 2160],
            scale: 1.,
        };
        let b = Panel {
            origin: [3840, 0],
            ..a
        };
        let c = Panel {
            origin: [7680, 0],
            ..a
        };
        let below = Panel {
            origin: [0, 2160],
            ..a
        };
        let strip = Panel {
            origin: [3840, 0],
            size: [5120, 1080],
            ..a
        };
        let choose = |panels: &[Panel]| Wall::fit(panels).unwrap().portrait_area();
        assert_eq!(choose(&[a]), None);
        assert_eq!(choose(&[a, a]), None);
        assert_eq!(choose(&[c, a, b]), Some([3840, 0, 3840, 2160]));
        for panels in [[b, a], [below, a], [strip, a]] {
            assert_eq!(choose(&panels), Some([0, 0, 3840, 2160]));
        }
    }
    #[test]
    fn rotation_stacks_and_mirrors_are_supported() {
        let a = Panel {
            origin: [0, 0],
            size: [2160, 3840],
            scale: 1.5,
        };
        let b = Panel {
            origin: [0, 2560],
            size: [3840, 2160],
            scale: 1.5,
        };
        let wall = Wall::fit(&[a, b, a]).unwrap();
        assert_eq!(wall.size, [3840, 6000]);
        assert_eq!(wall.views[1].rect, [0, 3840, 3840, 2160]);
        assert_eq!(wall.views[0].rect, wall.views[2].rect);
        assert_eq!(wall.portrait_area(), Some([0, 3840, 3840, 2160]));
    }
}
