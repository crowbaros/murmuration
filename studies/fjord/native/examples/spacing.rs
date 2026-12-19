//! Measure centre separation independently of the steering grid, including
//! the flight between simulation ticks. Run with the same pack as the player.
use anyhow::{Context, Result, ensure};
use fjord::{
    flock::{Flock, HZ},
    pack::Pack,
    weather::WeatherSample,
    world::World,
};
use std::path::PathBuf;

#[derive(Clone, Copy)]
struct Path {
    id: usize,
    start: [f32; 3],
    end: [f32; 3],
}

impl Path {
    fn min_x(self) -> f32 {
        self.start[0].min(self.end[0])
    }

    // Minimize |p + tv|² on the interpolation interval. A pair with
    // constant separation reaches its minimum at the start of the tick.
    fn approach(self, other: Self) -> (f32, f32) {
        let p: [_; 3] = std::array::from_fn(|k| self.start[k] - other.start[k]);
        let v: [_; 3] = std::array::from_fn(|k| self.end[k] - other.end[k] - p[k]);
        let dot = |a: [f32; 3], b: [f32; 3]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        let t = if dot(v, v) > 0. {
            (-dot(p, v) / dot(v, v)).clamp(0., 1.)
        } else {
            0.
        };
        let gap = std::array::from_fn(|k| p[k] + v[k] * t);
        (dot(gap, gap), t)
    }
}

struct Closest {
    squared: f32,
    step: u32,
    fraction: f32,
    ids: [usize; 2],
}

impl Closest {
    fn new() -> Self {
        Self {
            squared: f32::INFINITY,
            step: 0,
            fraction: 0.,
            ids: [0; 2],
        }
    }

    fn check(&mut self, step: u32, paths: &mut [Path]) {
        // Sweep the x intervals. Later intervals cannot improve the
        // minimum once their left edge is too far past our right edge.
        paths.sort_unstable_by(|a, b| a.min_x().total_cmp(&b.min_x()));
        for (i, a) in paths.iter().enumerate() {
            let right = a.start[0].max(a.end[0]) + self.squared.sqrt();
            for b in &paths[i + 1..] {
                if b.min_x() > right {
                    break;
                }
                let (squared, fraction) = a.approach(*b);
                if squared < self.squared {
                    let ids = [a.id.max(b.id), a.id.min(b.id)];
                    *self = Self {
                        squared,
                        step,
                        fraction,
                        ids,
                    };
                }
            }
        }
    }
}

// Include the starting positions in the spacing check and take height,
// radius and peak occupancy from the completed simulation steps.
fn measure(
    world: &World,
    n: usize,
    seed: u64,
    moment: u32,
    seconds: u32,
    front: Option<WeatherSample>,
) -> Result<()> {
    let mut flock = Flock::rising(n, seed)?;
    let mut nearest = Closest::new();
    let mut paths = Vec::with_capacity(n);
    let (mut low, mut high, mut radius, mut peak) = (f32::INFINITY, f32::NEG_INFINITY, 0_f32, 0);
    for step in 0..seconds * HZ {
        let t = f64::from(moment) + f64::from(step) / f64::from(HZ);
        flock.step(world.wind_with_weather(t, front)?);
        peak = peak.max(flock.peak_bucket());
        paths.clear();
        for (id, (a, b)) in flock.previous().iter().zip(flock.birds()).enumerate() {
            let [x, y, z] = b.position;
            ensure!(
                b.position.into_iter().all(f32::is_finite),
                "non-finite position"
            );
            low = low.min(z);
            high = high.max(z);
            radius = radius.max(x * x + y * y);
            paths.push(Path {
                id,
                start: a.position,
                end: b.position,
            });
        }
        nearest.check(step, &mut paths);
    }
    let label = if front.is_some() { "clearing" } else { "inlet" };
    let [a, b] = nearest.ids;
    println!(
        "{moment},{label},{n},{seed},{seconds},{low:.3},{high:.3},{:.3},{peak},{:.5},{},{:.5},{a},{b}",
        radius.sqrt(),
        nearest.squared.sqrt(),
        nearest.step,
        nearest.fraction
    );
    Ok(())
}

fn main() -> Result<()> {
    let path = std::env::args_os()
        .nth(1)
        .map(PathBuf::from)
        .context("expected a Fjord pack")?;
    let world = World::new(&Pack::open(&path)?)?;
    // Fix the air in the short studies to the clearing preset used in
    // the recordings. The longer visit follows the ordinary inlet wind.
    let clearing = Some(WeatherSample {
        cover: 0.36,
        rain: 0.02,
        fog: 0.38,
        wind: 0.33,
        heading: 0.67,
        wetness: 0.76,
    });
    println!(
        "moment,weather,birds,seed,seconds,min_z_m,max_z_m,max_radius_m,peak_bucket,min_gap_m,tick,fraction,bird_a,bird_b"
    );
    for n in [1024, 2048, 4096, 8192] {
        for seed in [9801, 1] {
            measure(&world, n, seed, 383600, 40, clearing)?;
        }
    }
    measure(&world, 8192, 1, 383741, 46, clearing)?;
    measure(&world, 2048, 9801, 165900, 1200, None)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn detects_a_closer_pass_between_endpoints() {
        let flight = |id, x0, x1, y| Path {
            id,
            start: [x0, y, 10.],
            end: [x1, y, 10.],
        };
        let mut paths = [
            flight(0, 0.3, 0.1, 2.),
            flight(1, 5., 5., 1.),
            flight(2, 0., 0.2, 1.),
            flight(3, -10., -10., 3.),
        ];
        let mut nearest = Closest {
            squared: 1.004,
            ..Closest::new()
        };
        nearest.check(7, &mut paths);
        assert_eq!(nearest.step, 7);
        assert_eq!(nearest.ids, [2, 0]);
        assert!((nearest.squared - 1.).abs() < 1e-5);
        assert!((nearest.fraction - 0.75).abs() < 1e-5);
    }

    #[test]
    fn the_sweep_finds_the_same_minimum_as_all_pairs() {
        let mut flock = Flock::rising(72, 1).unwrap();
        for step in 0..12 {
            flock.step([1., -1., 0.]);
            let mut paths: Vec<_> = flock
                .previous()
                .iter()
                .zip(flock.birds())
                .enumerate()
                .map(|(id, (a, b))| Path {
                    id,
                    start: a.position,
                    end: b.position,
                })
                .collect();
            let mut expected = f32::INFINITY;
            for (i, a) in paths.iter().enumerate() {
                for b in &paths[i + 1..] {
                    expected = expected.min(a.approach(*b).0);
                }
            }
            let mut nearest = Closest::new();
            nearest.check(step, &mut paths);
            assert_eq!(nearest.squared, expected);
        }
    }

    #[test]
    fn equal_and_diverging_velocities_choose_the_first_endpoint() {
        let a = Path {
            id: 0,
            start: [0.; 3],
            end: [0.25, 0., 0.],
        };
        let mut b = Path {
            id: 1,
            start: [-1., 0., 0.],
            end: [-0.75, 0., 0.],
        };
        assert_eq!(a.approach(b), (1., 0.));
        b.end[0] = -1.25;
        assert_eq!(a.approach(b), (1., 0.));
    }
}
