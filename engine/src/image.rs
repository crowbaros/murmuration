use crate::{
    frame::Pass,
    pack::{LoadCheck, Pack},
};
use anyhow::{Context, Result, ensure};
use std::{borrow::Cow, collections::HashMap, thread};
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

pub fn rgba(pack: &Pack, file: &str, size: [u32; 2]) -> Result<Vec<u8>> {
    plate(pack, file, size, &|| Ok(()))
}

fn plate(pack: &Pack, file: &str, size: [u32; 2], check: &LoadCheck<'_>) -> Result<Vec<u8>> {
    let data = pack.get(&format!("{file}.webp"))?;
    decode(data, size, check).with_context(|| format!("loading {file}"))
}

// Decode directly into the upload buffer. Let the host withdraw a visit even
// while one of the two 31-megapixel terrain images is being decoded.
fn decode(data: &[u8], [width, height]: [u32; 2], check: &LoadCheck<'_>) -> Result<Vec<u8>> {
    use libwebp_sys::{
        VP8StatusCode::{VP8_STATUS_OK, VP8_STATUS_SUSPENDED},
        WEBP_CSP_MODE::MODE_RGBA,
        WebPIDecoder, WebPIDelete, WebPINewRGB, WebPIUpdate,
    };
    use std::ptr::NonNull;

    struct Decoder(NonNull<WebPIDecoder>);
    impl Drop for Decoder {
        fn drop(&mut self) {
            // SAFETY: the sole owner of a successful WebPINewRGB allocation.
            unsafe { WebPIDelete(self.0.as_ptr()) }
        }
    }

    check()?;
    let meta = webp::BitstreamFeatures::new(data).context("bad WebP header")?;
    ensure!(
        !meta.has_animation() && meta.width() == width && meta.height() == height,
        "incompatible WebP plate"
    );
    let stride = i32::try_from(4 * u64::from(width))?;
    let bytes = (stride as usize)
        .checked_mul(height as usize)
        .context("plate too large")?;
    let mut out = vec![0; bytes];
    {
        // SAFETY: out holds every RGBA row at the given stride. It stays
        // exclusively borrowed until the decoder drops, including on error.
        let raw = unsafe { WebPINewRGB(MODE_RGBA, out.as_mut_ptr(), out.len(), stride) };
        let decoder = Decoder(NonNull::new(raw).context("cannot create WebP decoder")?);
        let mut end = 0;
        loop {
            check()?;
            end = (end + 16 * 1024).min(data.len());
            // SAFETY: WebPIUpdate borrows successively larger prefixes of the
            // same immutable input. It retains no pointer past WebPIDelete.
            match unsafe { WebPIUpdate(decoder.0.as_ptr(), data.as_ptr(), end) } {
                VP8_STATUS_OK => break,
                VP8_STATUS_SUSPENDED if end < data.len() => continue,
                _ => anyhow::bail!("cannot decode WebP"),
            }
        }
    }
    // Keep the same rounding as the reference plates, including translucent
    // branches. libwebp's premultiplied output uses different rounding.
    if meta.has_alpha() {
        for block in out.chunks_mut(4 * 1024 * 1024) {
            check()?;
            for px in block.as_chunks_mut::<4>().0 {
                let alpha = px[3] as u16;
                for channel in &mut px[..3] {
                    *channel = ((*channel as u16 * alpha + 127) / 255) as u8;
                }
            }
        }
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
    check: &LoadCheck<'_>,
) -> Result<HashMap<&'static str, w::TextureView>> {
    let mut views = HashMap::new();
    for &(name, stem, size) in plates {
        let data = plate(pack, stem, size, check)?;
        check()?;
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
        // Limit each staging copy to at most 16 MiB, even for the widest
        // plate. Submit the last strip with its mipmaps below.
        let stride = 4 * size[0];
        let mut target = tex.as_image_copy();
        for strip in data.chunks(512 * stride as usize) {
            check()?;
            let rows = strip.len() as u32 / stride;
            queue.write_texture(
                target,
                strip,
                w::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(stride),
                    rows_per_image: None,
                },
                extent([size[0], rows]),
            );
            target.origin.y += rows;
            if target.origin.y < size[1] {
                queue.submit([]);
            }
        }
        drop(data);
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

// Average each 2 × 2 × 2 block of the two-channel weather field. The
// deck and its shadow share the original samples at level zero.
fn reduce_weather(field: &[u8], side: usize) -> Vec<u8> {
    debug_assert!(side.is_multiple_of(2) && field.len() == 2 * side.pow(3));
    let row = 2 * side;
    let plane = row * side;
    let mut coarse = Vec::with_capacity(field.len() / 8);
    for z in (0..field.len()).step_by(2 * plane) {
        for y in (z..z + plane).step_by(2 * row) {
            for x in (y..y + row).step_by(4) {
                let mut sum = [4_u16; 2];
                for i in [x, x + row, x + plane, x + plane + row] {
                    sum[0] += u16::from(field[i]) + u16::from(field[i + 2]);
                    sum[1] += u16::from(field[i + 1]) + u16::from(field[i + 3]);
                }
                coarse.extend(sum.map(|v| (v / 8) as u8));
            }
        }
    }
    coarse
}

pub fn load(
    device: &w::Device,
    queue: &w::Queue,
    pack: &Pack,
    down: &Downsample,
    check: &LoadCheck<'_>,
) -> Result<HashMap<&'static str, w::TextureView>> {
    let mut views = if thread::available_parallelism().is_ok_and(|n| n.get() >= 4) {
        let (terrain, other) = PLATES.split_at(2);
        thread::scope(|scope| -> Result<_> {
            let job = scope.spawn(|| upload(device, queue, pack, down, other, check));
            let mut views = upload(device, queue, pack, down, terrain, check)?;
            views.extend(job.join().unwrap()?);
            Ok(views)
        })?
    } else {
        upload(device, queue, pack, down, PLATES, check)?
    };
    check()?;
    let mut weather = Cow::Borrowed(pack.get("clouds.bin")?);
    ensure!(weather.len() == 2 * 96 * 96 * 96, "wrong cloud dimensions");
    let noise = device.create_texture(&w::TextureDescriptor {
        label: Some("weather"),
        size: w::Extent3d {
            width: 96,
            height: 96,
            depth_or_array_layers: 96,
        },
        // Five even reductions take the 96³ field down to 3³.
        mip_level_count: 6,
        sample_count: 1,
        dimension: w::TextureDimension::D3,
        format: w::TextureFormat::Rg8Unorm,
        usage: Usage::TEXTURE_BINDING | Usage::COPY_DST,
        texture_binding_view_dimension: None,
        view_formats: &[],
    });
    for level in 0..noise.mip_level_count() {
        check()?;
        let size = noise.size().mip_level_size(level, w::TextureDimension::D3);
        let mut target = noise.as_image_copy();
        target.mip_level = level;
        queue.write_texture(
            target,
            &weather,
            w::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(2 * size.width),
                rows_per_image: Some(size.height),
            },
            size,
        );
        if level + 1 < noise.mip_level_count() {
            weather = Cow::Owned(reduce_weather(&weather, size.width as usize));
        }
    }
    drop(weather);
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

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

    #[test]
    fn cloud_shadows_average_both_channels_through_the_depth_of_the_field() {
        let field: Vec<_> = (0..64_u8).flat_map(|i| [i, 255 - i]).collect();
        let coarse = reduce_weather(&field, 4);
        // The first block starts at 0, 4, 16 and 20. Round halves up.
        assert_eq!(
            coarse,
            [
                11, 245, 13, 243, 19, 237, 21, 235, 43, 213, 45, 211, 51, 205, 53, 203
            ]
        );
        assert_eq!(reduce_weather(&coarse, 2), [32, 224]);
    }

    #[test]
    fn translucent_edges_keep_the_original_rounding() {
        let data = [0, 0, 0, 0, 255, 31, 193, 127, 211, 243, 116, 255];
        let encoded = webp::Encoder::from_rgba(&data, 3, 1).encode_lossless();
        let pixels = decode(&encoded, [3, 1], &|| Ok(())).unwrap();
        assert_eq!(pixels, [0, 0, 0, 0, 127, 15, 96, 127, 211, 243, 116, 255]);
        assert!(decode(&encoded, [1, 3], &|| Ok(())).is_err());
    }

    #[test]
    fn a_stop_can_interrupt_a_single_plate_and_retry_keeps_the_same_opaque_pixels() {
        let mut seed = 1_u32;
        let rgb: Vec<_> = (0..192 * 192 * 3)
            .map(|_| {
                seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
                (seed >> 24) as u8
            })
            .collect();
        let encoded = webp::Encoder::from_rgb(&rgb, 192, 192).encode(90.);
        let size = [192, 192];
        let polls = AtomicUsize::new(0);
        let withdrawn = decode(&encoded, size, &|| {
            ensure!(polls.fetch_add(1, Relaxed) < 2, "withdrawn");
            Ok(())
        });
        assert_eq!(withdrawn.unwrap_err().to_string(), "withdrawn");
        let truncated = &encoded[..encoded.len() / 2];
        assert!(decode(truncated, size, &|| Ok(())).is_err());
        let reference = webp::Decoder::new(&encoded).decode().unwrap();
        let pixels = decode(&encoded, size, &|| Ok(())).unwrap();
        assert_eq!(pixels.len(), 192 * 192 * 4);
        for (rgba, rgb) in pixels
            .as_chunks::<4>()
            .0
            .iter()
            .zip(reference.as_chunks::<3>().0)
        {
            assert_eq!(&rgba[..3], rgb);
            assert_eq!(rgba[3], 255);
        }
    }
}
