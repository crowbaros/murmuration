//! Let the birds carry the reveal. Ease the two changes in illumination
//! before dividing the shot among panels or applying the SDR highlight limit.
use crate::world::Scene;

pub fn apply(scene: &mut Scene) {
    let sky = &mut scene.common;
    let eclipse = sky["uOrbit"][2].as_f64().unwrap();
    if eclipse > 0. {
        // Most of the shade follows the slow gathering of the spiral instead
        // of arriving all at once as the flock closes over the disc. Keep the
        // deepest shade at totality. The Moon retains its size and position.
        let shadow = sky["uOrbit"][3].as_f64().unwrap();
        let shade = 0.8 * eclipse + 0.2 * shadow;
        sky["uOrbit"][3] = shade.into();
        // weather.mjs has already applied the shadow once to the shafts.
        let rays = sky["uBeam"][2].as_f64().unwrap() / (1. - 0.72 * shadow);
        sky["uBeam"][2] = (rays * (1. - 0.72 * shade)).into();
    }

    let night = sky["uLight"][1].as_f64().unwrap();
    let shaft = &mut sky["uShaft"];
    let opening = shaft[0].as_f64().unwrap();
    let light = shaft[1].as_f64().unwrap();
    if night < 0.89 && (opening > 0. || light > 0.) {
        // Match the twilight blend in currents.mjs. At night this is already
        // scattered light and a few moonlit glints. Leave them alone.
        let x = ((night - 0.32) / (0.89 - 0.32)).clamp(0., 1.);
        let day = 1. - x * x * x * (10. + x * (6. * x - 15.));
        // Take the full interval on each side of the crossing to change
        // the shade, without holding it at full strength for several seconds.
        let time = shaft[2].as_f64().unwrap();
        let width = if time < 0. { 10. } else { 12.1 };
        let z = (time.abs() / width).min(1.);
        let shade = 1. - z * z * (3. - 2. * z);
        shaft[0] = (opening + day * (shade - opening)).into();
        shaft[1] = ((1. - 0.5 * day) * light).into();
        for bird in &mut scene.cast {
            let passing = &mut bird["uPassing"];
            if passing[0] == 1 {
                let rim = passing[2].as_f64().unwrap();
                passing[2] = (rim * (1. - 0.5 * day * opening)).into();
            }
        }
    }
}

#[cfg(test)]
mod tests;
