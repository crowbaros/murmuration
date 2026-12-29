use crate::{
    flight::Flight,
    frame::Layout,
    gpu::Renderer,
    movie::Movie,
    options::{Options, Task},
    pack::Pack,
    pipeline::PreviewCache,
    shutter::Shutter,
    timing::{Timer, deadline, ms},
    world::World,
};
use anyhow::{Result, ensure};
use std::{
    fs::File,
    io::{self, BufWriter, Write},
    time::{Duration, Instant},
};

/// Only the flight and CPU-side shader data cross over from a window or first preview.
pub struct HeldShot {
    pub options: Options,
    pub content: String,
    pub world: World,
    pub flight: Flight,
    pub shaders: PreviewCache,
}

pub fn run(mut options: Options, pack: Pack, world: World, start: Instant) -> Result<()> {
    let content = pack.hash.clone();
    let mut shaders = PreviewCache::default();
    let Some(flight) = render(
        &mut options,
        pack,
        &world,
        start,
        None,
        &mut shaders,
        &wgpu::Instance::default(),
    )?
    else {
        return Ok(());
    };
    retake(HeldShot {
        options,
        content,
        world,
        flight,
        shaders,
    })
}

pub fn retake(mut shot: HeldShot) -> Result<()> {
    // Leave the first wait free of driver resources. Once a second view
    // is requested, reuse the instance. Repeatedly unloading and loading
    // the Vulkan driver can exhaust the process's static thread-local storage.
    let mut instance = None;
    loop {
        // The renderer, decoded pack and output file have been dropped.
        // Return unused compiler and texture pages before a potentially long wait.
        #[cfg(all(target_os = "linux", target_env = "gnu"))]
        {
            unsafe extern "C" {
                fn malloc_trim(pad: usize) -> std::ffi::c_int;
            }
            // SAFETY: glibc's thread-safe allocator hint takes only a padding size.
            unsafe { malloc_trim(0) };
        }
        eprintln!("shot-60\nshot-mix\nshot-clip\nshot-rewind\nshot-forward\nshot-ready");
        if !crate::retake::next(&mut shot.options, io::stdin().lock())? {
            return Ok(());
        }
        let start = Instant::now();
        let pack = Pack::open(&shot.options.pack_path()?)?;
        ensure!(
            pack.hash == shot.content,
            "the held shot needs the original pack"
        );
        let Some(next) = render(
            &mut shot.options,
            pack,
            &shot.world,
            start,
            Some(shot.flight),
            &mut shot.shaders,
            instance.get_or_insert_with(wgpu::Instance::default),
        )?
        else {
            return Ok(());
        };
        shot.flight = next;
    }
}

fn render(
    options: &mut Options,
    pack: Pack,
    world: &World,
    start: Instant,
    mut held: Option<Flight>,
    shaders: &mut PreviewCache,
    instance: &wgpu::Instance,
) -> Result<Option<Flight>> {
    let layout = options.layout()?;
    let mut views = layout.views();
    if let Some(size) = options.panel_size {
        views[0].size = size;
    }
    // Prepare only the variants the first picture needs, in parallel with
    // uploads. Keep the plan so the flock samples that exposure just once.
    let preview = options.hold_shot || held.is_some();
    let mut first = None;
    let mut renderer = Renderer::new(
        instance,
        &pack,
        options.season.is_some(),
        &|| Ok(()),
        preview.then_some(shaders),
        |limit| {
            if !preview {
                return Ok(Vec::new());
            }
            let flight = if let Some(flight) = &mut held {
                flight.reframe(options, world, limit)?;
                flight
            } else {
                held.insert(Flight::new(options, world, limit)?)
            };
            let picture = flight.capture(options, 0, 0);
            let (plan, _) = flight.views(world, &picture, &views, options.samples())?;
            let keys = plan.preview_pipelines(flight.detail.samples(options.samples()));
            first = Some(plan);
            Ok(keys)
        },
    )?;
    if options.task == Task::Track {
        crate::survey::track(options, world, &pack, &renderer)?;
        return Ok(None);
    }
    drop(pack);
    let mut shutter = None;
    let highlights = options.highlights.curve();
    let mut load = crate::quality::Load::default();
    let mut flight = match held {
        Some(flight) => flight,
        None => Flight::new(options, world, renderer.limit)?,
    };
    // A benchmark can restart the flight after warmup. Even a calendar
    // chosen with "Now" must replay the same opening on the measured pass.
    if options.sky.is_some() {
        options.moment = Some(flight.shot.moment);
    }
    let mut movie = if let Some(path) = &options.mp4 {
        let track = options
            .clip_mix
            .map(|levels| crate::audio::clip::track(&mut flight, world, options, levels))
            .transpose()?;
        let size = options.panel_size.unwrap_or(layout.size);
        Some(Movie::start(path, size, options.fps, track)?)
    } else {
        None
    };
    let verbose = options.stats || options.task == Task::Bench;
    if verbose {
        let info = renderer.adapter.get_info();
        eprintln!(
            "adapter={} backend={:?} loaded_ms={:.3} samples={} canvas={}x{} views={} fps={} seed={} start={:.3}",
            info.name,
            info.backend,
            ms(start.elapsed()),
            flight.detail.samples(options.samples()),
            layout.size[0],
            layout.size[1],
            layout.panels.len(),
            if options.uncapped || !options.sample_at.is_empty() {
                0
            } else {
                options.fps
            },
            flight.shot.seed,
            flight.time(0.)
        );
    }
    let clip_start = if options.hold_shot && movie.is_some() {
        flight.clip_start()
    } else {
        None
    };
    let mut out = BufWriter::new(io::stdout().lock());
    let trial = options.task == Task::Bench;
    let timer = if trial { Timer::new(&renderer) } else { None };
    let warm = if trial { options.warmup } else { 0 };
    let frames = options.frame_count();
    if trial {
        writeln!(
            out,
            "frame,world_s,elapsed_ms,interval_ms,work_ms,plan_ms,submit_ms,gpu_ms,paths,draws,buffer_w,buffer_h,detail"
        )?;
    }
    let period = Duration::from_secs_f64(1. / options.fps as f64);
    let mut next = Instant::now();
    let mut origin = next;
    let mut last = next;
    for index in -(i64::from(warm))..i64::from(frames) {
        if index == 0 {
            if warm > 0 && options.flock != 0 {
                let detail = flight.detail;
                flight = Flight::new(options, world, renderer.limit)?;
                flight.detail = detail;
            }
            next = Instant::now();
            origin = next;
            last = next;
            if trial {
                eprintln!("warmup_ms={:.3} frames={warm}", ms(start.elapsed()));
            }
        }
        if trial && !options.uncapped {
            std::thread::sleep(next.saturating_duration_since(Instant::now()));
        }
        let begin = Instant::now();
        let frame = if index < 0 {
            index + i64::from(warm)
        } else {
            index
        } as u32;
        let mut tap = 0;
        let (plan, planned) = loop {
            let plan = if let Some(plan) = first.take() {
                plan
            } else {
                let picture = flight.capture(options, frame, tap);
                flight.views(world, &picture, &views, options.samples())?.0
            };
            let planned = Instant::now();
            let mut encoder = renderer.device.create_command_encoder(&Default::default());
            renderer.encode(
                &plan,
                flight.instances(),
                &mut encoder,
                timer.as_ref().map(Timer::query),
            )?;
            let last = tap + 1 == options.exposures;
            if options.exposures > 1 {
                shutter
                    .get_or_insert_with(|| Shutter::new(&renderer.device, &views))
                    .add(&renderer, &mut encoder, tap, last);
            }
            if let Some(t) = &timer {
                t.capture(&mut encoder);
            }
            renderer.queue.submit([encoder.finish()]);
            if last {
                break (plan, planned);
            }
            tap += 1;
            if tap % 32 == 0 {
                renderer.device.poll(wgpu::PollType::wait_indefinitely())?;
            }
        };
        let submitted = Instant::now();
        if trial {
            let gpu = if let Some(t) = &timer {
                t.read_ms(&renderer.device)?
            } else {
                renderer.device.poll(wgpu::PollType::wait_indefinitely())?;
                f64::NAN
            };
            let end = Instant::now();
            if index >= 0 {
                writeln!(
                    out,
                    "{index},{:.7},{:.5},{:.5},{:.5},{:.5},{:.5},{gpu:.5},{},{},{},{},{:?}",
                    flight.time(f64::from(frame) / f64::from(options.fps)),
                    ms(end - origin),
                    ms(end - last),
                    ms(end - begin),
                    ms(planned - begin),
                    ms(submitted - planned),
                    plan.paths,
                    plan.draws,
                    plan.buffer[0],
                    plan.buffer[1],
                    flight.detail
                )?;
                if index % 300 == 0 {
                    out.flush()?;
                }
            }
            if options.adaptive && load.observe(&mut flight.detail, ms(end - begin), ms(period)) {
                eprintln!("frame={index} detail={:?}", flight.detail);
            }
            last = end;
            next = deadline(next, begin, period);
        } else {
            let (size, mut image) = match options.panel_size {
                Some(size) => (size, renderer.read(0)?),
                None => (layout.size, compose(&renderer, &layout)?),
            };
            if let Some(curve) = &highlights {
                curve.apply(&mut image);
            }
            if options.task == Task::Still {
                let file = if options.hold_shot {
                    File::create_new(&options.output)?
                } else {
                    File::create(&options.output)?
                };
                png(file, size, &image)?;
            } else if let Some(movie) = &mut movie {
                movie.write(&image)?;
                if options.stats && (index % 8 == 0 || index + 1 == i64::from(frames)) {
                    eprintln!("recorded={} total={frames}", index + 1);
                }
            } else {
                out.write_all(&image)?;
            }
        }
        if verbose && (index == 0 || index == -i64::from(warm) || index + 1 == i64::from(frames)) {
            eprintln!(
                "frame={index} paths={} draws={} ms={:.3} elapsed_ms={:.3}",
                plan.paths,
                plan.draws,
                ms(begin.elapsed()),
                ms(start.elapsed())
            );
        }
    }
    out.flush()?;
    if let Some(movie) = movie {
        movie.finish()?;
        if let Some(pose) = clip_start {
            flight.restore_clip_start(pose);
        }
    }
    Ok(options.hold_shot.then_some(flight))
}

fn compose(renderer: &Renderer, layout: &Layout) -> Result<Vec<u8>> {
    let [width, height] = layout.size;
    if layout.panels == [[0, 0, width, height]] {
        return renderer.read(0);
    }
    let mut frame = vec![0; (width * height * 4) as usize];
    for alpha in frame.iter_mut().skip(3).step_by(4) {
        *alpha = 255;
    }
    for (i, &[x, y, w, _]) in layout.panels.iter().enumerate() {
        let pixels = renderer.read(i)?;
        let stride = (w * 4) as usize;
        for (j, line) in pixels.chunks_exact(stride).enumerate() {
            let offset = 4 * ((j + y as usize) * width as usize + x as usize);
            frame[offset..offset + stride].copy_from_slice(line);
        }
    }
    Ok(frame)
}

pub fn png(output: impl Write, [width, height]: [u32; 2], pixels: &[u8]) -> Result<()> {
    let mut writer = png::Encoder::new(BufWriter::new(output), width, height);
    writer.set_color(png::ColorType::Rgba);
    writer.set_source_srgb(png::SrgbRenderingIntent::Perceptual);
    writer.set_compression(png::Compression::Fast);
    let mut sink = writer.write_header()?;
    sink.write_image_data(pixels)?;
    sink.finish()?;
    Ok(())
}
