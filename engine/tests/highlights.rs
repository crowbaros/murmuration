//! Read the actual presentation shader back without opening a desktop window.
use fjord::{
    blit::{Blit, Entrance},
    highlights::Highlights,
};
use std::time::{Duration, Instant};
use wgpu::{self as w, TextureFormat::*};

#[test]
#[ignore = "requires a Vulkan graphics adapter"]
fn the_presentation_curve_matches_capture_before_and_after_srgb_conversion() {
    let adapter = pollster::block_on(w::Instance::default().request_adapter(&Default::default()))
        .expect("a Vulkan adapter");
    let (device, queue) = pollster::block_on(adapter.request_device(&Default::default())).unwrap();
    let size = w::Extent3d {
        width: 256,
        height: 256,
        depth_or_array_layers: 1,
    };
    let texture = |format, usage| {
        device.create_texture(&w::TextureDescriptor {
            label: None,
            size,
            mip_level_count: 1,
            sample_count: 1,
            dimension: w::TextureDimension::D2,
            format,
            usage,
            texture_binding_view_dimension: None,
            view_formats: &[],
        })
    };
    let source = texture(
        Rgba8Unorm,
        w::TextureUsages::TEXTURE_BINDING | w::TextureUsages::COPY_DST,
    );
    let layout = w::TexelCopyBufferLayout {
        bytes_per_row: Some(1024),
        ..Default::default()
    };
    let mut pixels = Vec::new();
    for y in 0..=255u8 {
        for x in 0..=255u8 {
            let mut colour = [x, y.min(x), (255 - y).min(x), 255];
            colour[..3].rotate_left(usize::from(y % 3));
            pixels.extend_from_slice(&colour);
        }
    }
    queue.write_texture(source.as_image_copy(), &pixels, layout, size);
    let output = device.create_buffer(&w::BufferDescriptor {
        label: None,
        size: pixels.len() as u64,
        usage: w::BufferUsages::MAP_READ | w::BufferUsages::COPY_DST,
        mapped_at_creation: false,
    });
    let source = source.create_view(&Default::default());
    for format in [Rgba8Unorm, Bgra8Unorm, Rgba8UnormSrgb, Bgra8UnormSrgb] {
        let target = texture(
            format,
            w::TextureUsages::RENDER_ATTACHMENT | w::TextureUsages::COPY_SRC,
        );
        for percent in [1, 20, 43, 61, 80, 99, 100] {
            let highlights = Highlights::try_from(percent).unwrap();
            let mut reference = pixels.clone();
            if let Some(curve) = highlights.curve() {
                curve.apply(&mut reference);
            }
            if matches!(format, Bgra8Unorm | Bgra8UnormSrgb) {
                for pixel in reference.as_chunks_mut::<4>().0 {
                    pixel.swap(0, 2);
                }
            }
            let check = |blit: &Blit, sixteenths: u16| {
                let mut cmd = device.create_command_encoder(&Default::default());
                blit.copy(
                    &device,
                    &mut cmd,
                    &source,
                    &target.create_view(&Default::default()),
                );
                cmd.copy_texture_to_buffer(
                    target.as_image_copy(),
                    w::TexelCopyBufferInfo {
                        buffer: &output,
                        layout,
                    },
                    size,
                );
                queue.submit([cmd.finish()]);
                output.slice(..).map_async(w::MapMode::Read, |r| r.unwrap());
                device.poll(w::PollType::wait_indefinitely()).unwrap();
                {
                    let data = output.slice(..).get_mapped_range().unwrap();
                    let mut worst = 0;
                    let mut peak = 0;
                    // Live presentation flips the render target vertically.
                    for (actual, expected) in data
                        .as_chunks::<1024>()
                        .0
                        .iter()
                        .rev()
                        .zip(reference.as_chunks::<1024>().0.iter())
                    {
                        for (pixel, other) in actual
                            .as_chunks::<4>()
                            .0
                            .iter()
                            .zip(expected.as_chunks::<4>().0.iter())
                        {
                            assert_eq!(pixel[3], 255);
                            for i in 0..3 {
                                let expected = ((u16::from(other[i]) * sixteenths + 8) / 16) as u8;
                                worst = worst.max(pixel[i].abs_diff(expected));
                                peak = peak.max(pixel[i]);
                            }
                        }
                    }
                    println!(
                        "{format:?} {percent}% {sixteenths}/16 peak {peak} maximum error {worst}"
                    );
                    let tolerance = u8::from(matches!(format, Rgba8UnormSrgb | Bgra8UnormSrgb));
                    // The reference rounds twice during the rise. The shader
                    // combines both gains and rounds the final colour just once.
                    assert!(worst <= tolerance + u8::from(sixteenths < 16));
                    assert!(
                        u16::from(peak) <= u16::from(percent) * 255 / 100 + u16::from(tolerance)
                    );
                }
                output.unmap();
            };
            let display = Blit::display(&device, format, highlights);
            let mut entrance = Entrance::new(&device, highlights);
            let opening = entrance.display(&device, format);
            let loaded = Instant::now();
            assert!(entrance.prepare(&queue, loaded));
            check(&opening, 6);
            let first = loaded + Duration::from_secs(5);
            entrance.presented(first);
            entrance.presented(first + Duration::from_millis(400));
            assert!(entrance.prepare(&queue, first + Duration::from_millis(600)));
            check(&opening, 11);
            // A returning panel must pick up the same light immediately.
            check(&entrance.display(&device, format), 11);
            assert!(!entrance.prepare(&queue, first + Duration::from_millis(1200)));
            check(&display, 16);
        }
    }
}
