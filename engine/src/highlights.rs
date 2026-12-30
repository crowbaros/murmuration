//! Keep SDR highlights below a chosen code value without lowering the shadows.
//! Use the same table after final composition on screen and in captures.
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(try_from = "u8")]
pub struct Highlights(u8);

impl Default for Highlights {
    fn default() -> Self {
        Self(100)
    }
}

impl TryFrom<u8> for Highlights {
    type Error = &'static str;

    fn try_from(percent: u8) -> Result<Self, Self::Error> {
        if !(1..=100).contains(&percent) {
            return Err("choose a highlight limit from 1 to 100 percent");
        }
        Ok(Self(percent))
    }
}

impl std::str::FromStr for Highlights {
    type Err = &'static str;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        s.parse::<u8>().unwrap_or(0).try_into()
    }
}

impl Highlights {
    pub fn full(&self) -> bool {
        self.0 == 100
    }

    pub fn curve(self) -> Option<Curve> {
        if self.full() {
            return None;
        }
        let ceiling = f64::from(255 * u16::from(self.0) / 100);
        // Keep unit slope through the shadows, then bend continuously
        // to the requested white point. One gain per RGB triplet preserves
        // the relative colour of warm rocks and blue feathers.
        let knee = 0.6 * ceiling;
        let bend = 1. / (ceiling - knee) - 1. / (255. - knee);
        Some(Curve(std::array::from_fn(|peak| {
            let x = peak as f64 - knee;
            if x <= 0. {
                return 65536;
            }
            let y = knee + x / (1. + bend * x);
            (65536. * y / peak as f64).round() as u32
        })))
    }
}

/// Unsigned gains with 16 fractional bits, indexed by the largest SDR channel.
pub struct Curve(pub(crate) [u32; 256]);

impl Curve {
    pub fn apply(&self, rgba: &mut [u8]) {
        for pixel in rgba.as_chunks_mut::<4>().0 {
            let peak = pixel[0].max(pixel[1]).max(pixel[2]);
            let gain = self.0[usize::from(peak)];
            if gain < 65536 {
                for value in &mut pixel[..3] {
                    *value = ((u32::from(*value) * gain + 32768) >> 16) as u8;
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_limit_preserves_dark_values_and_hue_without_reversing_a_ramp() {
        assert!(Highlights::default().curve().is_none());
        for percent in 1..100 {
            let top = (255 * u16::from(percent) / 100) as u8;
            let curve = Highlights::try_from(percent).unwrap().curve().unwrap();
            let mut previous = 0;
            for peak in 0..=255u8 {
                let original = [peak / 3, peak, peak / 2, 37];
                let mut result = original;
                curve.apply(&mut result);
                assert_eq!(result[3], original[3]);
                assert!(result[1] >= previous && result[1] <= top.min(peak));
                assert!(result[1] - previous <= 1);
                if 5 * u16::from(peak) <= 3 * u16::from(top) {
                    assert_eq!(result, original);
                }
                for n in [0, 2] {
                    let a = u16::from(peak) * u16::from(result[n]);
                    let b = u16::from(result[1]) * u16::from(original[n]);
                    assert!(a.abs_diff(b) <= u16::from(peak));
                }
                previous = result[1];
            }
            assert_eq!(previous, top);
        }
    }

    #[test]
    fn a_lower_limit_never_brightens_a_channel() {
        let mut prior = [0; 256];
        for percent in 1..100 {
            let table = Highlights::try_from(percent).unwrap().curve().unwrap().0;
            assert!(table.iter().zip(prior).all(|(&now, old)| now >= old));
            prior = table;
        }
    }
}
