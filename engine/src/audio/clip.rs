//! A short, deterministic stereo track for the offline encoder.
use super::{Mix, RATE, Synth};
use crate::{flight::Flight, options::Options, world::World};
use anyhow::Result;
use rustix::fs::{MemfdFlags, memfd_create};
use std::{
    fs::File,
    io::{Seek, Write},
};

fn boundary(frame: u32, fps: u32) -> usize {
    // Round absolute positions. A rate such as 29 fps must never accumulate
    // a fractional sample of drift with every picture.
    (frame as usize * RATE + fps as usize / 2) / fps as usize
}

fn fade(index: usize, length: usize) -> f32 {
    let distance = index.min(length - 1 - index);
    let ramp = (RATE / 20).min(length / 2);
    let t = distance.min(ramp) as f32 / ramp as f32;
    t * t * (3. - 2. * t)
}

pub fn track(
    flight: &mut Flight,
    world: &World,
    options: &Options,
    levels: [u8; 3],
) -> Result<File> {
    // A complete 30-second track needs at most 5,760,000 bytes. With one
    // anonymous, seekable input FFmpeg can read either stream first without
    // blocking the renderer on a second pipe. No audio device is opened.
    let mut output = File::from(memfd_create("fjord", MemfdFlags::CLOEXEC)?);
    let mut synth = Synth::new(flight.shot.seed);
    let mut buffer = vec![[0; 2]; RATE.div_ceil(options.fps as usize)];
    let total = boundary(options.frames, options.fps);
    for frame in 0..options.frames {
        let scene = flight.listen(world, options, frame)?;
        let target = Mix::from_scene(&scene).adjusted(levels, 100);
        let first = boundary(frame, options.fps);
        let next = boundary(frame + 1, options.fps);
        let samples = &mut buffer[..next - first];
        synth.fill(target, samples);
        for (i, pair) in samples.iter_mut().enumerate() {
            let gain = fade(first + i, total);
            for ear in pair {
                *ear = ((f32::from(*ear) * gain).round() as i16).to_le();
            }
        }
        output.write_all(bytemuck::cast_slice(samples))?;
    }
    output.rewind()?;
    Ok(output)
}

#[cfg(test)]
mod tests {
    use super::*;
    use clap::Parser;
    use std::io::Read;

    #[test]
    fn every_rate_ends_on_the_sample_clock_and_both_edges_are_quiet() {
        for fps in 1..=360 {
            let total = 30 * fps;
            assert_eq!(boundary(total, fps), 30 * RATE);
            let step = RATE / fps as usize;
            for i in 0..total {
                let count = boundary(i + 1, fps) - boundary(i, fps);
                assert!(count == step || count == step + 1);
            }
            let length = boundary(1, fps);
            assert_eq!(fade(0, length), 0.);
            assert_eq!(fade(length - 1, length), 0.);
            assert!(fade(length / 2, length) > 0.99);
        }
        assert_eq!(boundary(1, 30), 1600);
        assert_eq!(boundary(182, 30), 291200);
    }

    #[test]
    fn the_track_matches_the_drawn_weather_and_downstroke_without_advancing_the_bank() {
        let world = World::from_tracks(&vec![0; 246348]).unwrap();
        for (cue, at, levels) in [
            ("passage", "8.36", [0, 0, 100]),
            ("still", "8.0", [36, 90, 0]),
        ] {
            let options = Options::try_parse_from([
                "fjord",
                "record",
                "--cue",
                cue,
                "--at",
                at,
                "--from-launch",
                "--flock",
                "16",
                "--speed",
                "37",
                "--weather",
                "cycle",
                "--weather-minute",
                "240",
                "--season",
                "spring",
                "--fps",
                "30",
                "--frames",
                "30",
            ])
            .unwrap();
            options.check().unwrap();
            let mut flight = Flight::new(&options, &world, 8192).unwrap();
            let tick = flight.steering_tick();
            let mut pcm = vec![];
            track(&mut flight, &world, &options, levels)
                .unwrap()
                .read_to_end(&mut pcm)
                .unwrap();
            assert_eq!(tick, flight.steering_tick());
            assert_eq!(pcm.len(), RATE * 4);
            assert_eq!(&pcm[..4], &[0; 4]);
            assert_eq!(&pcm[pcm.len() - 4..], &[0; 4]);
            assert!(pcm.iter().any(|&b| b != 0), "{cue}");

            let mut film = Flight::new(&options, &world, 8192).unwrap();
            let mut synth = Synth::new(options.seed);
            for i in 0..30 {
                let shot = film.capture(&options, i, 0);
                let frame = film.scene(&world, &shot).unwrap();
                let mut reference = [[0; 2]; 1600];
                synth.fill(
                    Mix::from_scene(&frame).adjusted(levels, 100),
                    &mut reference,
                );
                for (j, pair) in reference.iter().enumerate() {
                    let n = i as usize * 1600 + j;
                    for (ear, value) in pair.iter().enumerate() {
                        let p = 4 * n + 2 * ear;
                        let sample = i16::from_le_bytes([pcm[p], pcm[p + 1]]);
                        let expected = (f32::from(*value) * fade(n, RATE)).round() as i16;
                        assert_eq!(sample, expected, "{cue} at sample {n}");
                    }
                }
            }
        }
    }
}
