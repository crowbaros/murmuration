//! A playback limit independent of the camera, choreography and frame rate.
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(try_from = "u8")]
pub struct Speed(u8);

impl Default for Speed {
    fn default() -> Self {
        Self(100)
    }
}

impl TryFrom<u8> for Speed {
    type Error = &'static str;

    fn try_from(percent: u8) -> Result<Self, Self::Error> {
        if !(25..=100).contains(&percent) {
            return Err("choose a flight speed from 25 to 100 percent");
        }
        Ok(Self(percent))
    }
}

impl std::str::FromStr for Speed {
    type Err = &'static str;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        s.parse::<u8>().unwrap_or(0).try_into()
    }
}

impl Speed {
    pub fn normal(&self) -> bool {
        *self == Self::default()
    }

    pub fn for_view(self, gentle: bool) -> Self {
        if gentle { self.min(Self(48)) } else { self }
    }

    // Step through quarter speeds with a final stop at the chosen ceiling.
    // Returning to the top in Gentle also restores the normal setting for M.
    pub fn step(self, faster: bool, limit: Self, gentle: bool) -> Self {
        let current = self.for_view(gentle);
        let top = limit.for_view(gentle);
        if !faster {
            return Self(((current.0 - 1) / 25 * 25).max(25));
        }
        if current == top {
            return self;
        }
        let next = Self((current.0 / 25 + 1) * 25);
        if next >= top { limit } else { next }
    }

    pub fn rate(self) -> f64 {
        f64::from(self.0) / 100.
    }

    pub fn permille(self) -> u32 {
        u32::from(self.0) * 10
    }
}
