//! CPU cost of the choreography, from a shot to the parsed scene.
use anyhow::Result;
use clap::Parser;
use fjord::{
    weather::WeatherState,
    world::{Shot, World},
};
use std::{hint::black_box, path::PathBuf, time::Instant};

#[derive(Parser)]
struct Trial {
    /// The recorded flight, such as worlds/fjord/drafts/river/tracks.bin.
    tracks: PathBuf,
    #[arg(long, default_value_t = 9801)]
    seed: u32,
    #[arg(long, default_value_t = 20, value_parser = clap::value_parser!(u32).range(..=100_000))]
    warmup: u32,
    /// Sampled frames of every shot, in 60 Hz steps.
    #[arg(long, default_value_t = 200, value_parser = clap::value_parser!(u32).range(1..=100_000))]
    frames: u32,
}

const SHOTS: [(Option<&str>, f64, f64); 12] = [
    (None, 691., 12.),
    (None, 3293., 1.),
    (None, 166171.602, 0.),
    (None, 383626., 0.),
    (Some("great"), 691., 9.6),
    (Some("eclipse"), 7632., 9.6),
    (Some("still"), 691., 9.6),
    (Some("leviathan"), 1096., 23.8),
    (Some("encounter"), 691., 34.3),
    (Some("divide"), 990., 90.),
    (Some("crosswind"), 1200., 15.),
    (Some("last"), 1091., 30.8),
];

fn main() -> Result<()> {
    let trial = Trial::parse();
    let world = World::from_tracks(&std::fs::read(&trial.tracks)?)?;
    let weather = WeatherState::climate(trial.seed, 0).sample();
    let mut times = [const { Vec::new() }; 3];
    for frame in 0..trial.warmup + trial.frames {
        for (i, (cue, moment, elapsed)) in SHOTS.into_iter().enumerate() {
            let shot = Shot {
                width: 3840,
                height: 2160,
                moment,
                time: moment + elapsed + f64::from(frame) / 60.,
                cue: cue.map(String::from),
                seed: trial.seed,
                locked: false,
                natural: false,
                exclude: vec![],
                reduced: false,
                dim: false,
                wall: None,
                portrait_area: None,
                limit: 8192,
            };
            // Every other shot flies through the live weather.
            let weather = (i % 2 == 1).then_some(weather);
            let start = Instant::now();
            black_box(world.scene_with_weather(&shot, weather)?);
            let sample = start.elapsed();
            black_box(world.wind_with_weather(shot.time, weather)?);
            let wind = start.elapsed() - sample;
            black_box(world.schedule()?);
            let schedule = start.elapsed() - sample - wind;
            if frame >= trial.warmup {
                for (times, time) in times.iter_mut().zip([sample, wind, schedule]) {
                    times.push(time.as_secs_f64() * 1e6);
                }
            }
        }
    }
    println!("call,shots,calls,median_us,p99_us");
    for (name, times) in ["sample", "wind", "schedule"].iter().zip(&mut times) {
        times.sort_unstable_by(f64::total_cmp);
        let percentile = |p: usize| times[(times.len() * p).div_ceil(100) - 1];
        let (count, median, p99) = (times.len(), percentile(50), percentile(99));
        println!("{name},{},{count},{median:.1},{p99:.1}", SHOTS.len());
    }
    Ok(())
}
