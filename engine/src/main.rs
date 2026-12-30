mod audio;
mod batch;
mod bookmark;
mod calibration;
mod crop;
mod desktop;
mod flight;
mod framing;
mod gpu;
mod helper;
mod landscape;
mod live;
mod mark;
mod movie;
mod opening;
mod options;
mod pipeline;
mod power;
mod quality;
mod retake;
mod season;
mod shutter;
mod sky;
mod soft_light;
mod speed;
mod survey;
mod timing;
mod wall;
mod window;

use anyhow::Result;
use clap::FromArgMatches;
use fjord::{blit, frame, image, mesh, outputs, pack, presentation, world};
use options::{Options, Task};
use std::time::Instant;

fn main() -> Result<()> {
    let mut options = Options::from_arg_matches(&Options::cli().get_matches())?;
    if options.studio_info {
        println!("{}", Options::studio_info());
        return Ok(());
    }
    if let Some(seed) = options.forecast {
        let minutes = fjord::cycle::forecast(seed);
        println!(
            "{}",
            serde_json::json!({ "seed": seed, "minutes": minutes })
        );
        return Ok(());
    }
    if options.list_screens {
        println!("{}", serde_json::to_string(&outputs::screens()?)?);
        return Ok(());
    }
    if options.desktop_v1 && !desktop::start(&mut options)? {
        return Ok(());
    }
    let start = Instant::now();
    let Some(pack) = desktop::load(&options, |check| {
        pack::Pack::open_cancellable(&options.pack_path()?, check)
    })?
    else {
        return Ok(());
    };
    if desktop::cancelled(&options) {
        return Ok(());
    }
    bookmark::restore(&mut options, &pack.hash)?;
    options.check()?;
    if options.task == Task::Inspect {
        println!("{}", pack.manifest);
        return Ok(());
    }
    let mut world = world::World::new(&pack)?;
    if let Some(sky) = options.sky {
        world = world.with_observer(sky.observer(std::io::stdin().lock())?);
    }
    if options.task == Task::Scene {
        let opening = opening::Opening::new(&options, &pack.hash, &world.schedule()?)?;
        if options.spectacle_times {
            println!("{}", opening.spectacle_times(&world)?);
        } else {
            println!("{}", serde_json::to_string_pretty(&opening)?);
        }
        return Ok(());
    }
    if options.stats || options.task == Task::Bench {
        eprintln!(
            "content={} decoded_ms={:.2}",
            pack.hash,
            1000. * start.elapsed().as_secs_f64()
        );
    }
    if options.task == Task::Watch {
        window::run(options, pack, world, start)
    } else {
        batch::run(options, pack, world, start)
    }
}
