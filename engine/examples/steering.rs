//! Repeatable CPU flight trial without a GPU, pack or Wayland connection.
use anyhow::Result;
use clap::Parser;
use fjord::flock::{Flock, HZ};
use std::{hint::black_box, io::Write, path::PathBuf, time::Instant};

#[derive(Parser)]
struct Trial {
    #[arg(long, default_value_t = 9801)]
    seed: u64,
    #[arg(long, default_value_t = 4096)]
    birds: usize,
    /// Use the player's rising flock, up to 8,192 birds.
    #[arg(long)]
    rising: bool,
    #[arg(long, default_value_t = 60)]
    warmup: u32,
    #[arg(long, default_value_t = 300, value_parser = clap::value_parser!(u32).range(1..=1_000_000))]
    ticks: u32,
    /// Write tick durations in nanoseconds, in execution order, after measurement.
    #[arg(long)]
    samples: Option<PathBuf>,
}

fn main() -> Result<()> {
    let trial = Trial::parse();
    let mut flock = if trial.rising {
        Flock::rising(trial.birds, trial.seed)?
    } else {
        Flock::new(trial.birds, trial.seed)?
    };
    let mut peak_bucket = 0;
    let mut times = Vec::with_capacity(trial.ticks as usize);
    for step in 0..u64::from(trial.ticks) + u64::from(trial.warmup) {
        let t = step as f32 / HZ as f32;
        let wind = [1.1 * (t * 0.17).sin(), 1.3 * (t * 0.23).cos(), 0.];
        let start = Instant::now();
        flock.step(wind);
        black_box(flock.birds());
        if step >= u64::from(trial.warmup) {
            times.push(start.elapsed().as_secs_f64() * 1000.);
            peak_bucket = peak_bucket.max(flock.peak_bucket());
        }
    }
    if let Some(path) = trial.samples {
        let mut samples = std::io::BufWriter::new(std::fs::File::create(path)?);
        for ms in &times {
            writeln!(samples, "{:.0}", ms * 1e6)?;
        }
        samples.flush()?;
    }
    times.sort_unstable_by(f64::total_cmp);
    let percentile = |p: usize| times[(times.len() * p).div_ceil(100) - 1];
    println!("birds,seed,hz,warmup,ticks,workers,peak_bucket,median_ms,p95_ms,p99_ms,max_ms");
    println!(
        "{},{},{},{},{},{},{},{:.4},{:.4},{:.4},{:.4}",
        trial.birds,
        trial.seed,
        HZ,
        trial.warmup,
        trial.ticks,
        flock.workers(),
        peak_bucket,
        percentile(50),
        percentile(95),
        percentile(99),
        percentile(100)
    );
    Ok(())
}
