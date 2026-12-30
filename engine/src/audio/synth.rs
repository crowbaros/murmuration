use super::{FRAMES, RATE};
use crate::world::Scene;
use serde_json::Value;
use std::f32::consts::TAU;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub(super) struct Mix {
    water: [f32; 2],
    wind: [f32; 2],
    wing: [f32; 2],
}

fn value(v: &Value) -> f32 {
    v.as_f64().unwrap_or_default() as f32
}

impl Mix {
    pub(super) fn adjusted(self, levels: [u8; 3], volume: u8) -> Self {
        // Scale both ears equally, before the envelope. No change to the
        // weather, the downstroke chosen by the listener, or the stereo pan.
        let [water, wind, wing] = levels.map(|v| f32::from(v) * f32::from(volume) / 10_000.);
        Self {
            water: self.water.map(|v| v * water),
            wind: self.wind.map(|v| v * wind),
            wing: self.wing.map(|v| v * wing),
        }
    }

    pub(super) fn from_scene(scene: &Scene) -> Self {
        let sky = &scene.common;
        let runoff = value(&sky["uCoast"][0]);
        let wind = value(&sky["uCoast"][2]);
        let gust = value(&sky["uAir"][3]);
        let rain = value(&sky["uLight"][2]);
        let night = value(&sky["uLight"][1]);
        let still = value(&sky["uStill"]);
        // Follow the same wave phases as the water, including a slowed or held sky.
        let swell = |phase: f32| 0.5 - 0.5 * (TAU * phase).cos();
        let lap = value(&sky["uDrift"][3]);
        let roll = value(&sky["uTorrent"][0]);
        let hush = (1. - 0.7 * still) * (1. - 0.18 * night);
        let water = (0.032 + 0.036 * runoff + 0.022 * rain) * hush;
        let air = (0.017 + 0.074 * gust + 0.046 * wind.abs() + 0.032 * rain)
            * (0.72 + 0.28 * swell(value(&sky["uTorrent"][2])))
            * hush;
        let mut mix = Self {
            water: [0., 0.29].map(|delay| {
                water * (0.52 + 0.82 * swell(lap + delay).powi(3) + 0.31 * swell(roll - delay))
            }),
            wind: [air * (1. - 0.22 * wind), air * (1. + 0.22 * wind)],
            wing: [0.; 2],
        };

        // The cast is camera-relative with the eye at (0, 0, 5.3). Hear only
        // the strongest near downstroke, never its reflection or a distant bank.
        let mut strongest = 0.;
        for bird in &scene.cast {
            let pass = &bird["uPassing"];
            if pass[0] == 4 {
                continue;
            }
            let centre = &bird["uCentre"];
            let x = value(&centre[0]);
            let y = value(&centre[1]);
            let z = value(&centre[2]) - 5.3;
            let distance = (x * x + y * y + z * z).sqrt();
            let near = ((17. - distance) / 14.).clamp(0., 1.);
            // The two outer wing flexes carry the force of the stroke in flight.mjs.
            let flex = &bird["uFlex"];
            let stroke = (value(&flex[3]) + value(&flex[15]) - 0.32).clamp(0., 1.);
            let strength = near * value(&pass[1]) * stroke * (1. - still);
            if strength > strongest {
                let pan = (2.85 * x / distance.max(1.)).clamp(-1., 1.);
                mix.wing = [1. - 0.7 * pan, 1. + 0.7 * pan].map(|v| 0.10 * strength * v);
                strongest = strength;
            }
        }
        mix
    }
}

#[derive(Clone, Default)]
struct Band {
    low: f32,
    base: f32,
}

impl Band {
    fn sample(&mut self, noise: f32, high: f32, low: f32) -> f32 {
        self.low += high * (noise - self.low);
        self.base += low * (self.low - self.base);
        self.low - self.base
    }
}

#[derive(Clone, Default)]
struct Shore {
    wash: Band,
    foam: Band,
    spray: f32,
    phase: f32,
    pitch: f32,
}

impl Shore {
    fn sample(&mut self, noise: f32) -> f32 {
        // Air bubbles ring briefly and rise in pitch as they collapse.
        if noise > 0.9996 && self.spray < 0.02 {
            self.spray = 1.;
            let frequency = 450. + 840. * (noise - 0.9996) / 0.0004;
            self.pitch = TAU * frequency / RATE as f32;
            self.phase = 0.;
        }
        self.spray *= 0.998;
        self.phase += self.pitch * (1. - 0.15 * self.spray);
        let burst = self.spray * (1. - self.spray);
        self.wash.sample(noise, 0.11, 0.013)
            + (0.07 + burst) * self.foam.sample(noise, 0.43, 0.16)
            + 0.42 * burst * self.phase.sin()
    }
}

#[derive(Clone)]
pub(super) struct Synth {
    seed: u32,
    levels: Mix,
    shore: [Shore; 2],
    air: Band,
    feather: Band,
}

impl Synth {
    pub(super) fn new(seed: u32) -> Self {
        Self {
            seed: seed.wrapping_add(0x9e3779b9).max(1),
            levels: Mix::default(),
            shore: Default::default(),
            air: Band::default(),
            feather: Band::default(),
        }
    }

    fn noise(&mut self) -> f32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 17;
        self.seed ^= self.seed << 5;
        (self.seed as i32) as f32 / 2147483648.
    }

    pub(super) fn block(&mut self, target: Mix) -> [[i16; 2]; FRAMES] {
        let mut samples = [[0; 2]; FRAMES];
        self.fill(target, &mut samples);
        samples
    }

    pub(super) fn fill(&mut self, target: Mix, samples: &mut [[i16; 2]]) {
        for stereo in samples {
            let breeze = self.noise();
            let feathers = self.noise();
            let wind = self.air.sample(breeze, 0.019, 0.004);
            let wing = self.feather.sample(feathers, 0.19, 0.022);
            for (i, sample) in stereo.iter_mut().enumerate() {
                let noise = self.noise();
                let water = self.shore[i].sample(noise);
                // Fade in from silence and ease across seeks. Feathers move faster.
                let level = &mut self.levels;
                level.water[i] += 0.0003 * (target.water[i] - level.water[i]);
                level.wind[i] += 0.0003 * (target.wind[i] - level.wind[i]);
                level.wing[i] += 0.0015 * (target.wing[i] - level.wing[i]);
                if level.wing[i] < 1e-7 {
                    level.wing[i] = 0.;
                }
                let sum = water * level.water[i] + wind * level.wind[i] + wing * level.wing[i];
                *sample = (sum.clamp(-0.10, 0.10) * i16::MAX as f32).round() as i16;
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn inlet() -> Scene {
        serde_json::from_value(json!({
            "common": {
                "uCoast": [0, 0, 0, 0], "uAir": [0, 0, 0, 0.3],
                "uLight": [0, 0, 0, 0], "uDrift": [0, 0, 0, 0],
                "uTorrent": [0, 0, 0, 0], "uStill": 0
            },
            "framed": false, "flocks": [], "cast": []
        }))
        .unwrap()
    }

    #[test]
    fn the_passage_moves_from_open_water_to_a_close_stroke() {
        // The escort is procedural, so these two shots need no exported tracks.
        let rt = rquickjs::Runtime::new().unwrap();
        let context = rquickjs::Context::full(&rt).unwrap();
        context.with(|js| {
            js.eval::<(), _>("const trackBytes = new Uint8Array()")
                .unwrap();
            js.eval::<(), _>(include_str!(concat!(env!("OUT_DIR"), "/flight.js")))
                .unwrap();
            let sample: rquickjs::Function = js.globals().get("sample").unwrap();
            let listen = |time| {
                let shot = json!({
                    "width": 1920, "height": 1080, "limit": 8192,
                    "cue": "passage", "moment": 691, "seed": 9801, "time": time
                });
                let frame: String = sample.call((shot.to_string(),)).unwrap();
                Mix::from_scene(&serde_json::from_str(&frame).unwrap())
            };
            let before = listen(691.);
            let during = listen(699.6);
            assert_ne!(before.water, during.water);
            assert_ne!(before.wind, during.wind);
            assert_eq!(before.wing, [0.; 2]);
            assert!(during.wing.iter().any(|&level| level > 0.04));
        });
    }

    #[test]
    fn weather_and_the_water_clock_shape_the_bed() {
        let mut scene = inlet();
        let calm = Mix::from_scene(&scene);
        scene.common["uDrift"][3] = json!(0.5);
        let swell = Mix::from_scene(&scene);
        assert!(swell.water[0] > calm.water[0]);
        assert_eq!(swell.wind, calm.wind);
        scene.common["uLight"][2] = json!(1);
        scene.common["uCoast"] = json!([1, 0, -1, 0]);
        scene.common["uAir"][3] = json!(1);
        let storm = Mix::from_scene(&scene);
        assert!(storm.water[0] > swell.water[0]);
        assert!(storm.wind[0] > storm.wind[1] && storm.wind[1] > calm.wind[1]);
        scene.common["uCoast"][2] = json!(1);
        let other_bank = Mix::from_scene(&scene);
        assert_eq!(other_bank.wind, [storm.wind[1], storm.wind[0]]);
        scene.common["uLight"][1] = json!(1);
        assert!(Mix::from_scene(&scene).water[0] < storm.water[0]);
    }

    #[test]
    fn downstrokes_are_local_and_do_not_stack() {
        let mut scene = inlet();
        let bird = |x, y, role, opacity, force| {
            json!({
                "uCentre": [x, y, 5.3, 0.535], "uPassing": [role, opacity, 0, 0],
                "uFlex": [0, 0, 0, force, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, force]
            })
        };
        let bed = Mix::from_scene(&scene);
        scene.cast = vec![
            bird(0, 18, 0, 1, 0.7),
            bird(0, 4, 4, 1, 0.7),
            bird(0, 4, 1, 0, 0.7),
            bird(0, 4, 1, 1, -0.4),
        ];
        assert_eq!(Mix::from_scene(&scene), bed);
        let left = bird(-2, 6, 0, 1, 0.7);
        scene.cast.push(left.clone());
        let near = Mix::from_scene(&scene);
        assert!(near.wing[0] > near.wing[1] && near.wing[1] > 0.);
        scene.cast.push(left);
        assert_eq!(Mix::from_scene(&scene), near);
        scene.cast = vec![bird(2, 6, 0, 1, 0.7)];
        assert_eq!(Mix::from_scene(&scene).wing, [near.wing[1], near.wing[0]]);
        scene.cast[0]["uCentre"][1] = json!(14);
        assert!(Mix::from_scene(&scene).wing[1] < near.wing[0]);
        scene.common["uStill"] = json!(1);
        assert_eq!(Mix::from_scene(&scene).wing, [0.; 2]);
    }

    #[test]
    fn deterministic_quiet_stereo_fades_in_even_with_a_near_wing() {
        let mix = Mix {
            water: [0.14; 2],
            wind: [0.2; 2],
            wing: [0.16, 0.04],
        };
        let mut a = Synth::new(9801);
        let mut b = Synth::new(9801);
        let first = a.block(mix);
        assert_eq!(first, b.block(mix));
        assert_ne!(first, Synth::new(2).block(mix));
        assert!(first[0].iter().all(|v| v.abs() < 12));
        assert!(first.iter().any(|[l, r]| l != r));
        assert_eq!(Synth::new(0).block(Mix::default()), [[0; 2]; FRAMES]);
        for _ in 0..100 {
            let block = a.block(mix);
            assert_eq!(block, b.block(mix));
            assert!(block.iter().flatten().all(|sample| sample.abs() <= 3277));
        }
    }

    #[test]
    fn isolating_layers_preserves_the_stereo_image_and_the_original_sum() {
        let mix = Mix {
            water: [0.031, 0.052],
            wind: [0.048, 0.024],
            wing: [0.008, 0.026],
        };
        assert_eq!(mix.adjusted([100; 3], 100), mix);
        assert_eq!(mix.adjusted([0; 3], 100), Mix::default());
        let water = mix.adjusted([100, 0, 0], 100);
        let wind = mix.adjusted([0, 100, 0], 100);
        let wing = mix.adjusted([0, 0, 100], 100);
        assert_eq!(
            water,
            Mix {
                water: mix.water,
                ..Mix::default()
            }
        );
        assert_eq!(
            wind,
            Mix {
                wind: mix.wind,
                ..Mix::default()
            }
        );
        assert_eq!(
            wing,
            Mix {
                wing: mix.wing,
                ..Mix::default()
            }
        );
        let quieter = mix.adjusted([100, 50, 0], 50);
        assert_eq!(quieter.water, mix.water.map(|v| v / 2.));
        assert_eq!(quieter.wind, mix.wind.map(|v| v / 4.));
        assert_eq!(quieter.wing, [0.; 2]);
        let mut full = Synth::new(9801);
        let mut layers = [water, wind, wing].map(|layer| (Synth::new(9801), layer));
        for _ in 0..20 {
            let expected = full.block(mix);
            let blocks = layers.each_mut().map(|(synth, layer)| synth.block(*layer));
            for (i, stereo) in expected.iter().enumerate() {
                for (ear, sample) in stereo.iter().enumerate() {
                    let sum: i16 = blocks.iter().map(|layer| layer[i][ear]).sum();
                    assert!(sample.abs_diff(sum) <= 2);
                }
            }
        }
    }
}
