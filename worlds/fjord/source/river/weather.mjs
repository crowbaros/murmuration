const sun = Math.PI * 2
const moonRadius = 0.043
const mix = (a, b, f) => (f === 1 ? b : a + (b - a) * f)
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const fract = (x) => x - Math.floor(x)
const ease = (a, b, value) => {
  const x = clamp((value - a) / (b - a))
  return x * x * x * (10 + x * (6 * x - 15))
}
const hill = (x, a, b, c, d) => ease(a, b, x) * (1 - ease(c, d, x))

function hash(word, key) {
  let z = word ^ Math.imul(key, 0x9e3779b9)
  z = Math.imul(z ^ (z >>> 16), 0x7feb352d)
  z = Math.imul(z ^ (z >>> 15), 0x846ca68b)
  return (z ^ (z >>> 16)) >>> 0
}

function random(seed, key) {
  let i = 0
  const root = hash(seed, key)
  return (a = 0, b = 1) => mix(a, b, hash(root, ++i) / 4294967296)
}

function weatherLine(t, period, key) {
  const p = t / period
  const i = Math.floor(p)
  return mix(hash(i, key), hash(i + 1, key), ease(0, 1, p - i)) / 4294967296
}

function rain(t) {
  const local = weatherLine(t, 346.91, 447)
  return ease(0.42, 0.896, 0.55 * weatherLine(t, 521.6, 109) + 0.45 * local)
}

function gustLine(t) {
  return weatherLine(t, 137.3, 51)
}

// A short line of rising air travels across the reach. The first three
// coefficients give signed distance in widths at any point in inlet metres.
// The last fades the gust out before the next one or a change of direction.
function gustFront(t, wind) {
  const interval = 79.7
  const slot = Math.floor(t / interval)
  const age = t - slot * interval
  const draw = random(slot, 614)
  const arrival = draw(0.345, 0.655) * interval
  const distance = (age - arrival) * draw(5.1, 8.9)
  const slope = draw(-0.17, 0.19)
  const width = draw(24, 47)
  const life = hill(age, 0, 12, interval - 12, interval)
  const strength = draw(0.46, 1) * life * ease(0, 0.21, Math.abs(wind))
  return [Math.sign(wind) / width, slope / width, -distance / width, strength]
}

function weatherAt(t, front, calendar) {
  const slow = weatherLine(t, 1609.37, 379)
  // A partial transit softens the direct light. Only near totality does
  // the diffuse sky darken appreciably, even with the Sun out of frame.
  const covered = calendar ? calendar.covered * ease(-0.25, 1, calendar.solar.altitude) : 0
  const night = calendar
    ? 1 - ease(-12, 3, calendar.solar.altitude) * (1 - 0.9 * covered ** 10)
    : ease(0.22, 0.87, 0.78 * slow + 0.22 * weatherLine(t, 675.3, 8))
  const squall = front?.rain ?? rain(t)
  const runoff =
    front?.wetness ??
    0.36 * rain(t - 72) + 0.32 * rain(t - 211) + 0.21 * rain(t - 362) + 0.11 * rain(t - 586)
  const clearing = ease(0, 0.61, runoff - squall) * (1 - night)
  const wind = front
    ? front.wind * Math.cos(front.heading)
    : 0.73 * (2 * weatherLine(t, 518.68, 760) - 1) + 0.27 * (2 * weatherLine(t, 157.34, 272) - 1)
  const warmth =
    (1 - night) *
    (1 - 0.85 * squall) *
    (calendar
      ? 1 - 0.92 * ease(2, 19, calendar.solar.altitude)
      : 0.39 + 0.61 * weatherLine(t, 312.76, 81))
  const fog = front
    ? 0.14 + 1.14 * front.fog + 0.43 * squall + 0.16 * clearing
    : 0.19 + 0.87 * weatherLine(t, 279.7, 11) + 0.57 * squall + 0.36 * clearing
  const gust = front
    ? 0.12 + 0.67 * front.wind + 0.23 * gustLine(t) + 0.08 * squall
    : 0.22 + 0.64 * gustLine(t) + 0.24 * squall
  const layers = weatherLine(t, 218.2, 534)
  const cover = front?.cover ?? clamp(0.118 + 0.69 * layers + 0.45 * squall - 0.268 * clearing)
  const opening = ease(0.217, 0.855, weatherLine(t, 426.2, 907))
  const moon = ease(0.11, 0.83, night) * (1 - 0.91 * squall)
  const sun = (1 - night) * (1 - 0.931 * squall)
  const dew = front ? clamp(1.4 * front.fog) : weatherLine(t, 195.17, 356)
  const seaFog = ease(0.42, 0.902, 0.62 * dew + 0.21 * squall + 0.31 * runoff + 0.156 * (1 - gust))
  return {
    night,
    squall,
    warmth,
    fog,
    gust,
    moon: calendar
      ? moon *
        visible(calendar.lunar) *
        ease(0.003, 0.13, calendar.fraction) *
        (0.35 + 0.65 * Math.sqrt(calendar.fraction))
      : moon,
    x: calendar?.lunar.x ?? 0.28 + 0.19 * Math.sin(t * 0.000837) + 0.04 * Math.cos(t * 0.00109),
    y:
      calendar?.lunar.y ??
      0.179 + 0.075 * Math.sin(t * 0.000819 + 1.2) - 0.031 * Math.cos(t * 0.00042),
    runoff,
    clearing,
    wind,
    cover,
    sun:
      sun *
      (calendar
        ? visible(calendar.solar) * (1 - 0.84 * cover) * (1 - covered)
        : clamp(opening + 0.36 * clearing)),
    sunX: calendar?.solar.x ?? -0.142 + 0.119 * (weatherLine(t, 863.1, 177) - 0.5) + 0.062 * wind,
    sunY: calendar?.solar.y ?? 0.443 + 0.193 * weatherLine(t, 618.81, 59),
    seaFog,
  }
}

// Fade the direct glint as the source sets or moves behind the camera.
// Diffuse twilight is still present on the opposite side of the inlet.
function visible(source) {
  return ease(-0.25, 1, source.altitude) * ease(0.32, 0.68, source.ahead)
}

function illumination(t, reduced, dim, weather, eclipse, umbra, calendar) {
  const { warmth, night, squall, fog, gust, moon, x, y, runoff, clearing, wind } = weather
  const time = t + 12.3 * Math.sin(t / 74.36) - 5.47 * Math.cos(t / 41.98)
  const low = t + 4.4 * Math.cos(0.026 * t) + 13.82 * Math.sin(0.0128 * t)
  const moonlight = ease(0.38, 0.892, night)
  const window = weatherLine(t, 572.1, 374)
  const side = mix(-0.598, 0.371, window)
  const angle = mix(side, weather.sunX / 2.85, 0.718 * weather.sun)
  const depth = mix(
    0.148 + 0.082 * weatherLine(t, 321.4, 917),
    (0.786 - weather.sunY) / 2.85,
    weather.sun
  )
  const moisture = 0.232 + 0.44 * weather.seaFog + 0.328 * clamp(fog)
  const seams = ease(0.18, 0.786, weatherLine(t, 337.89, 965))
  const glow = clamp(0.196 + warmth * 0.39 + weather.sun * 0.381 + 0.77 * clearing)
  const shafts = (0.166 + 0.834 * seams) * (0.347 + 0.653 * moisture) * glow
  const amber = 0.756 * weatherLine(t, 817.83, 683) + 0.244 * weatherLine(t, 189.2, 990)
  const rays = mix(
    (0.21 + 0.517 * warmth + 0.327 * weather.sun) * (1 - 0.824 * squall),
    0.39 * moon,
    moonlight
  )
  return {
    uAnvil: [
      fract(-low / 1887),
      fract(time / 14311),
      fract(time / 6716),
      calendar?.sidereal ?? fract(t / 93461.317),
    ],
    uScatter: [shafts, amber, moisture, weatherLine(t, 231.36, 554)],
    uBeam: [
      mix(angle, x / 2.85, moonlight),
      mix(depth, (0.786 - y) / 2.85, moonlight),
      rays * (1 - 0.72 * umbra),
      moonlight,
    ],
    uSun: [weather.sunX, weather.sunY, weather.sun, weather.cover],
    uBank: [
      weather.seaFog,
      weatherLine(t, 183.51, 719),
      weatherLine(t, 757.43, 813),
      weatherLine(t, 253.42, 919),
    ],
    uFront: [fract(-time / 787), fract(low / 1903), fract(low / 534), fract(time / 421.3)],
    uCoast: [runoff, clearing, wind, weatherLine(t, 213.08, 664)],
    uLight: [warmth, night, squall, Math.min(fog, 1.45)],
    uMoon: [x, y, Math.max(moon, eclipse), calendar?.radius ?? moonRadius + 0.031 * eclipse],
    ...(calendar && {
      uLunarLight: [
        ...calendar.light,
        visible(calendar.lunar) *
          ease(0.018, 0.25, calendar.fraction) *
          (1 - ease(0.28, 0.86, night)) *
          (1 - ease(0.13, 0.68, squall)) *
          (1 - ease(0.19, 0.86, weather.cover)),
      ],
      uPole: [...calendar.pole, ease(2, 19, calendar.solar.altitude)],
      uSolarDisc: [
        calendar.solarRadius,
        ...calendar.offset,
        visible(calendar.solar) *
          (1 - ease(0.18, 0.72, squall)) *
          (1 - 0.89 * ease(0.15, 1, weather.cover)),
      ],
    }),
    uOrbit: [
      mix(0.997 * Math.sin(t * 0.000173 - 0.27), -0.207, eclipse),
      calendar?.angle ?? 0.23 + 0.171 * Math.sin(t * 0.000344),
      eclipse,
      umbra,
    ],
    uAir: [fract(time / 4907), fract(time / 2383), fract(time / 1463), gust],
    uGustFront: gustFront(t, wind),
    uTorrent: [fract(t / 7.367), fract(t / 19.497), fract(t / 10.911), fract(t / 31.381)],
    uVeil: [fract(-low / 497), fract(low / 823), fract(low / 361), fract(low / 1111)],
    uDrift: [
      0.062 * Math.sin(t / 462.41) - 0.039 * Math.cos(t / 208),
      0.018 * Math.cos(t / 212.9),
      0.38 + 0.43 * weatherLine(t, 371, 218),
      fract(t / 4.97),
    ],
    uLightSwell: [
      fract((low * 0.0061) / 48),
      fract((-low * 0.029) / 48),
      fract((-low * 0.00476) / 24),
      fract((-low * 0.013) / 24),
    ],
    uShortSwell: [
      fract((low * 0.0047) / 9),
      fract((-low * 0.0089) / 9),
      fract(low / 44.37),
      fract(low / 57.1),
    ],
    uDrizzle: [
      fract(t / 3.31),
      Math.floor(t / 3.31) % 4096,
      fract(t / 2.71),
      Math.floor(t / 2.71) % 4096,
    ],
    uComfort: [dim ? 0.61 : 1, reduced ? 0.5 : 1, fract(t / 101.3), fract(t / 1137)],
  }
}

function suspended(t) {
  const a = Math.abs(t)
  if (a <= 1.52) return 0
  if (a >= 5.71) return t - Math.sign(t) * 3.615 * (1 - ease(5.71, 30, a))
  const k = (a - 1.52) / 4.19
  return Math.sign(t) * 4.19 * k * k * k * (1 - 0.5 * k)
}

export {
  sun,
  moonRadius,
  mix,
  clamp,
  fract,
  ease,
  hill,
  hash,
  random,
  weatherLine,
  gustLine,
  gustFront,
  weatherAt,
  illumination,
  suspended,
}
