import { random, hash, sun, hill, mix, ease } from './weather.mjs'

function lastBird(at, seed) {
  const choose = random(seed, 1412)
  const silence = choose(9.62, 13.67)
  return {
    at,
    seed,
    wait: choose(11.8, 14.11),
    approach: choose(14.43, 17.36),
    depart: true,
    arrive: false,
    last: {
      silence,
      release: silence - 0.67,
      interest: choose(-0.067, 0.067),
      second: choose(4.67, 6.13),
    },
  }
}

function alone(at, gap, seed, sky) {
  if (gap < 203 || sky.night > 0.87 || sky.squall > 0.48) return
  const chance = 0.092 + 0.186 * sky.clearing
  if (random(seed, 441)() > chance) return
  return lastBird(at, hash(seed, 407))
}

function tide(t, watch) {
  const {
    at,
    seed,
    last: { silence, second },
  } = watch
  const q = t - at
  const bands = []
  const r = random(seed, 650)
  function cloud(key, start, number, duration, depth, speed, volume, direction = 1) {
    const u = q - start
    const end = duration + (1.31 * depth + 156) / speed
    if (u * direction < -4 || u * direction > end) return
    const g = random(seed, 1556 + key)
    bands.push({
      number: Math.floor(number),
      uBand: [u, depth, speed, direction],
      uShape: [7, g(0, sun), duration, volume],
      uWind: [g(0.13, 0.21), 0, g(), 1],
      uFlow: [g(-0.9, 0.9), g(0.19, 0.58), g(0, sun), 0],
      uSeed: [g(1, 100), g(3, 86), g(0, sun), g(0.95, 1.13)],
    })
  }
  cloud(0, -16.8, r(5160, 9160), r(11.4, 16.7), r(411, 542), r(14.12, 16.97), 0.81, -1)
  cloud(1, -13.3, r(4, 11), r(3.3, 6.5), r(355, 398), r(11.63, 13.26), 0.24, -1)
  cloud(2, silence, 1, 0, 357, r(10.82, 12.65), 0.08)
  cloud(3, silence + second, 1, 0, 343, r(12.61, 14.12), 0.12)
  cloud(4, silence + second + 3.1, r(4.8, 9.4), 3.7, 376, r(12.81, 15.42), 0.22)
  cloud(5, silence + second + 6.41, r(19, 34), 5.6, 399, r(13.8, 15.77), 0.39)
  cloud(6, silence + second + 9.34, r(612, 1449), 8.6, 438, r(13.27, 17.62), 0.68)
  cloud(
    7,
    silence + second + 14.61,
    r(7910, 15134),
    r(11.37, 16.76),
    r(472, 568),
    r(13.73, 16.93),
    1
  )
  return bands
}

function watchWater(t, watch, frame) {
  const {
    at,
    last: { silence, interest },
  } = watch
  const q = t - at
  const hold = hill(q, -54, -27, 57, 91)
  if (!hold) return frame
  const follow = ease(silence + 3.8, silence + 42.6, q)
  const near = hill(q, -24, -12, 1.3, 11)
  const wait = hill(q, 0.29, silence + 2.49, silence + 13.8, silence + 35)
  const x = mix(-0.142 + interest, -0.023, near) - 0.107 * wait + 0.419 * follow
  const y = 0.494 - 0.034 * near + 0.068 * wait - 0.107 * follow
  const zoom = 1.155 + 0.153 * near + 0.487 * wait + 0.117 * follow
  return {
    x: mix(frame.x, x, hold),
    y: mix(frame.y, y, hold),
    zoom: mix(frame.zoom, zoom, hold),
    travel: frame.travel.map((v) => mix(v, 0, hold)),
  }
}
export { lastBird, alone, tide, watchWater }
