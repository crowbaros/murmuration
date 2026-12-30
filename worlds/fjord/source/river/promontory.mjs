import { mix, ease, hill, hash, random, weatherAt, sun } from './weather.mjs'
import { viewfinder } from './framing.mjs'
import { fallsAt } from './falls.mjs'
import { crossingAt } from './divide.mjs'
import { crosswindAt } from './crosswind.mjs'
import { gatheringAt } from './gathering.mjs'

const { sin, cos, abs, tanh, sqrt } = Math
const openings = new Map()
function opportunity(i, sequence, when) {
  if (openings.has(i)) return openings.get(i)
  if (openings.size > 48) openings.clear()
  openings.set(i, null)
  const [first] = sequence(i)
  if (first.watch || first.grove || first.cove || first.narrows || crosswindAt(i, sequence, when))
    return null
  const margin = (event, index) => {
    if (event.motif === 'eclipse') return 52
    if (event.motif === 'leviathan' || event.motif === 'awakening') return 42
    if (event.motif !== 'free') return 31
    return gatheringAt(index, sequence, when) ? 50 : 9
  }
  const [next] = sequence(i + 1)
  const at = Math.max(
    first.at + margin(first, i),
    (first.visitor ?? first.at) + (first.glide ? 24 : 19)
  )
  const end = Math.min(
    next.at - margin(next, i + 1),
    next.visitor == null ? next.at - 28 : next.visitor - 35
  )
  if (end - at < 98) return null
  for (let j = i - 3; j <= i; j++) {
    for (const path of [fallsAt(j, sequence, when), crossingAt(j, sequence, when)]) {
      if (path && path.at < end && path.at + path.duration > at) return null
    }
  }
  const climate = weatherAt((at + end) * 0.5)
  const r = random(i, 9537)
  const clarity = 1 - Math.max(climate.seaFog, climate.squall, 0.37 * climate.night)
  if (r() > 0.7 + 0.225 * clarity + 0.192 * abs(climate.wind)) return null
  const seed = hash(i, 26471)
  const site = lookout(at, seed, end - at, climate)
  site.priority = hash(i, 3983)
  openings.set(i, site)
  return site
}

function lookout(at, seed, duration, sky) {
  const r = random(seed, 7250)
  const side = r() < 0.48 ? -1 : 1
  const clear = 1 - Math.max(sky.squall, sky.seaFog, 0.71 * sky.night)
  const opening = sky.sun * 0.79 + sky.moon * 0.58
  const weight = {
    horn: r() + clear * (0.17 - 0.52 * sky.wind),
    sound: r() + clear * (0.17 + 0.52 * sky.wind),
    cape: r() + 0.5 * sky.squall,
    snow: r() + 0.25 * clear,
    light: r() + opening * 0.76 - 0.27 * sky.gust,
    moon: sky.moon > 0.46 && sky.night > 0.72 ? r() + 0.51 * sky.moon : -1,
  }
  const choices = Object.keys(weight)
    .filter((k) => weight[k] >= 0)
    .sort((a, b) => weight[b] - weight[a])
  return {
    at,
    seed,
    choices,
    duration,
    side,
    drift: r(-1, 1),
    height: r(-1, 1),
    wind: sky.wind,
    pass: r(0.443, 0.557),
  }
}

const stops = new Map()
function shoreWindow(i, sequence, when) {
  if (stops.has(i)) return stops.get(i)
  if (stops.size > 64) stops.clear()
  const site = opportunity(i, sequence, when)
  if (!site) {
    stops.set(i, null)
    return null
  }
  const free = new Set(site.choices)
  for (let j = i - 5; j <= i + 5; j++) {
    const near = opportunity(j, sequence, when)
    if (!near || near.priority <= site.priority || abs(near.at - site.at) >= 806) continue
    const preferred = shoreWindow(j, sequence, when)
    if (preferred) free.delete(preferred.name)
  }
  const [name] = free
  const { at, seed, duration, side, drift, height, wind, pass } = site
  const result = name
    ? { at, seed, name, duration, side, drift, height, wind, pass, after: sequence(i)[0].motif }
    : null
  stops.set(i, result)
  return result
}

// The coastal flight starts at zero. Without a spectacle to hold the
// camera, the free flight can dip towards the water a full pass earlier.
const moonLead = 18
function moonStart(site, { natural, exclude }) {
  return -moonLead - (natural || exclude?.includes(site.after) ? 24 : 0)
}
function shoreAt(t, k, cue, fixed, sequence, when, options) {
  if (fixed) return null
  for (let j = k - 2; j <= k + 1; j++) {
    const site = shoreWindow(j, sequence, when)
    if (!site || t >= site.at + site.duration) continue
    if (t < site.at + (site.name === 'moon' ? moonStart(site, options) : 0)) continue
    if (cue) {
      const path = cue.falls ?? cue.divide ?? cue.narrows
      const from = path?.at ?? cue.at
      const until = path
        ? from + (path.duration ?? 180 * path.stride)
        : (cue.cove?.at ?? cue.crosswind?.at ?? from)
      if (site.at < until + 133 && site.at + site.duration > from - 138) continue
    }
    return { ...site, time: t - site.at }
  }
  return null
}

const bearings = {
  horn: [-1.746, 0.481, 1.683, -25, -24, 5.79],
  sound: [1.738, 0.586, 1.816, 57, 23, 7.92],
  cape: [-0.773, 0.337, 1.971, -31, 14, 22.36],
  snow: [0.571, 0.366, 2.107, 39, 24, 14.69],
  light: [-0.104, 0.754, 1.916, 37, -27, 1.07],
  moon: [0, 0.282, 1.839, 39, -30, 12.33],
}

function glide(q) {
  const t = Math.min(1, Math.max(0, q))
  const width = 0.217
  const start = (k) => (width * k * k * k * (1 - k * 0.5)) / (1 - width)
  if (t < width) return start(t / width)
  if (t > 1 - width) return 1 - start((1 - t) / width)
  return (t - 0.5 * width) / (1 - width)
}

function coastline(site, frame, ratio, sky) {
  const { time, duration, side, drift, height, name } = site
  const u = time / duration
  const [cx, cy, focus, e, n, rise] = bearings[name]
  const tall = 1 - ease(0.55, 1.74, ratio)
  const reach = name === 'sound' || name === 'horn'
  const edge = reach ? 0.423 : 0.359
  const open = glide(u / edge) * glide((1 - u) / edge)
  const lens = ease(0.074, 1, open)
  const a = 2 * ease(0.047, 0.956, u) - 1
  const slow = a * side
  const above = sin(Math.PI * u)
  const dual = ease(2.52, 3.08, ratio) * (1 - ease(4.2, 4.92, ratio))
  const centre =
    name === 'moon' ? sky.x - 0.236 * dual : cx + drift * (name === 'light' ? 0.046 : 0.093)
  const lead = name === 'cape' ? 0.193 : name === 'light' ? 0.107 : 0.152
  const x = centre + slow * lead * (1 - 0.67 * tall)
  const y =
    (name === 'moon' ? sky.y + 0.088 : cy) +
    height * 0.048 +
    slow * (name === 'light' ? 0.073 : 0.079)
  const zoom = focus + 0.091 * drift + 0.088 * above - 0.173 * tall
  const east = e - (reach ? 12 : 9) * slow + 15 * drift
  const north = n + 10 * a + 9.1 * drift
  const z = rise + (name === 'light' ? 0.81 : 4.6) * height + 3.34 * above
  const travel = [east, north, z, 0].map((v, j) => mix(frame.travel[j], v, open))
  return {
    x: mix(frame.x, x, open),
    y: mix(frame.y, y, open),
    zoom: mix(frame.zoom, zoom, lens),
    travel,
  }
}

function overPoint(site, ratio) {
  const { name, seed, duration, side, wind } = site
  const when = duration * site.pass
  const t = site.time - when
  if (abs(t) >= 38 || name === 'moon') return []
  const r = random(seed, 3348)
  if (r() > 0.747) return []
  const count = Math.floor(r(1.42, 7.94))
  const deep = r()
  const speed = r(9.44, 12.61) + 1.17 * side * wind
  const depth = mix(66, 153, deep)
  const upward = r(-1, 1)
  const start = r(0, sun)
  const lead = r(0.672, 1.191)
  const trailing = r() < 0.55 && count > 2
  const frame = coastline(
    { ...site, time: when },
    { x: 0, y: 0.5, zoom: 1, travel: [0, 0, 0, 0] },
    ratio
  )
  const [cx, cy, , h] = viewfinder(frame, ratio)
  const [east, north, up] = frame.travel
  const slope = cx / 2.85
  const norm = sqrt(1 + slope * slope)
  const baseX = east + slope * depth
  const baseY = north + depth
  const fall = name === 'light'
  const level = 5.3 + up + ((0.786 - cy - 0.043 * h) * depth) / 2.85
  const birds = []
  for (let i = 0; i < count; i++) {
    const bird = random(seed, 3312 + i)
    const phase = bird(0, sun)
    const lane = (i % 2 === 0 ? 1 : -1) * (2.41 + 1.31 * i) + bird(-0.95, 1.04)
    const q =
      t -
      (i - (count - 1) * 0.5) * lead -
      bird(-0.067, 0.067) -
      (i === count - 1 && trailing ? 3.17 : 0)
    const altitude = bird(-1.31, 1.74) + 0.49 * i
    const swing = bird(-0.59, 0.48)
    const climb = bird(1.91, 4.87)
    const power =
      0.08 + 0.846 * ease(-0.22, 0.83, sin(1.97 * q + phase) + 0.49 * cos(0.862 * q + start))
    const glide = hill(q, -5.61 + swing, -2.46 + swing, 0.91 + swing, 3.71 + swing)
    function path(v) {
      const arc = sqrt(v * v + 12) - sqrt(12)
      const forward =
        lane +
        speed * (0.29 * arc + 0.273 * v) +
        6.77 * tanh(0.32 * v) +
        1.1 * sin(0.49 * v + phase)
      const cross =
        side *
        (speed * (0.819 * v + 0.113 * arc) +
          2.1 * sin(0.43 * v + start) +
          0.731 * sin(0.87 * v + phase))
      const dz =
        altitude + (fall ? 2.21 : 4.63) * upward * tanh(v / 4.11) + 0.586 * sin(0.94 * v + phase)
      const rising = climb * tanh((v + 2 * swing) / 2.86) + 0.421 * cos(0.61 * v + start)
      const z = level + dz + rising + 0.37 * arc
      const height = 3.12 + 0.5 * (z - 3.12 + sqrt((z - 3.12) ** 2 + 2))
      return [
        baseX + (cross + forward * slope) / norm,
        baseY + (forward - cross * slope) / norm,
        height,
      ]
    }
    birds.push({
      q,
      path,
      phase,
      power: mix(power, 0.037, glide),
      span: bird(0.478, 0.556),
      tempo: bird(0.911, 1.093),
      opacity: hill(t, -38, -29, 28, 38),
      detail: true,
    })
  }
  return birds
}

export { shoreWindow, shoreAt, overPoint, coastline, moonLead, moonStart }
