import { mix, sun, hash, random, ease, hill, fract } from './weather.mjs'

function channel(at, seed) {
  const draw = random(seed, 3661)
  return {
    at,
    seed,
    side: draw() < 0.5 ? -1 : 1,
    stride: draw(0.93, 1.113),
    height: draw(0.446, 0.713),
    pace: draw(0.746, 1.17),
    bend: draw(-0.071, 0.044),
    swell: draw(0, sun),
  }
}

function inletVisit(i, at, gap, seed, sky) {
  if (gap < 183) return
  const r = random(seed, 8140)
  const draw = r()
  if (draw > 0.271 + 0.263 * sky.squall + 0.175 * sky.clearing) return
  for (const j of [i - 1, i + 1]) {
    if (random(hash(j, 67), 8140)() < draw) return
  }
  return channel(at + gap * r(0.484, 0.523), hash(seed, 911))
}

function coveAt(events, t, cue, lock) {
  if (lock) return cue?.cove ? { ...cue.cove, time: 0, fixed: true } : null
  for (const event of events) {
    const c = event.cove
    if (
      !c ||
      (cue && !event.cue && Math.abs(c.at - (cue.cove?.at ?? cue.at)) < (cue.cove ? 162 : 131))
    )
      continue
    const time = (t - c.at) / c.stride
    if (Math.abs(time) < 72) return { ...c, time, fixed: false }
  }
  return null
}

function atWater(c, frame, ratio) {
  const { time: q, side, height, pace, bend } = c
  const narrow = 1 - ease(0.86, 1.77, ratio)
  const pair = hill(ratio, 2.63, 3.12, 4.17, 4.9)
  const aim = -0.061 * side
  const retreat = 3.77 * (1 - ease(0.53, 1.03, ratio))
  if (c.fixed)
    return {
      ...frame,
      x: mix(frame.x, aim, narrow),
      travel: [pair * side * 0.546, -retreat, height - 5.3, 0],
    }
  const track = hill(q, -72, -44, 44, 72)
  const low = hill(q, -43, -5, 5, 43)
  const reach = hill(q, -31, -1, 8, 36)
  const slide = 2 * ease(-39, 36, q) - 1
  const bow = Math.tanh(q / 17.24)
  const lift = Math.exp(mix(Math.log(6.25), Math.log(height), low))
  const east = side * (0.826 * slide + 0.279 * bow) * pace * (1 - 0.89 * narrow)
  const north = (2.17 * slide - 0.146 + 0.586 * bow) * (1 - 0.91 * narrow) - retreat
  const x = -0.031 + 0.53 * bend + side * (0.113 * slide - 0.183 * bow)
  const y = 0.533 + 0.227 * low + 0.018 * reach - 0.029 * slide
  const zoom = 1.113 + 0.68 * low + 0.083 * reach - 0.163 * bow
  const travel = [east, north, lift - 5.3, 0]
  return {
    x: mix(frame.x, mix(mix(x, aim, narrow), 0.136 * side, pair), track),
    y: mix(frame.y, y, track),
    zoom: mix(frame.zoom, 1 + (zoom - 1) * ease(0.5, 1.482, ratio), track),
    travel: travel.map((v, i) => mix(frame.travel[i], v, track)),
  }
}

function shoals(c, t) {
  if (!c || Math.abs(c.time) >= 44) return [0, 0, 0, 0]
  return [
    hill(c.time, -44, -32, 32, 44),
    c.swell + sun * fract(t / 711.5),
    c.side,
    0.024 * Math.sin(t * 0.0143 + c.swell) + 0.032 * Math.sin(t * 0.02171),
  ]
}

function skimmers(c, t) {
  const { seed, side, at } = c
  const plans = []
  const r = random(seed, 346)
  const drift = r(-0.71, 0.97)
  const count = Math.floor(r(1.64, 4.38))
  const speed = r(9.17, 10.63)
  const late = r(2.95, 5.98)
  const across = r() < 0.48 ? -1 : 1
  const base = at - 7.46 + drift
  for (let i = 0; i < count - 1; i++) {
    const v = random(seed, 1861 + i)
    const q = t - base - 1.418 * i - v(-0.19, 0.19)
    if (q < -10.5 || q >= 16) continue
    const phase = v(0, sun)
    const air = speed + 0.85
    const reach = 39.21 + 6.38 * i
    const skim = v(0.711, 1.51)
    const turn = v(0.8, 1.31)
    const climb = v(3.8, 15.4)
    function path(u) {
      const x = (u * air + 0.76 * Math.cos(0.72 * u + phase)) * across
      const bend = 1.72 * Math.cos(0.637 * u + phase)
      const y =
        reach + bend + 5.8 * Math.sin(0.312 * u + i * 0.42) + 3.39 * Math.sin(0.283 * u + phase)
      const z =
        skim +
        0.14 * Math.sin(1.46 * u + phase) +
        (1 - ease(-6.83, -0.32, u)) * 8.64 +
        climb * ease(0.18 * turn, 4.77 + turn, u)
      return [x, y, z]
    }
    const glide = hill(q, -1.71, -0.967, 0.172, 0.674)
    const burst = 0.752 + 0.166 * Math.cos(2.39 * q + phase)
    plans.push({
      path,
      q,
      span: v(0.468, 0.537),
      phase,
      tempo: v(0.87, 1.07),
      power: mix(burst, 0.18, glide),
      witness: false,
      opacity: hill(q, -10.5, -8.35, 12.73, 16),
    })
  }
  const g = random(seed, 673 + count - 1)
  const q = t - (base + 1.987 * (count - 1) + late + g(-0.19, 0.19))
  if (q < 0 || q > 27.2) return plans
  const phase = g(0, sun)
  const tempo = g(0.91, 1.035)
  const dx = g(-0.061, 0.061)
  const peel = g(0.126, 0.239)
  const impulse = g(0, sun)
  const speedY = speed + g(-0.19, 0.19)
  const bank = g(-0.139, 0.193)
  function path(u) {
    const y = u * speedY
    const run = y - 16.27
    const square = (run * run) / (1 + (run / 16.3) ** 2)
    const settle = Math.sqrt(1 + (run / 10) ** 2) - 1
    const leanOut = ease(22, 48, y)
    const climb = ease(24, 67, y)
    const approach = 1 - ease(2, 13, y)
    const turn = ease(15, 62, y)
    const x =
      side * (-0.694 + 0.0268 * square + 0.764 * approach) +
      dx +
      leanOut * (bank * (y - 32) + 2.76 * Math.sin(0.584 * u + phase)) +
      2.84 * turn * Math.sin(0.718 * u + impulse)
    const above = 0.519 + 0.772 * settle + 0.965 * approach
    const z =
      above +
      climb * ((y - 49) * peel + 3.61 + 1.38 * Math.sin(u * 0.68 + phase)) +
      0.031 * Math.cos(1.987 * u + phase)
    return [x, y, z]
  }
  const slide = hill(q, 0.12, 0.614, 1.922, 2.41)
  const rise = hill(q, 1.76, 2.36, 4.676, 6.74)
  const effort = 0.418 + 0.284 * Math.sin(q * 1.32 + phase) + 0.29 * Math.cos(0.89 * q + impulse)
  const power = mix(mix(Math.max(0.05, effort), 0.924, rise), 0.058, slide)
  plans.push({
    path,
    q,
    phase,
    span: 0.551,
    power,
    tempo,
    witness: true,
    opacity: 1 - ease(16.45, 27.2, q),
  })
  return plans
}

export { skimmers, channel, inletVisit, coveAt, atWater, shoals }
