mod batch;
mod flight;
mod gpu;
mod options;
mod outputs;
mod pipeline;
mod presentation;
mod quality;
mod survey;
mod timing;
mod wall;
mod wayland;
mod window;

use anyhow::Result;
use clap::Parser;
use fjord::{blit, frame, image, mesh, pack, world};
use options::{Options, Task};
use std::time::Instant;

fn main() -> Result<()> {
    let start = Instant::now();
    let options = Options::parse();
    options.check()?;
    let pack = pack::Pack::open(&options.pack_path()?)?;
    if options.task == Task::Inspect {
        println!("{}", pack.manifest);
        return Ok(());
    }
    let world = world::World::new(&pack)?;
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
