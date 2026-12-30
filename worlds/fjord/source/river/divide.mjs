import {
  clamp,
  mix,
  ease,
  hill,
  hash,
  random,
  fract,
  weatherAt,
  weatherLine,
  sun,
  moonRadius,
} from './weather.mjs'
import { frameHeight, settle } from './framing.mjs'
import { coastAlong } from './narrows.mjs'

const { sin, cos, tanh } = Math

function divide(at, seed, span) {
  const r = random(seed, 6027)
  const side = r() > 0.5 ? 1 : -1
  const duration = span ?? r(287, 386)
  const deck = r(163, 214)
  const pitch = r(0, sun)
  const altitude = deck + r(157, 207)
  const ridge = r(64, 157)
  const point = r(0.39, 0.626)
  const drift = r(-0.22, 0.213)
  const end = r(-418, -263)
  const lane = r(0.524, 1.062) * Math.min(duration, 441)
  const north = clamp(duration * r(7.42, 9.68), 3038, 3512)
  const path = r()
  const cold = r(0.14, 0.91)
  const turn = r(-0.49, 0.49)
  const surge = r(0.86, 1.147)
  const w = random(seed, 7844)
  const approach = w()
  const catchUp = approach < 0.18 ? null : approach < 0.591 ? w(66, 81) : duration - w(64, 82)
  const heading = w() > 0.257 ? 1 : -1
  const column = random(seed, 311)
  const wheel = column() < 0.714 ? column(122, duration - 120) : null
  return {
    at,
    seed,
    side,
    duration,
    catchUp,
    wheel,
    heading,
    deck,
    pitch,
    altitude,
    ridge,
    point,
    drift,
    end,
    lane,
    north,
    path,
    cold,
    turn,
    surge,
  }
}

const available = (e) => e.visitor == null && !e.watch && !e.grove && !e.cove && !e.narrows
const flying = (e) =>
  available(e) && !['still', 'inversion', 'leviathan', 'awakening'].includes(e.motif)
const proposals = new Map()
const journeys = new Map()
function propose(i, sequence, when) {
  if (proposals.has(i)) return proposals.get(i)
  if (proposals.size >= 96) proposals.clear()
  proposals.set(i, null)
  const [first] = sequence(i)
  if (!available(first)) return null
  const [middle] = sequence(i + 1)
  if (!flying(middle)) return null
  const weather = weatherAt(middle.at)
  if (weather.squall > 0.816) return null
  const seed = hash(i, 5791)
  const r = random(seed, 295)
  const begin = first.at + r(47, 59)
  const extended = flying(sequence(i + 2)[0]) && r() < 0.774
  const end = when(i + (extended ? 3 : 2)) - r(57, 68)
  if (end - begin < 257) return null
  const draw =
    r() -
    0.23 * weather.clearing -
    0.13 * weather.sun -
    0.21 * weather.seaFog +
    0.121 * weather.squall
  const data = { begin, end, draw, seed }
  proposals.set(i, data)
  return data
}

function crossingAt(i, sequence, when) {
  if (journeys.has(i)) return journeys.get(i)
  if (journeys.size >= 48) journeys.clear()
  journeys.set(i, null)
  const route = propose(i, sequence, when)
  if (!route) return null
  for (let j = i - 7; j <= i + 7; j++) {
    if (i === j || Math.abs(when(i) - when(j)) > 1298) continue
    const nearby = propose(j, sequence, when)
    if (nearby && nearby.draw < route.draw) return null
  }
  const site = divide(route.begin, route.seed, route.end - route.begin)
  for (let j = i + 1; when(j) < route.end; j++) {
    const [event] = sequence(j)
    if (event.motif === 'free') continue
    const time = event.at - site.at
    if (site.catchUp != null && Math.abs(time - site.catchUp) < 56) site.catchUp = null
    if (site.wheel != null && Math.abs(time - site.wheel) < 61) site.wheel = null
  }
  journeys.set(i, site)
  return site
}

function divideAt(t, k, cue, fixed, sequence, when) {
  const site = cue?.divide
  if (fixed) return site ? { ...site, time: t - site.at, fixed: true } : null
  if (site && t >= site.at && t < site.at + site.duration)
    return { ...site, time: t - site.at, fixed: false }
  for (let i = k - 4; i <= k + 1; i++) {
    const path = crossingAt(i, sequence, when)
    if (!path || t < path.at || t >= path.at + path.duration) continue
    if (cue) {
      const from = cue.falls?.at ?? site?.at ?? cue.narrows?.at ?? cue.at
      const until = cue.falls
        ? from + cue.falls.duration + 98
        : cue.crosswind
          ? cue.crosswind.at + 93
          : site
            ? site.at + site.duration + 98
            : cue.narrows
              ? from + 255
              : cue.cove
                ? cue.cove.at + 95
                : cue.at + (cue.watch?.last ? 119 : 88)
      if (path.at < until && path.at + path.duration > from - 92) continue
    }
    return { ...path, time: t - path.at, fixed: false }
  }
  return null
}

function overRidge(site, time, flock = false) {
  const s = site.catchUp == null ? 0 : time - site.catchUp
  const parallel =
    site.catchUp == null
      ? 0
      : 6.7 * (tanh(s / (flock ? 14.7 : 6.7)) + 1 - 2 * ease(0, site.duration, time))
  const q = time - 0.769 * parallel
  const {
    duration: d,
    altitude,
    side,
    ridge,
    pitch,
    deck,
    lane,
    end,
    north,
    point,
    turn,
    path,
  } = site
  const p = q / d
  const peak = clamp(d * point, 128, d - 128)
  const y = north * p + 47 * Math.sin(2.27 * Math.PI * p + pitch) * hill(p, 0, 0.27, 0.729, 1)
  const arm = side * lane
  const bend = path < 0.367 ? -1 : 1
  const start = arm * bend * ease(0, 0.387, p)
  const x =
    mix(start, end, ease(0.322, 0.836, p)) +
    (33 + 49 * turn) * Math.sin(8.14 * p + pitch) * hill(p, 0.08, 0.32, 0.743, 0.896)
  const z = coastAlong(
    [
      [0, 5.3, 0],
      [22, 48 + turn * 4.1, 3.94],
      [53, deck - 8, 4.48 + turn],
      [85, altitude - 44, 3.34],
      [peak, altitude + ridge, 0],
      [d - 86, altitude - 39, -3.56],
      [d - 52, deck - 17, -4.78],
      [d - 22, 47 - turn * 3.16, -3.42],
      [d, 5.3, 0],
    ],
    q
  )
  const bank = hill(p, 0.31, 0.447, 0.633, 0.759)
  const turnIn =
    site.catchUp == null || flock
      ? 0
      : (5.67 * Math.exp(-((s / 1.173) ** 2)) + 2.73 * tanh(0.66 * s)) * hill(s, -11, -5.2, 5.3, 11)
  return [
    x + site.heading * 8.89 * parallel,
    y + turnIn,
    z + bank * (16 * Math.cos(pitch + q * 0.071) - ridge * 0.214),
  ]
}

function highStation(site) {
  const { deck, side, turn, drift } = site
  return [side * 113 + 164 * drift, 642 + 111 * turn, deck + 93 + 47 * turn]
}

function highCountry(site, room = 0) {
  if (!site) return 0
  if (site.fixed) return 1
  const d = site.duration
  return room
    ? hill(site.time, 49, 49 + room, d - 51 - room, d - 51)
    : hill(site.time, 34, 49, d - 51, d - 35)
}

function thermalAt(site, t, sky) {
  if (!site) return { uSummit: [0, 0, 0, 0], uMountain: [0, 0, 0, 0], uThermal: [0, 0, 0, 0] }
  const { time: q, duration: d, cold, deck, drift, surge, turn, fixed } = site
  const [x, y, z] = fixed ? highStation(site) : overRidge(site, q)
  const opening = fixed ? 1 : hill(q, 8, 35, d - 36, d - 7)
  const altitude = highCountry(site)
  const bell = fixed ? 1 : hill(q, 27, 45, d - 45, d - 28)
  const floor = mix(deck - 97, 41, bell)
  const wet = clamp(0.147 + 0.364 * sky.cover + 0.293 * sky.seaFog + 0.298 * sky.fog)
  const light = clamp(0.436 + drift + 0.121 * turn + 0.326 * weatherLine(t, 476, 4681))
  return {
    uSummit: [x, y, z, opening],
    uMountain: [deck + 8.1 * Math.sin(0.021 * t + turn), cold, light, wet],
    uThermal: [fract((-t * surge) / 2046.37), fract(t / 5924.53), altitude, floor],
  }
}

function divideFrame(site, frame, aspect, events, sky) {
  if (site.fixed) return frame
  const { time: q, side, drift, duration: d, pitch, path, turn } = site
  const tall = 1 - ease(0.57, 1.57, aspect)
  const p = q / d
  const arc = hill(q, 0, 24, d - 22, d)
  const high = hill(q, 51, 101, d - 81, d - 37)
  const climb = hill(q, 0, 33, 56, 96)
  const home = hill(q, d - 104, d - 54, d - 21, d)
  const across = hill(q, 56, 112, d - 102, d - 38)
  const chasm = Math.sin(7.71 * p + pitch)
  const sweep = path < 0.376 ? -0.558 : 0.394
  let x =
    side * (-0.048 * climb + (0.313 * chasm + sweep * Math.sin(3.49 * p)) * across) +
    drift +
    0.146 * home
  // Leave room for the high flocks to cross the Moon. In daylight
  // keep the bank of cloud below the ridge in the wider view.
  let y =
    0.489 -
    0.165 * climb +
    high * (0.225 + 0.087 * chasm - 0.133 * sky.moon) +
    home * (0.102 + 0.044 * turn - 0.046 * sky.moon)
  let zoom =
    1.158 +
    0.659 * climb +
    0.294 * home +
    high * (-0.046 + 0.341 * Math.cos(15.27 * p + pitch) - 0.13 * home + 0.109 * sky.moon)
  x *= 1 - 0.727 * tall
  zoom = 1 + (zoom - 1) * (1 - 0.417 * tall)
  // Let the climbing birds pass under the Moon. Open the lens first,
  // keeping the ridge in view, then turn down into the high valley.
  zoom = settle(zoom, 1, 3, 0.04)
  const rising = hill(p, 0.05, 0.113, 0.334, 0.413) * ease(0.29, 0.8, sky.moon)
  // Open out ahead of the circling birds. The Moon can emerge from
  // rain well after the first climb. Leave sky for the far flock above it.
  const circle =
    site.wheel == null ? 0 : hill(q - site.wheel, -58, -13, 24, 68) * ease(0.24, 0.48, sky.moon)
  const watch = mix(rising, 1, circle)
  if (watch > 0) {
    const span = frameHeight(aspect)
    const h = span / zoom
    const top = sky.y - moonRadius - (0.054 + 0.079 * circle) * h
    const lift = watch * settle(y - h / 2 - top, 0, 0.65, 0.031)
    const gain = settle(h + lift, 0, span, Math.min(0.036, lift)) - h
    y -= lift - 0.5 * gain
    zoom = span / (h + gain)
  }
  if (site.catchUp != null) {
    const lag = q - site.catchUp
    const alongside = hill(lag, -27, -2.7, 2.4, 25)
    const middle = hill(aspect, 2.7, 3.28, 4.18, 4.8)
    const stack = hill(aspect, 0.81, 0.871, 0.966, 1.068)
    const mixed = hill(aspect, 1.88, 2.037, 2.151, 2.35)
    const lead = 0.07 * tanh(0.437 * lag)
    x = mix(
      x,
      site.heading * (lead - 0.072 * (1 - tall) - 0.548 * middle) + 0.223 * mixed,
      alongside
    )
    y = mix(y, 0.791 - 0.194 * stack, alongside)
    zoom = mix(zoom, 1.088 + 0.083 * tanh(0.341 * lag), alongside)
  }
  for (const e of events) {
    if (e.motif === 'free') continue
    const t = site.at + q - e.at
    const focus = hill(t, -39, -15, 9, 34)
    const eclipse = e.motif === 'eclipse'
    const through = e.motif === 'passage'
    x = mix(x, eclipse ? sky.x - 0.15 * (1 - tall) : through ? -0.071 : -0.041 * tall, focus)
    y = mix(y, eclipse ? sky.y + 0.165 : through ? 0.534 : 0.488, focus)
    zoom = mix(zoom, 1.014 + (through ? 0.241 * hill(t, -9, 2, 4, 18) : 0), focus)
  }
  const [, , height] = overRidge(site, q)
  const split = hill(q, 0, 20, d - 19, d)
  const rise = 1 - hill(q, 35, 68, d - 69, d - 35)
  const trail = [
    -side * (21 * climb - 27 * home),
    38 * climb - 19 * home,
    63 * Math.tanh((height - 5.3) / 63),
    0,
  ]
  return {
    x: mix(frame.x, x, arc),
    y: mix(frame.y, y, arc),
    zoom: mix(frame.zoom, Math.max(1, zoom), arc),
    travel: trail.map((v, k) => mix(frame.travel[k], v * rise, split)),
  }
}

function braid(site, home) {
  const { seed, time: q, side, duration: d, pitch, drift } = site
  const elapsed = home ? d - q : q
  if (elapsed < 4 || elapsed > 113) return []
  const r = random(seed, home ? 4521 : 2178)
  const count = Math.floor(r(4, 8.88))
  const centre = r(39, 56)
  const distance = r(17.2, 33)
  const speed = r(0.6, 1.13)
  const wind = r(-0.21, 0.2)
  const bank = r(0.33, 0.96)
  const flank = home ? -side : side
  const party = []
  for (let i = 0; i < count; i++) {
    const g = random(seed, (home ? 7480 : 7390) + i)
    const phase = g(0, sun)
    const lag = i * g(0.37, 0.63)
    const gap = i * (home ? 7.31 : 8.97)
    const amplitude = g(1.67, 3.731)
    const stage = g(0.04, 0.123)
    const lift = g(-2.337, 2.199)
    const lane = (i % 2 === 1 ? 1 : -1) * (1 + i * 0.36) * g(0.791, 2.37)
    const beat = g(0.18, 0.52)
    const twist = g(-0.26, 0.219)
    function path(time) {
      const [x, y, z] = overRidge(site, time, true)
      const pass = home ? d - time : time
      const ahead = pass - centre
      const u = ahead + lag
      const wheel = sin(pitch + 0.13 * u) + 0.281 * sin(phase + 0.376 * u)
      const radius = distance + gap + 0.826 * speed * ahead + 0.023 * ahead * ahead
      const h = radius + 1.14 * sin(0.34 * u + phase)
      const enter = 1 - ease(-27, -6, u)
      const onward = ease(20, 54, u)
      const angle = home ? 0.077 : 0.152
      const rise = angle * h + 0.032 * h * sin(0.118 * u + phase) + 1.039 * cos(0.267 * u + phase)
      const course = ((drift + wind + 0.097 * wheel) * h) / 2.85
      const bend = lane + amplitude * (0.486 * sin(beat * u + phase) + bank * wheel)
      const offset = (enter * (0.714 + stage) + onward * (1.19 + twist)) * radius
      const descend = lift + rise - enter * (11 + stage * 21) + onward * radius * twist
      return [x + course + flank * (bend + offset), y + h, Math.max(4, z + descend)]
    }
    const long = hill(elapsed, 4, 16, 83, 113)
    // Each crow takes shorter bursts on the descent. Stagger the
    // bursts with its own weaving rhythm and the rise along its path.
    // The slower change of air passes down the file with the same lag.
    const u = elapsed - centre + lag
    const liftRate = (home ? 1 : -1) * sin(0.267 * u + phase)
    const gust = cos(pitch + 0.13 * u)
    const rhythm =
      sin((1.12 + twist) * u + phase) +
      0.38 * sin((beat + 0.77) * u + 2.17 * phase) +
      0.3 * liftRate -
      0.17 * gust
    const power = home
      ? 0.058 + 0.737 * ease(0.26, 1.22, rhythm)
      : 0.237 + 0.713 * ease(-1, 0.5, rhythm)
    party.push({
      path,
      q,
      phase,
      span: g(0.465, 0.534),
      tempo: g(0.871, 1.137),
      opacity: long,
      power,
      witness: false,
    })
  }
  return party
}

function overtaking(site, aspect) {
  const { time: q, catchUp, seed, heading } = site
  if (catchUp == null || q < catchUp - 24 || q > catchUp + 29) return []
  const r = random(seed, 3115)
  const phase = r(0, sun)
  const arrow = r(0.717, 1.172)
  const lean = r(-0.3, 0.3)
  const epoch = q - catchUp
  const tall = 1 - ease(0.51, 1.664, aspect)
  function path(time) {
    const [x, y, z] = overRidge(site, time)
    const u = time - catchUp
    const before = 1 - ease(-11.4, -1.39, u)
    const after = ease(2.07, 13.78, u)
    const swift = 0.156 * u * u
    const depth = 4.459 + 8.967 * tall + swift + 0.217 * u + 0.426 * tanh(0.947 * u)
    const crest = 0.267 * tanh(0.91 * u) + 0.169 * sin(0.723 * u + 0.517)
    const turn = -before * (7.96 + 0.67 * swift) + after * 0.68 * swift
    const early = lean + 0.071 * sin(arrow * u + 0.62)
    const east =
      heading * (turn + crest + early + 1.457 * sin(0.627 * arrow * u) * (before + after))
    const high = 0.016 * depth - 0.116 * cos(1.437 * u + 0.42) + 0.117 * sin(1.26 * u - 0.93)
    const height =
      high +
      before * (0.29 * depth - 1.89) +
      after * (0.183 * depth + 2.368 * sin(0.417 * u + 0.153))
    return [x + east, y + depth, z + height]
  }
  const glide = hill(epoch, -2.21, -1.16, 1.31, 2.28)
  const flap = 0.333 + 0.334 * cos(1.39 * epoch + phase) + 0.221 * sin(2.35 * epoch + phase)
  const opacity = hill(epoch, -24, -19, 19, 29)
  return [
    {
      path,
      q,
      phase,
      span: 0.541,
      tempo: 0.973,
      opacity,
      power: mix(clamp(flap, 0.17, 0.923), 0.041, glide),
      witness: true,
    },
  ]
}

function spiral(site) {
  const { wheel, fixed, time: q, seed, side, drift } = site
  if (wheel == null || Math.abs(q - wheel) >= 37) return []
  const [x, y, z] = fixed ? highStation(site) : overRidge(site, wheel)
  const r = random(seed, 7054)
  const count = Math.floor(r(5, 12.85))
  const arc = r(0, sun)
  const angular = r(0.297, 0.364)
  const course = side * r(-0.119, 0.142)
  const circle = r(27, 32)
  const centre = fixed ? r(83, 123) : r(69, 119)
  const rate = r(1.28, 1.93)
  const opacity = hill(q - wheel, -37, -24, 25, 37)
  const group = []
  for (let i = 0; i < count; i++) {
    const g = random(seed, 7773 + i)
    const phase = g(0, sun)
    const lag = i * 0.871 + g(-0.091, 0.092)
    const radius = circle + g(-4.51, 5.87)
    const up = (i - (count - 1) * 0.5) * 2.176
    const variation = g(-0.18, 0.196)
    const beat = g(0.77, 1.17)
    function path(time) {
      const t = time - wheel
      const local = t - lag + 0.251 * sin(0.39 * t + phase)
      const a = arc + local * angular
      const edge = Math.sign(local) * 11.7
      const leave = ease(9.8, 13.6, Math.abs(local))
      const tangent = arc + edge * angular
      const outward = (local - edge) * angular
      const roll = t * angular + 0.43 * sin(0.297 * t + variation)
      const turn = radius * (1 + 0.025 * cos(roll + phase))
      const axis = course * centre + drift * t * 3.5 + 4.17 * cos(0.176 * t + arc)
      const u = turn * mix(sin(a), sin(tangent) + outward * cos(tangent), leave)
      const v = turn * mix(cos(a), cos(tangent) - outward * sin(tangent), leave)
      const lift = rate * t + up + 1.23 * sin(roll) + 0.31 * sin(phase + roll)
      return [x + axis + side * u, y + centre + v + 3.8 * sin(0.32 * t + arc), z + lift + 6.4]
    }
    const power =
      0.081 + 0.761 * ease(0.54, 1.19, sin((q - wheel) * beat + phase) + 0.43 * sin(0.27 * q))
    group.push({
      q,
      path,
      phase,
      opacity,
      power,
      span: g(0.48, 0.546),
      tempo: g(0.893, 1.12),
      witness: false,
    })
  }
  return group
}

function overPass(site, aspect) {
  const { time: q, catchUp, heading, seed } = site
  if (catchUp == null || Math.abs(q - catchUp) >= 7) return []
  const [x, y, z] = highStation(site)
  const tall = 1 - ease(0.53, 1.66, aspect)
  const depth = 7.31 + tall * 7.37
  const double = hill(aspect, 2.66, 3.27, 4.23, 4.81)
  const stack = hill(aspect, 0.81, 0.87, 0.97, 1.08)
  const r = random(seed, 9033)
  const phase = r(0, sun)
  const speed = r(7.8, 9.26)
  const fall = r(-0.43, 0.39)
  const group = []
  const count = Math.floor(r(3, 6.97))
  for (let i = 0; i < count; i++) {
    const witness = i === 0
    const g = random(seed, 3864 + i)
    const point = witness ? 0 : g(-0.26, 0.35) - 0.73 * i
    const plane = witness ? 0 : 15.9 + 8.3 * i
    const tilt = witness ? 0 : g(-0.076, 0.069)
    const wind = witness ? phase : g(0, sun)
    function path(time) {
      const t = time - catchUp - point
      const curtain = 1.127 * Math.log(Math.cosh(1.542 * t))
      const distance = depth + plane - 0.237 * t - (witness ? 4.91 : 1.36) * curtain
      const lead = witness ? -0.478 * double : 0
      const east =
        heading * (speed * t + (lead * depth) / 2.85 + 0.779 * sin(0.69 * t)) -
        (0.11 * (1 - ease(0.62, 1.48, aspect)) * depth) / 2.85
      const height =
        depth * (0.073 - 0.044 * stack) +
        plane * (0.094 + tilt) +
        fall * t +
        0.206 * sin(1.71 * t + wind)
      return [x + east, y + distance, z + height]
    }
    const bank = hill(q - catchUp - point, -2.61, -0.59, 0.79, 2.79)
    const power = mix(0.53 + 0.367 * cos(1.82 * q + wind), 0.047, bank)
    group.push({
      path,
      q,
      phase: wind,
      span: witness ? 0.541 : g(0.476, 0.531),
      tempo: g(0.92, 1.09),
      power,
      opacity: hill(q - catchUp, -7, -5, 5, 7),
      witness,
    })
  }
  return group
}

function highFlight(site, aspect) {
  const group = spiral(site)
  if (site.fixed) return [...group, ...overPass(site, aspect)]
  return [...group, ...braid(site, false), ...braid(site, true), ...overtaking(site, aspect)]
}

export { divide, crossingAt, divideAt, overRidge, highCountry, thermalAt, divideFrame, highFlight }
