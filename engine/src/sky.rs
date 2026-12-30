//! Optional calendar light. The fictional inlet is the only shareable place.
use anyhow::{Result, anyhow, ensure};
use std::io::Read;

pub const FJORD: [f64; 2] = [62., -6.];

#[derive(Clone, Copy, Debug, PartialEq, Eq, clap::ValueEnum)]
pub enum Sky {
    #[value(help = "The fictional inlet at 62° N, 6° W")]
    Fjord,
    #[value(help = "One private [latitude, longitude] JSON pair on standard input")]
    Local,
}

impl Sky {
    pub fn observer(self, input: impl Read) -> Result<[f64; 2]> {
        if self == Self::Fjord {
            return Ok(FJORD);
        }
        // A single bounded pipe, closed by Studio. Discard parser diagnostics
        // because they can quote the value or a pasted place name.
        let mut bytes = vec![];
        input
            .take(129)
            .read_to_end(&mut bytes)
            .map_err(|_| anyhow!("could not read the private sky position"))?;
        ensure!(bytes.len() <= 128, "sky position exceeds 128 bytes");
        let [lat, lon]: [f64; 2] = serde_json::from_slice(&bytes)
            .map_err(|_| anyhow!("expected one numeric [latitude, longitude] pair"))?;
        ensure!(
            (-90.0..=90.0).contains(&lat) && (-180.0..=180.0).contains(&lon),
            "latitude or longitude out of range"
        );
        Ok([lat, lon])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_inlet_never_reads_stdin_and_a_private_sky_has_two_bounded_numbers() {
        assert_eq!(Sky::Fjord.observer(b"ignored".as_slice()).unwrap(), FJORD);
        for input in ["[0,0]", "[-90,180]", "[90,-180]", "[12.5,-6.8]\n"] {
            assert!(Sky::Local.observer(input.as_bytes()).is_ok());
        }
        for input in [
            "",
            "null",
            "[]",
            "[0]",
            "[91,1]",
            "[0,-181]",
            "[0,0,0]",
            "[0,1e400]",
            "[0,0][1,2]",
            r#"["private",0]"#,
            r#"{"private":1}"#,
        ] {
            let err = Sky::Local.observer(input.as_bytes()).unwrap_err();
            assert!(!format!("{err:#}").contains("private"));
        }
        for bytes in [128, 129] {
            let input = format!("{:<bytes$}", "[0,0]");
            assert_eq!(Sky::Local.observer(input.as_bytes()).is_ok(), bytes == 128);
        }
    }
}
