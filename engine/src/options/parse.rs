//! Read option values, and the clock behind a default opening.
use anyhow::{Context, Result, ensure};
use std::time::{SystemTime, UNIX_EPOCH};

pub(crate) fn parse_size(text: &str) -> Result<[u32; 2]> {
    let (w, h) = text.split_once('x').context("use WIDTHxHEIGHT")?;
    let result = [w.parse()?, h.parse()?];
    ensure!(
        result.iter().all(|&v| (1..=16384).contains(&v)),
        "dimensions must be 1–16384"
    );
    ensure!(result[0] * result[1] <= 48_000_000, "canvas exceeds 48 MP");
    Ok(result)
}

fn percentages(text: &str) -> Result<[u8; 3]> {
    let mut parts = text.split(',');
    let mut levels = [0; 3];
    for level in &mut levels {
        *level = parts
            .next()
            .and_then(|p| p.parse().ok())
            .context("expected three whole percentages")?;
    }
    ensure!(parts.next().is_none(), "expected exactly three percentages");
    Ok(levels)
}

pub(super) fn parse_mix(text: &str) -> Result<[u8; 3]> {
    let levels = percentages(text)?;
    ensure!(
        levels.iter().all(|&n| n <= 100),
        "use water,wind,wings percentages from 0 to 100"
    );
    Ok(levels)
}

pub(super) fn parse_framing(text: &str) -> Result<crate::framing::Framing> {
    percentages(text)?.try_into()
}

pub(super) fn parse_panel(text: &str) -> Result<[u32; 4]> {
    let (size, origin) = text.split_once('+').context("use WIDTHxHEIGHT+X+Y")?;
    let [w, h] = parse_size(size)?;
    let (x, y) = origin.split_once('+').context("expected two offsets")?;
    Ok([x.parse()?, y.parse()?, w, h])
}

pub fn time(s: &str) -> Result<f64> {
    let t = s.parse::<f64>()?;
    ensure!(t.abs() < 1e10, "time is outside the supported range");
    Ok(t)
}

pub fn epoch() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_secs_f64()
        - 1767225600.
}
