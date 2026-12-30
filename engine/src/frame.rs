use crate::world::Scene;
use anyhow::{Context, Result, ensure};
use serde::Serialize;
use serde_json::Value;
use std::borrow::Cow;

pub struct Shader {
    pub name: &'static str,
    pub vertex: &'static [u8],
    pub fragment: &'static [u8],
    pub seasonal: Option<&'static [u8]>,
    pub centroids: &'static [u32],
    pub bindings: &'static [(u32, &'static str)],
}

include!(concat!(env!("OUT_DIR"), "/shaders.rs"));

#[derive(Clone)]
pub struct Block(pub [f32; UNIFORM_BYTES / 4]);

impl Block {
    pub fn fill(&mut self, values: &Value) {
        for (name, value) in values.as_object().unwrap() {
            if let Some(at) = offset(name) {
                if let Some(numbers) = value.as_array() {
                    for (dst, n) in self.0[at..].iter_mut().zip(numbers) {
                        *dst = n.as_f64().unwrap() as f32;
                    }
                } else {
                    self.0[at] = value.as_f64().unwrap() as f32;
                }
            }
        }
    }

    pub fn with(&self, values: &Value) -> Self {
        let mut item = self.clone();
        item.fill(values);
        item
    }

    fn set(&mut self, name: &str, value: &[f32]) {
        let at = offset(name).unwrap();
        self.0[at..at + value.len()].copy_from_slice(value);
    }

    fn get<const N: usize>(&self, name: &str) -> [f32; N] {
        let at = offset(name).unwrap();
        self.0[at..at + N].try_into().unwrap()
    }

    fn whole(&self, world: [f32; 4], [w, h]: [u32; 2]) -> Self {
        let mut result = self.clone();
        result.set("uView", &world);
        result.set("uWorld", &world);
        result.set("uPixels", &[w as f32, h as f32]);
        result.set("uFilm", &[0., 0., w as f32, h as f32]);
        result.set("uGrain", &[0., 0.]);
        result
    }
}

#[derive(Clone, Copy, Serialize, Eq, Hash, PartialEq, Debug)]
pub enum Mode {
    Screen,
    Solid,
    Over,
    Transparent,
    Flat,
    Shadow,
    Torrent,
    Depth,
}

pub type Pipeline = (&'static str, Mode, bool, u32);

pub fn playback_pipelines(samples: u32) -> Vec<Pipeline> {
    let mut variants = vec![
        ("coast", Mode::Screen, true, samples),
        ("scouts", Mode::Over, true, samples),
        ("birds", Mode::Flat, false, 1),
        ("birds", Mode::Transparent, true, samples),
        ("shadow", Mode::Shadow, false, 1),
        ("flight", Mode::Over, true, samples),
        ("flight", Mode::Depth, true, samples),
        ("flight", Mode::Screen, true, 1),
        ("flight", Mode::Solid, true, 1),
        ("nimbus", Mode::Screen, false, 1),
        ("stratus", Mode::Screen, false, 1),
        ("divide", Mode::Solid, true, 1),
        ("bank", Mode::Solid, true, 1),
        ("pines", Mode::Solid, true, 1),
        ("torrent", Mode::Torrent, true, 1),
        ("reef", Mode::Screen, true, 1),
        ("bank", Mode::Over, true, samples),
        ("pines", Mode::Over, true, samples),
        ("reef", Mode::Over, true, samples),
        ("rest", Mode::Over, true, samples),
        ("spray", Mode::Over, true, samples),
        ("canopy", Mode::Over, true, samples),
        ("canopy", Mode::Transparent, true, samples),
        ("focus", Mode::Screen, true, samples),
        ("trim", Mode::Screen, false, 1),
    ];
    if samples != 1 {
        variants.extend([
            ("coast", Mode::Screen, true, 1),
            ("scouts", Mode::Over, true, 1),
            ("bank", Mode::Over, true, 1),
            ("pines", Mode::Over, true, 1),
        ]);
    }
    variants
}

/// Compile both foreground sample counts before adaptive playback starts.
/// A tier change is a particularly bad time to compile a pipeline.
pub fn adaptive_pipelines(samples: u32) -> Vec<Pipeline> {
    let mut variants = playback_pipelines(samples);
    if samples != 1 {
        for pipeline in playback_pipelines(1) {
            if !variants.contains(&pipeline) {
                variants.push(pipeline);
            }
        }
    }
    variants
}

#[derive(Serialize)]
pub struct Draw {
    pub shader: &'static str,
    pub mesh: Cow<'static, str>,
    pub mode: Mode,
    pub count: Option<u32>,
    #[serde(skip)]
    pub block: Block,
}

#[derive(Serialize)]
pub struct Pass {
    pub name: &'static str,
    pub size: [u32; 2],
    pub depth: bool,
    pub samples: u32,
    pub mips: bool,
    pub draws: Vec<Draw>,
    pub panel: Option<usize>,
}

impl Pass {
    pub fn pipeline(&self, draw: &Draw) -> Pipeline {
        (draw.shader, draw.mode, self.depth, self.samples)
    }

    fn new(name: &'static str, size: [u32; 2], depth: bool, samples: u32, mips: bool) -> Self {
        Self {
            name,
            size,
            depth,
            samples,
            mips,
            draws: vec![],
            panel: None,
        }
    }

    fn add(
        &mut self,
        shader: &'static str,
        mesh: impl Into<Cow<'static, str>>,
        mode: Mode,
        block: Block,
    ) {
        self.draws.push(Draw {
            shader,
            mesh: mesh.into(),
            mode,
            count: None,
            block,
        });
    }

    fn birds(
        &mut self,
        shader: &'static str,
        mesh: &'static str,
        mode: Mode,
        block: Block,
        count: u32,
    ) {
        self.draws.push(Draw {
            shader,
            mesh: mesh.into(),
            mode,
            count: Some(count),
            block,
        });
    }

    fn narrows(&mut self, base: &Block, below: bool) {
        let mut layer = base.clone();
        layer.set("uBelow", &[if below { 1. } else { 0. }]);
        self.add("bank", "narrows", Mode::Over, layer.clone());
        self.add("pines", "stands", Mode::Over, layer);
    }

    fn actors(&mut self, base: &Block, cast: &[&Value]) {
        for bird in cast {
            let mesh = if bird["quality"] == true {
                "witness"
            } else {
                "outlier"
            };
            let block = base.with(bird);
            if bird["uPassing"][1].as_f64().unwrap() < 0.997 {
                self.add("flight", mesh, Mode::Depth, block.clone());
            }
            self.add("flight", mesh, Mode::Over, block);
        }
    }
}

fn pair(value: &Value) -> [u32; 2] {
    [0, 1].map(|i| value[i].as_u64().unwrap() as u32)
}

pub const STEERING_KIND: u32 = 9;

fn dense(flock: &Value) -> bool {
    flock["uWind"][1] == STEERING_KIND
        || (flock["number"].as_u64().unwrap() > 500 && flock["uFlow"][3].as_f64().unwrap() < 2.)
}

#[derive(Serialize)]
pub struct Plan {
    #[serde(skip)]
    pub portrait: bool,
    pub passes: Vec<Pass>,
    pub paths: usize,
    pub draws: usize,
    pub buffer: [u32; 2],
}

#[derive(Clone, Debug, PartialEq)]
pub struct Layout {
    pub size: [u32; 2],
    pub panels: Vec<[u32; 4]>,
}

pub fn inside([w, h]: [u32; 2], [x, y, a, b]: [u32; 4]) -> bool {
    a > 0 && b > 0 && a <= w && b <= h && x <= w - a && y <= h - b
}

pub fn check_portrait(size: [u32; 2], area: [u32; 4]) -> Result<()> {
    ensure!(inside(size, area), "portrait area outside canvas");
    Ok(())
}

impl Layout {
    pub fn new(size: [u32; 2], mut panels: Vec<[u32; 4]>) -> Result<Self> {
        let [w, h] = size;
        ensure!(
            w > 0 && h > 0 && w <= 16384 && h <= 16384 && w * h <= 48_000_000,
            "unsupported canvas {w}x{h}"
        );
        if panels.is_empty() {
            panels.push([0, 0, w, h]);
        }
        ensure!(panels.len() <= 8, "at most eight panels");
        for (i, &[x, y, a, b]) in panels.iter().enumerate() {
            ensure!(inside(size, [x, y, a, b]), "panel {} outside canvas", i + 1);
            for &[u, v, c, d] in &panels[..i] {
                ensure!(
                    u + c <= x || v + d <= y || x + a <= u || y + b <= v,
                    "panels overlap"
                );
            }
        }
        Ok(Self { size, panels })
    }

    pub fn views(&self) -> Vec<View> {
        self.panels
            .iter()
            .copied()
            .enumerate()
            .map(|(i, rect)| View::native(i, rect))
            .collect()
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct View {
    pub id: usize,
    pub rect: [u32; 4],
    pub size: [u32; 2],
}

impl View {
    pub fn native(id: usize, rect: [u32; 4]) -> Self {
        Self {
            id,
            rect,
            size: [rect[2], rect[3]],
        }
    }

    fn crop(&self, frame: &Block, [fw, fh]: [u32; 2]) -> Result<Block> {
        let [left, top, rw, rh] = self.rect;
        let [w, h] = self.size;
        ensure!(
            w > 0
                && h > 0
                && rw > 0
                && rh > 0
                && rw <= fw
                && rh <= fh
                && left <= fw - rw
                && top <= fh - rh,
            "panel outside canvas"
        );
        if self.rect == [0, 0, fw, fh] && self.size == [fw, fh] {
            return Ok(frame.clone());
        }
        let [x, y, a, b] = frame.get("uView");
        let axis = |centre: f32, span: f32, offset: u32, extent: u32, full: u32| {
            let scale = f64::from(span) / f64::from(full);
            let anchor = f64::from(offset) + 0.5 * (f64::from(extent) - f64::from(full));
            [
                (f64::from(centre) + anchor * scale) as f32,
                (f64::from(extent) * scale) as f32,
            ]
        };
        let [cx, sx] = axis(x, a, left, rw, fw);
        let [cy, sy] = axis(y, b, top, rh, fh);
        let horizontal = w as f32 / rw as f32;
        let vertical = h as f32 / rh as f32;
        let px = left as f32 * horizontal;
        let py = (fh - top - rh) as f32 * vertical;
        let mut view = frame.clone();
        view.set("uPixels", &[w as f32, h as f32]);
        view.set(
            "uFilm",
            &[px, py, fw as f32 * horizontal, fh as f32 * vertical],
        );
        view.set("uGrain", &[px.round(), py.round()]);
        view.set("uView", &[cx, cy, sx, sy]);
        Ok(view)
    }
}

impl Plan {
    /// Keep playback's compilation order, skipping variants this picture won't use.
    pub fn preview_pipelines(&self, samples: u32) -> Vec<Pipeline> {
        let mut keys = playback_pipelines(samples);
        keys.retain(|key| {
            self.passes
                .iter()
                .any(|pass| pass.draws.iter().any(|draw| pass.pipeline(draw) == *key))
        });
        keys
    }

    pub fn new(scene: &Scene, views: &[View], samples: u32, limit: u32) -> Result<Self> {
        let mut frame = Block([0.; UNIFORM_BYTES / 4]);
        frame.fill(&scene.common);
        let buffer = pair(&scene.common["uBuffer"]);
        let sky = frame.whole(frame.get("uWorld"), buffer);
        let mut passes = vec![];
        mountains(&frame, &sky, buffer, scene.unscaled_buffer, &mut passes);
        let paths = flocks(scene, &sky, buffer, samples, &mut passes)?;
        let cast = reflections(scene, &mut frame, limit, &mut passes);
        // A fixed view can start on an odd pixel. Place all panels on the
        // original film before aligning pixel pairs or applying panel scale.
        let [w, h] = frame.get::<2>("uPixels").map(|n| n as u32);
        let [left, bottom, width, height] = frame.get::<4>("uFilm").map(|n| n as u32);
        let framed = [w, h] != [width, height];
        if framed {
            ensure!(
                inside([width, height], [left, bottom, w, h]),
                "camera outside film"
            );
            frame = frame.whole(frame.get("uWorld"), [width, height]);
        }
        for mut panel in views.iter().copied() {
            if framed {
                ensure!(inside([w, h], panel.rect), "panel outside camera");
                panel.rect[0] += left;
                panel.rect[1] += height - h - bottom;
            }
            panel.compose(&frame, scene, &cast, samples, limit, &mut passes)?;
        }
        let draws = passes.iter().map(|p| p.draws.len()).sum();
        Ok(Self {
            portrait: scene.framed
                || scene
                    .vigil
                    .as_ref()
                    .is_some_and(|v| v["uLookout"][0].as_f64() == Some(1.)),
            passes,
            paths,
            draws,
            buffer,
        })
    }
}

fn high_cloud(buffer: [u32; 2], unscaled: Option<[u32; 2]>) -> [u32; 2] {
    let extent = |size: [u32; 2]| {
        let stride = ((size[1] + 384) / 768).max(1);
        size.map(|v| v.div_ceil(stride))
    };
    let size = extent(buffer);
    // A smaller terrain buffer can cross a stride boundary. At 4K this
    // would turn 720 rows of cloud into 864 just as the load rises.
    if let Some(full) = unscaled {
        let limit = extent(full);
        [0, 1].map(|i| size[i].min(limit[i]))
    } else {
        size
    }
}

fn mountains(
    frame: &Block,
    sky: &Block,
    buffer: [u32; 2],
    unscaled: Option<[u32; 2]>,
    passes: &mut Vec<Pass>,
) {
    let [x, y, z, falls] = frame.get("uFalls");
    let summit = frame.get::<4>("uSummit")[3] > 0.;
    // Mountain colour, cloud depth and flock occlusion all lose the
    // ridge at zero altitude blend. The cloud can still cover the inlet.
    if falls > 0. || (summit && frame.get::<4>("uThermal")[2] > 0.) {
        let mut peaks = Pass::new("uPeaks", buffer, true, 1, false);
        if falls > 0. {
            let mut rock = sky.clone();
            rock.set("uStrait", &[x, y, z - 5.3, 1.]);
            peaks.add("bank", "cliff", Mode::Solid, rock.clone());
            peaks.add("pines", "groves", Mode::Solid, rock);
            peaks.add("torrent", "torrent", Mode::Torrent, sky.clone());
        } else {
            peaks.add("divide", "divide", Mode::Solid, sky.clone());
        }
        passes.push(peaks);
    }
    if summit && falls <= 0. {
        let extent = high_cloud(buffer, unscaled);
        let mut valley = Pass::new("uShelf", extent, false, 1, false);
        let mut cloud = sky.clone();
        cloud.set("uPixels", &extent.map(|v| v as f32));
        valley.add("stratus", "screen", Mode::Screen, cloud);
        passes.push(valley);
    }
}

fn flocks(
    scene: &Scene,
    sky: &Block,
    buffer: [u32; 2],
    samples: u32,
    passes: &mut Vec<Pass>,
) -> Result<usize> {
    let mut flock = Pass::new("uFlock", buffer, false, 1, true);
    let mut shadow = Pass::new("uPenumbra", [1024, 256], false, 1, true);
    let mut meshes = vec![];
    let mut paths = 0;
    for batch in &scene.flocks {
        let count = batch["number"].as_u64().context("missing flock size")?;
        ensure!((1..=38170).contains(&count), "flock outside vertex buffer");
        let close = match batch.get("uFlockView") {
            Some(view) => view[0].as_u64().context("invalid close flock size")?,
            None => 0,
        };
        ensure!(
            close == 0 || (batch["uWind"][1] == 8 && dense(batch) && close <= count),
            "close flock outside flight"
        );
        paths += count as usize;
        if !dense(batch) {
            continue;
        }
        let school = if batch["uWind"][1] == STEERING_KIND {
            "live"
        } else {
            "school"
        };
        if close < count {
            flock.birds("birds", school, Mode::Flat, sky.with(batch), count as u32);
        }
        if batch["uFlow"][3].as_f64().unwrap() < 0.5 {
            shadow.birds(
                "shadow",
                school,
                Mode::Shadow,
                sky.with(batch),
                count as u32,
            );
        }
        if close > 0 {
            let mut layer = sky.with(batch);
            layer.set("uFlockLayer", &[1.]);
            meshes.push((layer, close as u32));
        }
    }
    if !meshes.is_empty() {
        flock.depth = true;
        flock.samples = samples;
        for draw in &mut flock.draws {
            draw.mode = Mode::Transparent;
        }
        for (layer, count) in meshes {
            flock.birds("scouts", "scouts", Mode::Over, layer, count);
        }
    }
    passes.extend([flock, shadow]);
    Ok(paths)
}

fn reflections<'a>(
    scene: &'a Scene,
    frame: &mut Block,
    limit: u32,
    passes: &mut Vec<Pass>,
) -> Vec<&'a Value> {
    let shallow = frame.get::<4>("uShallows")[0] > 0.;
    let strait = frame.get::<4>("uStrait")[3] != 0.;
    let (mirrors, mut cast): (Vec<_>, Vec<_>) =
        scene.cast.iter().partition(|bird| bird["uPassing"][0] == 4);
    cast.sort_by(|a, b| {
        b["uCentre"][1]
            .as_f64()
            .unwrap()
            .total_cmp(&a["uCentre"][1].as_f64().unwrap())
    });
    if shallow || strait || !mirrors.is_empty() {
        let size = pair(&scene.common["uMirrorPixels"]).map(|n| n.min(limit));
        let mut lake = Pass::new("uMirrors", size, true, 1, true);
        let mut surface = frame.whole(frame.get("uSkim"), size);
        for bird in mirrors {
            lake.add(
                "flight",
                "outlier",
                if strait { Mode::Solid } else { Mode::Screen },
                surface.with(bird),
            );
        }
        if shallow {
            surface.set("uBelow", &[1.]);
            lake.add("reef", "reef", Mode::Screen, surface.clone());
        }
        if strait {
            lake.narrows(&surface, true);
        }
        passes.push(lake);
    } else {
        frame.set("uSkim", &[0.; 4]);
    }
    cast
}

impl View {
    fn aligned(&self, canvas: [u32; 2], limit: u32) -> Self {
        let [x, y, w, h] = self.rect;
        if self.size != [w, h] || !inside(canvas, self.rect) {
            return *self;
        }
        let align = |start: u32, length: u32, full: u32| {
            let end = start + length;
            let before = if length < limit { start % 2 } else { 0 };
            let after = if end < full && length + before < limit {
                end % 2
            } else {
                0
            };
            (start - before, length + before + after)
        };
        let (left, width) = align(x, w, canvas[0]);
        let (bottom, height) = align(canvas[1] - y - h, h, canvas[1]);
        Self::native(self.id, [left, canvas[1] - bottom - height, width, height])
    }

    fn compose(
        &self,
        frame: &Block,
        scene: &Scene,
        cast: &[&Value],
        samples: u32,
        limit: u32,
        passes: &mut Vec<Pass>,
    ) -> Result<()> {
        let i = self.id;
        let first = passes.len();
        let [fw, fh] = frame.get::<2>("uPixels").map(|n| n as u32);
        let aligned = self.aligned([fw, fh], limit);
        let [w, h] = aligned.size;
        let mut view = aligned.crop(frame, [fw, fh])?;
        let mut bg = view.clone();
        if let Some(lens) = &scene.lens {
            if aligned.rect == [0, 0, fw, fh] && aligned.size == [fw, fh] {
                bg.fill(lens)
            } else {
                padded(&mut bg, limit);
            }
        }
        let [bx, by, _, height] = bg.get("uFilm");
        let stride = (height / 519.).round().clamp(2., 6.) as u32 + scene.cloud_step;
        let size = bg.get::<2>("uPixels").map(|v| v as u32);
        let mut cloud = Pass::new(
            "uDeck",
            size.map(|n| n.div_ceil(stride) + 4),
            false,
            1,
            false,
        );
        let offset = |c: f32| stride as f32 * ((c / stride as f32).floor() - 1.) - c;
        bg.set("uBankView", &[offset(bx), offset(by), stride as f32, 0.]);
        cloud.add("nimbus", "screen", Mode::Screen, bg.clone());
        passes.push(cloud);
        let focus = frame.get::<2>("uFocus")[1] > 0.;
        let blur = scene.lens.is_some();
        let mut image = if blur {
            Pass::new("uHaze", size, true, if focus { samples } else { 1 }, true)
        } else {
            Pass::new("output", size, true, samples, false)
        };
        image.add("coast", "screen", Mode::Screen, bg.clone());
        for batch in scene.flocks.iter().filter(|b| !dense(b)) {
            image.birds(
                "scouts",
                "scouts",
                Mode::Over,
                bg.with(batch),
                batch["number"].as_u64().unwrap() as u32,
            );
        }
        let (distant, near): (Vec<_>, Vec<_>) = cast
            .iter()
            .copied()
            .partition(|c| focus && c["uPassing"][0] != 0);
        if focus {
            image.actors(&bg, &distant);
            image.narrows(&bg, false);
        }
        if blur {
            passes.push(image);
            image = Pass::new("output", [w, h], true, samples, false);
            view.set("uBorder", &bg.get::<2>("uBorder"));
            image.add("focus", "screen", Mode::Screen, view.clone());
        }
        image.actors(&view, &near);
        image.foreground(scene, &view, focus);
        if aligned.size != self.size {
            image.name = "uOverscan";
            passes.push(image);
            image = Pass::new("output", self.size, false, 1, false);
            let [x, y, _, height] = self.rect;
            let left = x - aligned.rect[0];
            let bottom = (aligned.rect[1] + h) - (y + height);
            view.set("uBorder", &[left as f32, bottom as f32]);
            image.add("trim", "screen", Mode::Screen, view);
        }
        passes.push(image);
        for pass in &mut passes[first..] {
            pass.panel = Some(i);
        }
        Ok(())
    }
}

impl Pass {
    fn foreground(&mut self, scene: &Scene, view: &Block, focus: bool) {
        let shallow = view.get::<4>("uShallows")[0] > 0.;
        let strait = view.get::<4>("uStrait")[3] != 0.;
        let [q, sign, _, _] = view.get("uBrush");
        if sign != 0. && q < 0.52 {
            self.add("spray", "spray", Mode::Over, view.clone());
        }
        if let Some(vigil) = &scene.vigil {
            let perch = view.with(vigil);
            self.add("rest", "ledge", Mode::Over, perch.clone());
            if perch.get::<4>("uDeparture")[3] < 0.5 {
                self.add("rest", "roost", Mode::Over, perch);
            }
        }
        if shallow {
            self.add("reef", "reef", Mode::Over, view.clone());
        }
        if strait && !focus {
            self.narrows(view, false);
        }
        if let Some(trees) = &scene.trees {
            for (part, mode) in [Mode::Over, Mode::Transparent].into_iter().enumerate() {
                for tree in trees {
                    self.add(
                        "canopy",
                        format!("tree{}-{part}", tree["type"]),
                        mode,
                        view.with(tree),
                    );
                }
            }
        }
    }
}

fn padded(view: &mut Block, limit: u32) {
    let [w, h] = view.get("uPixels");
    let [x, y, a, b] = view.get("uView");
    let [px, py, fw, fh] = view.get("uFilm");
    let [gx, gy] = view.get("uGrain");
    let step = 2f32.powf((0.004 * h / b).log2().ceil().max(3.));
    let pad = (0.017 * h / (b * step)).ceil() * step;
    let fit = |size: f32, offset: f32| {
        let edge = pad + offset % step;
        let extent = (((size + edge + pad) / step).ceil() * step).min(limit as f32);
        let before = if extent < size + edge + pad {
            ((extent - size) / 2.).floor().max(0.)
        } else {
            edge
        };
        (extent, before, (extent - size) * 0.5 - before)
    };
    let (u, l, dx) = fit(w, gx);
    let (v, t, dy) = fit(h, gy);
    view.set("uBorder", &[l, t]);
    view.set("uPixels", &[u, v]);
    view.set("uFilm", &[px - l, py - t, fw, fh]);
    view.set(
        "uView",
        &[x + a * dx / w, y - b * dy / h, a * u / w, b * v / h],
    );
    view.set("uGrain", &[gx - l, gy - t]);
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn study_flock(near: Value) -> Scene {
        serde_json::from_value(json!({
            "common": {
                "uBuffer": [3840, 1080], "uPixels": [3840, 1080],
                "uFilm": [0, 0, 3840, 1080], "uWorld": [-0.17, 0.33, 0.4, 0.1125],
                "uView": [-0.17, 0.33, 0.4, 0.1125]
            },
            "cast": [], "framed": true,
            "flocks": [
                {"number":38170, "uFlow":[0,0,0,0], "uWind":[0,8,0,1], "uFlockView":[near,0.19,3.56,1]},
                {"number":1300, "uFlow":[0,0,0,1]},
                {"number":15, "uFlow":[0,0,0,3]}
            ]
        }))
        .unwrap()
    }

    #[test]
    fn the_cloud_outlasts_the_mountain_during_descent() {
        let mut scene = study_flock(json!(0));
        for (summit, altitude, falls, peaks, shelf) in [
            (0., 0., 0., false, false),
            (0.5, 0., 0., false, true),
            (0.5, 1e-7, 0., true, true),
            (1., 1., 0., true, true),
            (0., 0., 1e-7, true, false),
        ] {
            scene.common["uSummit"] = json!([0, 0, 47, summit]);
            scene.common["uThermal"] = json!([0, 0, altitude, 112]);
            scene.common["uFalls"] = json!([0, 0, 0, falls]);
            let plan = Plan::new(&scene, &[], 4, 8192).unwrap();
            let draws = |name| plan.passes.iter().any(|pass| pass.name == name);
            assert_eq!(draws("uPeaks"), peaks, "at {summit}/{altitude}/{falls}");
            assert_eq!(draws("uShelf"), shelf, "at {summit}/{altitude}/{falls}");
        }
    }

    #[test]
    fn a_small_steering_bank_uses_its_own_instances_once_for_both_views() {
        let mut scene = study_flock(json!(0));
        scene
            .flocks
            .push(json!({"number": 32, "uWind":[0,9,0,1], "uFlow":[0,0,0,0]}));
        let views = [
            View::native(0, [0, 0, 1920, 1080]),
            View::native(1, [1920, 0, 1920, 1080]),
        ];
        let plan = Plan::new(&scene, &views, 1, 8192).unwrap();
        let uses: Vec<_> = plan
            .passes
            .iter()
            .flat_map(|p| &p.draws)
            .filter(|draw| draw.mesh == "live")
            .map(|draw| (draw.shader, draw.count))
            .collect();
        assert_eq!(uses, [("birds", Some(32)), ("shadow", Some(32))]);
        assert_eq!(plan.paths, 38170 + 1300 + 15 + 32);
    }

    #[test]
    fn one_flock_and_one_shadow_serve_every_panel_through_the_approach() {
        let views = [
            View::native(0, [0, 0, 1920, 1080]),
            View::native(1, [1920, 0, 1920, 1080]),
        ];
        for samples in [1, 4] {
            for near in [0, 1, 18307, 38170] {
                let scene = study_flock(json!(near));
                let plan = Plan::new(&scene, &views, samples, 8192).unwrap();
                assert_eq!(plan.paths, 38170 + 1300 + 15);
                assert!(plan.portrait);
                let flock = &plan.passes[0];
                assert_eq!(
                    (flock.name, flock.panel, flock.mips),
                    ("uFlock", None, true)
                );
                assert_eq!(
                    flock.draws.len(),
                    1 + usize::from(near < 38170) + usize::from(near > 0)
                );
                assert_eq!(flock.depth, near > 0);
                assert_eq!(flock.samples, if near > 0 { samples } else { 1 });
                if near < 38170 {
                    let distant = &flock.draws[0];
                    assert_eq!((distant.shader, distant.count), ("birds", Some(38170)));
                    assert_eq!(
                        distant.block.get("uFlockView"),
                        [near as f32, 0.19, 3.56, 1.]
                    );
                    assert_eq!(
                        distant.mode,
                        if near == 0 {
                            Mode::Flat
                        } else {
                            Mode::Transparent
                        }
                    );
                }
                if near > 0 {
                    let wings = flock.draws.last().unwrap();
                    assert_eq!(
                        (wings.shader, wings.count, wings.mode),
                        ("scouts", Some(near), Mode::Over)
                    );
                    assert_eq!(wings.block.get("uFlockLayer"), [1.]);
                    assert_eq!(wings.block.get("uView"), [-0.17, 0.33, 0.4, 0.1125]);
                }
                let shadow = &plan.passes[1];
                assert_eq!(
                    (shadow.name, shadow.panel, shadow.draws.len()),
                    ("uPenumbra", None, 1)
                );
                assert_eq!(shadow.draws[0].count, Some(38170));
                for view in views {
                    let local: Vec<_> = plan
                        .passes
                        .iter()
                        .filter(|p| p.panel == Some(view.id))
                        .flat_map(|p| &p.draws)
                        .filter(|d| d.count.is_some())
                        .collect();
                    assert_eq!(local.len(), 1);
                    assert_eq!((local[0].shader, local[0].count), ("scouts", Some(15)));
                    assert_eq!(local[0].block.get("uFlockLayer"), [0.]);
                }
            }
        }
    }

    #[test]
    fn only_birds_in_the_face_can_switch_to_close_meshes() {
        for count in [
            json!(38171),
            json!(-1),
            json!(0.5),
            json!(1_u64 << 32),
            Value::Null,
        ] {
            assert!(Plan::new(&study_flock(count), &[], 4, 8192).is_err());
        }
        for (key, field) in [
            ("uWind", json!([0, 1, 0, 1])),
            ("uFlow", json!([0, 0, 0, 3])),
            ("number", json!(500)),
        ] {
            let mut scene = study_flock(json!(1));
            scene.flocks[0][key] = field;
            assert!(Plan::new(&scene, &[], 4, 8192).is_err());
        }
    }

    #[test]
    fn bookmarks_keep_the_panel_for_a_close_portrait_or_a_flight_that_uses_it() {
        for (framed, close, keep) in [
            (true, false, true),
            (false, true, true),
            (true, true, true),
            (false, false, false),
        ] {
            let scene: Scene = serde_json::from_value(json!({
                "common": {"uBuffer": [3840, 1350], "uWorld": [0, 0.5, 2.84, 1]},
                "cast": [],
                "flocks": [],
                "framed": framed,
                "vigil": {"uLookout": [u8::from(close), 0, 0, 0]}
            }))
            .unwrap();
            let plan = Plan::new(&scene, &[], 1, 8192).unwrap();
            assert_eq!(plan.portrait, keep);
        }
    }

    #[test]
    fn layouts_support_gaps_and_portrait_but_reject_overflow() {
        let panels = vec![[0, 200, 3840, 2160], [3896, 0, 1440, 2560]];
        assert!(Layout::new([5336, 2560], panels.clone()).is_ok());
        assert!(Layout::new([5320, 2560], panels).is_err());
        assert!(Layout::new([800, 600], vec![[u32::MAX, 0, 300, 300]]).is_err());
        assert!(Layout::new([800, 600], vec![[0, 0, 500, 500], [300, 0, 400, 400]]).is_err());
    }

    #[test]
    fn nested_panels_keep_the_full_film_at_fractional_scale() {
        // The camera chose the 1920 × 1080 rectangle at (240, 135)
        // on 2880 × 1620 film. Film coordinates start at lower left.
        let scene: Scene = serde_json::from_value(json!({
            "common": {
                "uBuffer": [2880, 1620], "uPixels": [1920, 1080],
                "uFilm": [240, 405, 2880, 1620], "uWorld": [0.2, 0.5, 2.4, 1.35]
            },
            "cast": [], "flocks": [], "framed": false
        }))
        .unwrap();
        let left = View::native(0, [0, 0, 960, 1080]);
        let right = View {
            id: 1,
            rect: [960, 36, 960, 720],
            size: [1200, 900],
        };
        let plan = Plan::new(&scene, &[left, right], 4, 8192).unwrap();
        let coast = |id| {
            &plan
                .passes
                .iter()
                .find(|p| p.panel == Some(id) && p.draws[0].shader == "coast")
                .unwrap()
                .draws[0]
                .block
        };
        let first = coast(0);
        let second = coast(1);
        assert_eq!(first.get("uFilm"), [240., 404., 2880., 1620.]);
        assert_eq!(second.get("uFilm"), [1500., 911.25, 3600., 2025.]);
        assert_eq!(second.get("uGrain"), [1500., 911.]);
        let [x, _, w, _] = first.get("uView");
        let [u, _, v, _] = second.get("uView");
        assert!((x + w / 2. - (u - v / 2.)).abs() < 1e-7);
        let outside = View::native(1, [961, 0, 960, 1080]);
        assert!(Plan::new(&scene, &[outside], 4, 8192).is_err());
    }

    #[test]
    fn an_off_centre_frame_uses_the_same_pixel_pairs_as_the_original_film() {
        let scene: Scene = serde_json::from_value(json!({
            "common": {
                "uBuffer": [1920, 1080], "uPixels": [960, 540],
                "uFilm": [413, 211, 1920, 1080], "uWorld": [0, 0.5, 1.77, 1]
            },
            "cast": [], "flocks": [], "framed": false
        }))
        .unwrap();
        let panel = View::native(0, [0, 0, 960, 540]);
        let plan = Plan::new(&scene, &[panel], 4, 8192).unwrap();
        let mut layers = plan.passes.iter().rev();
        let trim = &layers.next().unwrap().draws[0];
        assert_eq!(trim.shader, "trim");
        assert_eq!(trim.block.get("uBorder"), [1., 1.]);
        let image = layers.next().unwrap();
        assert_eq!(image.size, [962, 542]);
        assert_eq!(
            image.draws[0].block.get("uFilm"),
            [412., 210., 1920., 1080.]
        );
    }

    #[test]
    fn panel_fragments_share_the_whole_canvas_pixel_pairs() {
        let scene: Scene = serde_json::from_value(json!({
            "common": {
                "uBuffer": [1920, 1080], "uPixels": [1920, 1080],
                "uFilm": [0, 0, 1920, 1080], "uView": [0, 0.5, 1.77, 1]
            },
            "cast": [], "flocks": [], "framed": false
        }))
        .unwrap();
        for (left, right) in [(816, 1920), (817, 1920), (816, 1919), (817, 1919)] {
            for (bottom, top) in [(428, 948), (429, 948), (428, 947), (429, 947)] {
                let view = View::native(3, [left, 1080 - top, right - left, top - bottom]);
                let plan = Plan::new(&scene, &[view], 4, 8192).unwrap();
                let mut layers = plan.passes.iter().rev();
                let output = layers.next().unwrap();
                assert_eq!(output.name, "output");
                assert_eq!(output.size, view.size);
                assert_eq!(output.panel, Some(3));
                let image = if view.size == [1104, 520] {
                    output
                } else {
                    assert_eq!((output.samples, output.depth), (1, false));
                    let trim = &output.draws[0];
                    assert_eq!(trim.shader, "trim");
                    assert_eq!(
                        trim.block.get("uBorder"),
                        [(left % 2) as f32, (bottom % 2) as f32]
                    );
                    layers.next().unwrap()
                };
                assert_eq!(image.panel, Some(3));
                assert_eq!((image.samples, image.depth), (4, true));
                assert_eq!(image.size, [1104, 520]);
                assert_eq!(
                    image.draws[0].block.get("uFilm"),
                    [816., 428., 1920., 1080.]
                );
            }
        }
    }

    #[test]
    fn alignment_respects_texture_limits_and_scaled_panels() {
        let view = View::native(1, [1, 0, 8192, 8191]);
        let canvas = [8193, 8192];
        assert_eq!(
            view.aligned(canvas, 8192),
            View::native(1, [1, 0, 8192, 8192])
        );
        let odd = View::native(1, [0, 0, 8191, 8191]);
        assert_eq!(odd.aligned([8191, 8191], 8192), odd);
        assert_eq!(odd.aligned(canvas, 8191), odd);
        assert_eq!(
            odd.aligned(canvas, 8192),
            View::native(1, [0, 0, 8192, 8192])
        );
        let scaled = View {
            size: [4096, 4096],
            ..view
        };
        assert_eq!(scaled.aligned(canvas, 8192), scaled);
        let outside = View::native(1, [1, 1, 640, 480]);
        assert_eq!(outside.aligned([640, 480], 8192), outside);
    }
}
