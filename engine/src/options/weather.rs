use anyhow::{Result, ensure};
use clap::ValueEnum;

/// A shareable weather choice. Changing samples the original time-varying
/// inlet at each instant, including intervening steering ticks.
#[derive(Clone, Copy, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "lowercase", try_from = "String")]
pub enum Weather {
    Changing,
    Cycle,
    #[serde(untagged)]
    Steady(crate::season::Front),
}

impl Weather {
    pub fn check_cycle(weather: Option<Self>, minute: Option<u16>) -> Result<()> {
        ensure!(
            matches!(weather, Some(Self::Cycle)) == minute.is_some()
                && minute.is_none_or(|v| u64::from(v) <= fjord::weather::CATCH_UP_TICKS),
            "use --weather cycle with --weather-minute from 0 to 720"
        );
        Ok(())
    }
}

impl TryFrom<String> for Weather {
    type Error = String;

    fn try_from(value: String) -> Result<Self, Self::Error> {
        Self::from_str(&value, false)
    }
}

impl ValueEnum for Weather {
    fn value_variants<'a>() -> &'a [Self] {
        use crate::season::Front::*;
        &[
            Self::Steady(Fair),
            Self::Steady(Mist),
            Self::Steady(Rain),
            Self::Steady(Clearing),
            Self::Changing,
            Self::Cycle,
        ]
    }

    fn to_possible_value(&self) -> Option<clap::builder::PossibleValue> {
        match self {
            Self::Steady(front) => front.to_possible_value(),
            Self::Cycle => Some(
                clap::builder::PossibleValue::new("cycle")
                    .help("Return to the seeded weather at --weather-minute"),
            ),
            Self::Changing => Some(
                clap::builder::PossibleValue::new("changing")
                    .help("Follow the inlet clock without a saved checkpoint"),
            ),
        }
    }
}
