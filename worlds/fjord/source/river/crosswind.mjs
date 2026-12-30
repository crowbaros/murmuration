import { clamp, mix, ease, hill, hash, random, sun, weatherAt } from './weather.mjs'
import { crossingAt } from './divide.mjs'

const { sin, cos, tanh, abs, sqrt } = Math
const curves = new Map()
const builders = new Map()
// 12,481 samples over six seconds. Leave room for missed redraws at 30 fps.
const courseWorkPerFrame = 80
const prewarmLead = 64
function crosswind(at, seed) {
  const r = random(seed, 4483)
  const side = r() < 0.37 ? -1 : 1
  const water = weatherAt(at)
  const east = r(11.6, 24.4)
  const depth = r(81, 101)
  const angle = r(-0.081, 0.102)
  const count = Math.floor(r(2, 5.73))
  const upwind = r(1.57, 1.79)
  const lift = r(1.71, 1.955)
  const dip = r(0.096, 0.182)
  const point = r(0, sun)
  const rate = r(0.129, 0.233)
  const crest = r(0.78, 1.3)
  const pace = r(0.943, 1.123)
  const drift = r(-0.72, 0.72)
  return {
    at,
    seed,
    side,
    east,
    depth,
    angle,
    count,
    upwind,
    lift,
    dip,
    point,
    rate,
    crest,
    pace,
    drift,
    wind: water.wind,
    witness: true,
    clearance: 0,
    lean: 0.469,
  }
}

const openings = new Map()
const trips = new Map()
function opportunity(i, sequence, when) {
  if (openings.has(i)) return openings.get(i)
  if (openings.size >= 96) openings.clear()
  openings.set(i, null)
  const [first] = sequence(i)
  if (first.watch || first.grove || first.cove || first.narrows) return null
  const [next] = sequence(i + 1)
  const room = (e, sky) =>
    e.motif === 'eclipse' ? sky : e.motif === 'leviathan' || e.motif === 'awakening' ? 98 : 93
  const start = Math.max(first.at + room(first, 121), (first.visitor ?? first.at) + 90)
  const end = Math.min(next.at - room(next, 119), (next.visitor ?? next.at) - 90)
  if (end <= start) return null
  const seed = hash(i, 6619)
  const r = random(seed, 391)
  const at = r(start, end)
  const sky = weatherAt(at)
  if (sky.squall > 0.74) return null
  for (let j = i - 3; j <= i; j++) {
    const site = crossingAt(j, sequence, when)
    if (site && at + 78 > site.at && at - 78 < site.at + site.duration) return null
  }
  const day = 1 - sky.night
  const draw =
    r() / (0.359 + 0.273 * day + 0.29 * sky.clearing + 0.126 * sky.sun - 0.189 * sky.squall)
  if (draw >= 1) return null
  const candidate = { at, seed, draw }
  openings.set(i, candidate)
  return candidate
}

function crosswindAt(i, sequence, when) {
  if (trips.has(i)) return trips.get(i)
  if (trips.size >= 48) trips.clear()
  trips.set(i, null)
  const proposal = opportunity(i, sequence, when)
  if (!proposal) return null
  const { at, seed, draw } = proposal
  for (let j = i - 4; j <= i + 4; j++) {
    if (i === j) continue
    const other = opportunity(j, sequence, when)
    if (other && abs(at - other.at) < 697 && other.draw < draw) return null
  }
  const site = crosswind(at, seed)
  const r = random(seed, 3907)
  const sky = weatherAt(at)
  const wet = sky.gust < 0.76 && sky.squall < 0.31 && r() < 0.297 + 0.216 * sky.clearing
  if (!wet) {
    site.clearance = r() < 0.55 ? r(0.36, 2.71) : r(7.78, 20.7)
    site.lean = r(0.187, 0.51)
    site.rate = r(0.53, 0.949)
  }
  site.witness = r() < 0.46 + 0.16 * sky.clearing
  trips.set(i, site)
  return site
}

// The director keeps the opening cue after it releases the camera. Use the
// same exclusion window when preparing a course and when taking the shot.
function reservedByCue(site, cue) {
  if (!cue) return false
  const start = cue.falls?.at ?? cue.divide?.at ?? cue.narrows?.at ?? cue.crosswind?.at ?? cue.at
  const end = cue.falls
    ? start + cue.falls.duration
    : cue.divide
      ? start + cue.divide.duration
      : cue.narrows
        ? start + 180 * cue.narrows.stride
        : (cue.cove?.at ?? start)
  return site.at < end + 184 && site.at > start - 188
}

function encounter(t, cue, fixed, k, sequence, when) {
  const take = cue?.crosswind
  if (!fixed) prewarmCrosswind(t, cue, k, sequence, when)
  if (take && (fixed || abs(t - take.at) < 58)) return { ...take, time: t - take.at, fixed }
  if (fixed) return null
  for (let i = k - 1; i <= k + 1; i++) {
    const site = crosswindAt(i, sequence, when)
    if (!site || abs(t - site.at) >= 58) continue
    if (reservedByCue(site, cue)) continue
    return { ...site, time: t - site.at, fixed: false }
  }
  return null
}

function onWater(site, t) {
  if (!site) return t
  const q = site.time
  const slow = hill(q, -34, -5.5, 5.5, 34)
  if (!slow) return t
  const delay = ((1 - site.rate) * q) / (1 + (q / 2.9) ** 4) ** 0.25
  return t - delay * slow
}

function focusWater(site, travel) {
  if (!site || abs(site.time) > 18) return [0, 0, 0]
  const [, depth, altitude] = line(site)(site.time)
  return [depth - travel[1], hill(site.time, -18, -5, 5, 18), 1 - ease(0.416, 0.796, altitude)]
}

const skimmingHeight = (side) => (side > 0 ? 0.39628 : 0.44189)

function brush(site) {
  if (!site || site.clearance || site.time < -0.06 || site.time > 2.8)
    return { uBrush: [0, 0, 0, 0], uQuill: [0, 0, 0, 0] }
  const { side, east, depth, angle, time } = site
  const [start, end] = side > 0 ? [-0.0347, 0.083] : [-0.0515, 0.0576]
  return { uBrush: [time, side, east, depth], uQuill: [cos(angle), sin(angle), start, end] }
}

function courseBuilder(site) {
  const { east, depth, angle, upwind, lift, dip, point, crest, pace, side, wind } = site
  function velocity(t) {
    const sweep = t > 0 ? upwind : -lift
    const k = abs(t)
    const reach = ease(1.28, 5.89 * pace, k)
    const slow = ease(7.41, 16, k)
    const lean = site.lean * tanh(-t / 0.416)
    const roll = 0.22 * sin(point + 0.26 * t) + 0.17 * cos(0.132 * t + point * 1.6)
    const yaw = angle + mix(lean, sweep, reach) + slow * roll
    const load = 10.82 + ease(0.57, 4.26, k) * (0.338 * sin(0.841 * t + point) + 0.43 * wind)
    return [side * load * cos(yaw), load * sin(yaw)]
  }
  const hz = 48
  const half = hz * 65
  const samples = new Float64Array((half * 2 + 1) * 4)
  samples[4 * half] = east
  samples[4 * half + 1] = depth
  function climb(t) {
    const k = abs(t)
    const glide = skimmingHeight(side) + 0.569 * (sqrt(t * t + 0.1764) - 0.42)
    const bore =
      0.626 * sin(0.73 * t + point) + 0.56 * cos(0.493 * t + point) + 0.143 * sin(1.32 * t)
    const leave = ease(1.46, 6.43, k)
    const altitude = (0.44 + 0.428 * dip) * k
    const bank = 3.26 * sin(0.219 * t + point * 2.71) + 0.432 * k * sin(0.146 * t + point)
    return (
      glide +
      site.clearance * (0.913 + 0.087 * cos(0.38 * t + point)) +
      leave * (1.91 + bore) +
      ease(4, 23, k) * (altitude * crest + bank)
    )
  }
  return {
    samples,
    velocity,
    climb,
    hz,
    half,
    phase: 'velocity',
    index: -half,
    step: -1,
    path: null,
  }
}

function completeCourse(builder) {
  const { samples, hz, half, climb } = builder
  builder.path = function path(t) {
    const n = clamp(t * hz + half, 0, half * 2 - 0.00001)
    const k = Math.floor(n)
    const f = n - k
    const at = (i) => {
      const j = 4 * k + i
      const join = f * f * (3 - 2 * f)
      return (
        mix(samples[j], samples[j + 4], join) +
        (f * (1 - f) * ((1 - f) * samples[j + 2] - f * samples[j + 6])) / hz
      )
    }
    return [at(0), at(1), climb(t)]
  }
  return builder.path
}

function advanceCourse(builder, budget) {
  const { samples, velocity, hz, half } = builder
  while (budget > 0 && builder.phase !== 'done') {
    if (builder.phase === 'velocity') {
      const [u, v] = velocity(builder.index / hz)
      const j = (half + builder.index) * 4
      samples[j + 2] = u
      samples[j + 3] = v
      builder.index++
      if (builder.index > half) {
        builder.phase = 'integrate'
        builder.index = 1
        builder.step = -1
      }
    } else {
      const i = builder.index
      const step = builder.step
      const j = (half + i * step) * 4
      const last = j - step * 4
      const [u, v] = velocity(((i - 0.5) * step) / hz)
      samples[j] = samples[last] + (step * (samples[last + 2] + 4 * u + samples[j + 2])) / (6 * hz)
      samples[j + 1] =
        samples[last + 1] + (step * (samples[last + 3] + 4 * v + samples[j + 3])) / (6 * hz)
      builder.index++
      if (builder.index > half) {
        if (builder.step < 0) {
          builder.step = 1
          builder.index = 1
        } else {
          builder.phase = 'done'
          completeCourse(builder)
        }
      }
    }
    budget--
  }
  return builder.phase === 'done'
}

function courseKey(site) {
  return site.at + '-' + site.seed + '-' + site.clearance
}

function line(site) {
  // A seek can land inside the pass, before any prewarm work has run.
  prewarmCourse(site, Infinity)
  return curves.get(courseKey(site))
}

function prewarmCourse(site, budget = courseWorkPerFrame) {
  const key = courseKey(site)
  if (curves.has(key)) return true
  let builder = builders.get(key)
  if (!builder) {
    if (curves.size + builders.size >= 12) {
      curves.clear()
      builders.clear()
    }
    builder = courseBuilder(site)
    builders.set(key, builder)
  }
  if (!advanceCourse(builder, budget)) return false
  curves.set(key, builder.path)
  builders.delete(key)
  return true
}

function prewarmCrosswind(t, cue, k, sequence, when) {
  const candidates = []
  if (cue?.crosswind) candidates.push(cue.crosswind)
  for (let i = k - 1; i <= k + 1; i++) {
    const site = crosswindAt(i, sequence, when)
    if (site && !reservedByCue(site, cue)) candidates.push(site)
  }
  let selected = false
  let complete = true
  for (const site of candidates) {
    const distance = site.at - t
    if (distance >= 58 && distance <= prewarmLead) {
      selected = true
      complete = prewarmCourse(site) && complete
    }
  }
  return selected ? complete : false
}

function crossFrame(site, frame, ratio) {
  const { time: q, side, angle, depth, point, drift } = site
  const narrow = 1 - ease(0.61, 1.72, ratio)
  const stack = hill(ratio, 0.72, 0.866, 0.96, 1.124)
  const pair = hill(ratio, 2.59, 3.194, 4.272, 4.97)
  if (site.fixed) {
    const zoom = 2.33 + 0.163 * drift - 0.521 * narrow
    const range = 38.7 + 17 * narrow
    const cx = -0.137 + 0.078 * drift
    const pos = cx - (side * (0.117 + 0.217 * pair - 0.048 * narrow)) / zoom
    return {
      x: cx,
      y: 0.815 + (0.086 * stack) / zoom,
      zoom,
      travel: [site.east - (range * pos) / 2.85, depth - range, -3.94, 0],
    }
  }
  const [x, y, z] = line(site)(q)
  const lead = hill(q, -58, -27, 27, 58)
  const follow = hill(q, -43, -14, 14, 44)
  const skim = hill(q, -14, -3.1, 3.2, 14.3)
  const bank = hill(q, -6, -1.6, 1.9, 7)
  const arc = hill(q, -29, -9, 9, 29)
  const span = 26.7 + 16.46 * narrow + 3.81 * drift
  const north = (depth - span - 25 * tanh((sqrt(1 + q * q) - 1) * 0.346)) * follow
  const chase = 0.063 * side * tanh(q * 0.163)
  const sky = -0.149 + 0.098 * drift
  const shift = sin(point + 0.16 * q) * 0.127 + 0.162 * side * sin(0.106 * q + 0.41)
  const aim = mix(shift, sky + chase + angle * 0.32, follow)
  const range = y - north
  const east = x - (aim * range) / 2.85
  const offset = 70 * tanh((abs(east) - 69) / 70) + 69
  const track = abs(east) < 69 ? east : Math.sign(east) * offset
  const travelX = mix(89 * tanh(east / 89), track, hill(q, -40, -18, 18, 40))
  const travel = [travelX, north, 0, 0]
  const zoom =
    mix(1.38, 2.19 + 0.117 * drift, follow) +
    1.089 * skim +
    0.517 * bank +
    0.27 * hill(q, -31, -21, -15, -7)
  const scale = 1 + (zoom - 1) * (1 - 0.345 * narrow)
  const skew =
    side *
    ((0.067 + 0.241 * pair - 0.108 * tanh(q * 0.327)) * (1 - 0.35 * narrow) +
      0.024 * sin(point + q * 0.364))
  const w = hill(q, -38, -19, 19, 42)
  const cx = mix(shift, aim + skew / scale, w)
  const high = ease(1.17, 7.54, site.clearance)
  const target = mix(0.582, 0.856 - 0.032 * stack - 0.378 * high, hill(q, -23, -0.91, 1.5, 22))
  const wished = z + ((target - 0.786) * range) / 2.85
  const delta = wished - 0.75
  const floor = 0.75 + (delta + sqrt(delta * delta + 12)) * 0.5
  const lookout = mix(8.21 + 1.36 * drift, mix(wished, floor, ease(3.6, 8.3, abs(q))), arc)
  const still = skimmingHeight(side) + ((0.07 - 0.032 * stack) * span) / 2.85 + site.clearance
  const water = still + (0.102 * q * q) / (1 + 0.012 * q * q)
  const lock = (1 - high) * hill(q, -13, -3.4, 3.4, 13)
  const height = mix(lookout, water, (0.81 - 0.097 * ease(0.97, 4.31, abs(q))) * lock)
  travel[2] = height - 5.3
  const house = 0.507 + 0.061 * sin(0.144 * q + point)
  const arcY = 0.856 - 0.032 * stack - 0.135 * (1 - Math.exp((-q * q) / 11.6))
  const aimY = mix(0.786 + ((height - z) * 2.85) / range, arcY, 0.79 * lock)
  const cy = mix(
    house,
    aimY +
      (0.035 - 0.044 * high - 0.008 * ease(1.7, 3.64, abs(q))) * skim +
      (0.106 * stack) / scale,
    w
  )
  return {
    x: mix(frame.x, cx, lead),
    y: mix(frame.y, cy, lead),
    zoom: mix(frame.zoom, scale, lead),
    travel: travel.map((v, k) => mix(frame.travel[k], v, lead)),
  }
}

function chase(site) {
  const { time: q, seed, count, side, witness } = site
  if (abs(q) > 51) return []
  const base = line(site)
  const group = []
  for (let i = 0; i < count; i++) {
    const r = random(seed, 4661 + i)
    const first = i === 0
    const phase = first ? 1.24 : r(0, sun)
    const tempo = first ? 1 : r(0.927, 1.092)
    const span = first ? 0.541 : r(0.497, 0.529)
    const wing = i % 2 ? 1 : -1
    const delay = 0.36 * i + r(-0.045, 0.055)
    const distance = 11.7 * i + r(-0.3, 0.3)
    const tilt = r(0.54, 1.7)
    const lift = r(1.36, 2.48)
    const reach = r(0.638, 1.48)
    function path(t) {
      const [x, y, z] = base(t - delay)
      const far = ease(2, 8, abs(t))
      const flip = 0.75 * sin(0.757 * t + phase) + 0.46 * cos(1.18 * t)
      const lane = wing * tilt * (1.4 + 0.67 * i)
      const wind = cos(0.275 * t + phase) * 3.86 + lane
      const curve = y + distance + far * (0.53 * sin(0.73 * t + phase) + 0.21 * wind)
      const arc = 5.13 * reach * sin(0.337 * t + phase) - 0.41 * wind
      const height = z + lift + 0.17 * i + 0.571 * flip + far * z * tanh(arc / z)
      return [x + side * (flip + far * wind), curve, height]
    }
    const glide = hill(q, -3.16, -1.47, 1.11, 1.89)
    const stroke = 0.451 + 0.364 * sin(q * 1.086 * tempo + phase) + 0.219 * sin(q * 0.68 + phase)
    const effort = clamp(stroke + 0.29 * hill(q, 1.7, 3.23, 6.6, 10.4), 0.034, 0.981)
    const power = mix(effort, first ? 0 : 0.143, glide)
    group.push({
      q,
      path: first ? base : path,
      phase,
      tempo,
      span,
      power,
      witness: first && witness,
      opacity: hill(q, -51, -34, 34, 51),
      detail: true,
    })
  }
  return group
}

export {
  crosswindAt,
  focusWater,
  brush,
  crosswind,
  encounter,
  onWater,
  crossFrame,
  chase,
  prewarmCrosswind,
}
