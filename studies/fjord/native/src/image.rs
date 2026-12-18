use crate::{frame::Pass, pack::Pack};
use anyhow::{Context, Result, ensure};
use std::{collections::HashMap, thread};
use wgpu::{self as w, TextureUsages as Usage};

pub const FORMAT: w::TextureFormat = w::TextureFormat::Rgba8Unorm;
pub const DEPTH: w::TextureFormat = w::TextureFormat::Depth32Float;
type Plate = (&'static str, &'static str, [u32; 2]);
pub const PLATES: &[Plate] = &[
    ("uTerrain", "stone", [6208, 5024]),
    ("uShelter", "soundings", [6208, 5024]),
    ("uVault", "weather", [8192, 1792]),
    ("uWater", "reflection", [7680, 792]),
    ("uGust", "wind", [768, 768]),
    ("uRock", "rock", [2048, 2048]),
    ("uMoonMap", "moon", [896, 896]),
    ("uCape", "cape", [4608, 2592]),
    ("uSpur", "spur", [8064, 1008]),
    ("uFronds", "fronds", [512, 512]),
    ("uRelief", "relief", [2048, 1664]),
    ("uShelf", "skerries", [1664, 896]),
];

pub fn rgba(pack: &Pack, file: &str, [width, height]: [u32; 2]) -> Result<Vec<u8>> {
    let data = pack.get(&format!("{file}.webp"))?;
    let meta = webp::BitstreamFeatures::new(data).context("bad WebP header")?;
    ensure!(
        meta.width() == width && meta.height() == height,
        "incompatible {file} size"
    );
    let image = webp::Decoder::new(data)
        .decode()
        .context("cannot decode WebP")?;
    if image.is_alpha() {
        let mut out = image.to_vec();
        for px in out.as_chunks_mut::<4>().0 {
            let alpha = px[3] as u16;
            for channel in &mut px[..3] {
                *channel = ((*channel as u16 * alpha + 127) / 255) as u8;
            }
        }
        return Ok(out);
    }
    let mut out = vec![255; width as usize * height as usize * 4];
    for (rgb, px) in image
        .as_chunks::<3>()
        .0
        .iter()
        .zip(out.as_chunks_mut::<4>().0)
    {
        px[..3].copy_from_slice(rgb);
    }
    Ok(out)
}

pub fn extent([width, height]: [u32; 2]) -> w::Extent3d {
    w::Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}

fn texture(
    device: &w::Device,
    name: &str,
    size: [u32; 2],
    levels: u32,
    samples: u32,
    format: w::TextureFormat,
    usage: Usage,
) -> w::Texture {
    device.create_texture(&w::TextureDescriptor {
        label: Some(name),
        size: extent(size),
        mip_level_count: levels,
        sample_count: samples,
        dimension: w::TextureDimension::D2,
        format,
        usage,
        texture_binding_view_dimension: None,
        view_formats: &[],
    })
}

fn level(texture: &w::Texture, index: u32) -> w::TextureView {
    texture.create_view(&w::TextureViewDescriptor {
        base_mip_level: index,
        mip_level_count: Some(1),
        ..Default::default()
    })
}

pub type Downsample = crate::blit::Blit;

fn upload(
    device: &w::Device,
    queue: &w::Queue,
    pack: &Pack,
    down: &Downsample,
    plates: &[Plate],
) -> Result<HashMap<&'static str, w::TextureView>> {
    let mut views = HashMap::new();
    for &(name, stem, size) in plates {
        let data = rgba(pack, stem, size)?;
        let levels = extent(size).max_mips(w::TextureDimension::D2);
        let tex = texture(
            device,
            name,
            size,
            levels,
            1,
            FORMAT,
            Usage::COPY_DST | Usage::TEXTURE_BINDING | Usage::RENDER_ATTACHMENT,
        );
        queue.write_texture(
            tex.as_image_copy(),
            &data,
            w::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(4 * size[0]),
                rows_per_image: None,
            },
            tex.size(),
        );
        let mut cmd = device.create_command_encoder(&Default::default());
        let mut source = level(&tex, 0);
        for n in 1..levels {
            let target = level(&tex, n);
            down.copy(device, &mut cmd, &source, &target);
            source = target;
        }
        queue.submit([cmd.finish()]);
        views.insert(name, tex.create_view(&Default::default()));
    }
    Ok(views)
}

pub fn load(
    device: &w::Device,
    queue: &w::Queue,
    pack: &Pack,
    down: &Downsample,
) -> Result<HashMap<&'static str, w::TextureView>> {
    let mut views = if thread::available_parallelism().is_ok_and(|n| n.get() >= 4) {
        let (terrain, other) = PLATES.split_at(2);
        thread::scope(|scope| -> Result<_> {
            let job = scope.spawn(|| upload(device, queue, pack, down, other));
            let mut views = upload(device, queue, pack, down, terrain)?;
            views.extend(job.join().unwrap()?);
            Ok(views)
        })?
    } else {
        upload(device, queue, pack, down, PLATES)?
    };
    let weather = pack.get("clouds.bin")?;
    ensure!(weather.len() == 2 * 96 * 96 * 96, "wrong cloud dimensions");
    let noise = device.create_texture(&w::TextureDescriptor {
        label: Some("weather"),
        size: w::Extent3d {
            width: 96,
            height: 96,
            depth_or_array_layers: 96,
        },
        mip_level_count: 1,
        sample_count: 1,
        dimension: w::TextureDimension::D3,
        format: w::TextureFormat::Rg8Unorm,
        usage: Usage::TEXTURE_BINDING | Usage::COPY_DST,
        texture_binding_view_dimension: None,
        view_formats: &[],
    });
    queue.write_texture(
        noise.as_image_copy(),
        weather,
        w::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(192),
            rows_per_image: Some(96),
        },
        noise.size(),
    );
    views.insert("uWeather", noise.create_view(&Default::default()));
    let empty = texture(
        device,
        "empty",
        [1, 1],
        1,
        1,
        FORMAT,
        Usage::TEXTURE_BINDING | Usage::COPY_DST,
    );
    views.insert("uPeaks", empty.create_view(&Default::default()));
    views.insert("uMirrors", empty.create_view(&Default::default()));
    Ok(views)
}

pub struct Target {
    pub texture: w::Texture,
    pub view: w::TextureView,
    levels: Vec<w::TextureView>,
    msaa: Option<w::TextureView>,
    depth: Option<w::TextureView>,
    samples: u32,
}

impl Target {
    pub fn new(device: &w::Device, pass: &Pass) -> Self {
        let size = pass.size;
        let samples = pass.samples;
        let count = if pass.mips {
            extent(size).max_mips(w::TextureDimension::D2)
        } else {
            1
        };
        let tex = texture(
            device,
            pass.name,
            size,
            count,
            1,
            FORMAT,
            Usage::TEXTURE_BINDING | Usage::RENDER_ATTACHMENT | Usage::COPY_SRC,
        );
        let view = tex.create_view(&Default::default());
        let levels = (0..count).map(|i| level(&tex, i)).collect();
        let surface = |label, format| {
            texture(
                device,
                label,
                size,
                1,
                samples,
                format,
                Usage::RENDER_ATTACHMENT,
            )
            .create_view(&Default::default())
        };
        let msaa = (samples > 1).then(|| surface("multisample", FORMAT));
        let depth = pass.depth.then(|| surface("depth", DEPTH));
        Self {
            texture: tex,
            view,
            levels,
            msaa,
            depth,
            samples,
        }
    }

    pub fn matches(&self, pass: &Pass) -> bool {
        self.texture.size() == extent(pass.size)
            && self.samples == pass.samples
            && self.depth.is_some() == pass.depth
    }

    pub fn colour(&self) -> w::RenderPassColorAttachment<'_> {
        w::RenderPassColorAttachment {
            view: self.msaa.as_ref().unwrap_or(&self.levels[0]),
            depth_slice: None,
            resolve_target: self.msaa.as_ref().map(|_| &self.levels[0]),
            ops: w::Operations {
                load: w::LoadOp::Clear(w::Color::TRANSPARENT),
                store: if self.msaa.is_some() {
                    w::StoreOp::Discard
                } else {
                    w::StoreOp::Store
                },
            },
        }
    }

    pub fn depth(&self) -> Option<w::RenderPassDepthStencilAttachment<'_>> {
        self.depth
            .as_ref()
            .map(|view| w::RenderPassDepthStencilAttachment {
                view,
                depth_ops: Some(w::Operations {
                    load: w::LoadOp::Clear(1.),
                    store: w::StoreOp::Discard,
                }),
                stencil_ops: None,
            })
    }

    pub fn mipmaps(&self, device: &w::Device, encoder: &mut w::CommandEncoder, down: &Downsample) {
        for levels in self.levels.windows(2) {
            down.copy(device, encoder, &levels[0], &levels[1]);
        }
    }
}
