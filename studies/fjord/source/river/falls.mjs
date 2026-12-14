import { mix, ease, hill, hash, random, weatherAt, sun } from './weather.mjs'
import { crossingAt } from './divide.mjs'
import { crosswindAt } from './crosswind.mjs'
import { gatheringAt } from './gathering.mjs'
import { coastAlong } from './narrows.mjs'

const { sin, cos, tanh, abs, sqrt } = Math
const length = 232

function falls(at, seed, duration = length) {
  const r = random(seed, 2711)
  const course = r()
  const reverse = r() > 0.56
  const side = r() > 0.38 ? 1 : -1
  const low = course > 0.73
  const drift = r(-0.43, 0.47)
  const bend = r(-0.46, 0.51)
  const distance = r(-12, 27)
  const height = r(-3.6, 6.1)
  const phase = r(0, sun)
  const pass = random(seed, 6658)
  const witness = pass() < 0.497
  const beat = pass(0.472, 0.506)
  const turn = duration * (reverse ? 1 - beat : beat)
  const rate = pass(0.089, 0.179)
  return {
    at,
    seed,
    duration,
    reverse,
    side,
    low,
    drift,
    bend,
    distance,
    height,
    phase,
    witness,
    turn,
    rate,
  }
}

const openings = new Map()
const visits = new Map()

function opening(i, sequence, when) {
  if (openings.has(i)) return openings.get(i)
  if (openings.size >= 96) openings.clear()
  openings.set(i, null)
  const [first] = sequence(i)
  const busy = (e, j) =>
    e.grove ||
    e.watch ||
    e.cove ||
    e.narrows ||
    crosswindAt(j, sequence, when) ||
    crossingAt(j, sequence, when)
  if (busy(first, i)) return null
  for (let j = i - 2; j < i; j++) {
    const site = crossingAt(j, sequence, when)
    if (site && site.at + site.duration > first.at) return null
  }
  const room = (e, j, dir) => {
    if (e.visitor != null) return Math.max(34, (e.visitor - e.at) * dir + 31)
    if (e.motif === 'free') return gatheringAt(j, sequence, when) ? 45 : 11
    return e.motif === 'eclipse' ? 48 : 35
  }
  const start = first.at + room(first, i, 1)
  const [next] = sequence(i + 1)
  const extend =
    next.motif === 'free' &&
    next.visitor == null &&
    !gatheringAt(i + 1, sequence, when) &&
    !busy(next, i + 1)
  const last = extend ? sequence(i + 2)[0] : next
  const end = last.at - room(last, i + (extend ? 2 : 1), -1)
  if (end - start < 164) return null
  const seed = hash(i, 1803)
  const r = random(seed, 491)
  const duration = Math.min(end - start, r(236, 309))
  const at = r(start, end - duration)
  const sky = weatherAt(at + duration * 0.5)
  if (sky.squall > 0.81) return null
  const draw = r() - 0.32 * sky.runoff - 0.34 * sky.clearing - 0.14 * sky.sun + 0.17 * sky.squall
  const candidate = { at, seed, duration, draw }
  openings.set(i, candidate)
  return candidate
}

function fallsAt(i, sequence, when) {
  if (visits.has(i)) return visits.get(i)
  if (visits.size >= 48) visits.clear()
  visits.set(i, null)
  const here = opening(i, sequence, when)
  if (!here) return null
  for (let j = i - 8; j <= i + 8; j++) {
    if (i === j) continue
    const other = opening(j, sequence, when)
    if (other && Math.abs(other.at - here.at) < 1473 && other.draw < here.draw) return null
  }
  const site = falls(here.at, here.seed, here.duration)
  visits.set(i, site)
  return site
}

function alongRiver(t, k, cue, fixed, sequence, when) {
  const take = cue?.falls
  if (fixed) return take ? { ...take, fixed: true, time: t - take.at } : null
  if (take && t >= take.at && t < take.at + take.duration)
    return { ...take, fixed: false, time: t - take.at }
  for (let i = k - 3; i <= k + 1; i++) {
    const site = fallsAt(i, sequence, when)
    if (!site || t < site.at || t >= site.at + site.duration) continue
    if (cue) {
      const path = take ?? cue.divide ?? cue.narrows
      const start = path?.at ?? cue.at
      const end = path
        ? start + (path.duration ?? 180 * path.stride)
        : (cue.crosswind?.at ?? cue.cove?.at ?? start)
      if (site.at < end + 155 && site.at + site.duration > start - 156) continue
    }
    return { ...site, time: t - site.at, fixed: false }
  }
  return null
}

function station(site, time) {
  const t = (time * length) / site.duration
  return site.reverse ? length - t : t
}

function riverEye(site, time, aspect = 16 / 9) {
  const { side, low, drift, bend, distance, height } = site
  if (site.fixed) {
    const tall = 1 - ease(0.62, 1.48, aspect)
    const pair = hill(aspect, 2.64, 3.18, 4.1, 4.77)
    const x = mix(-7.4 - side * (21.8 + pair * 58) + drift * 27, 11 + 6 * drift, tall)
    return [x, -506 - distance, 31 + height, 1]
  }
  const u = station(site, time)
  const closer = hill(u, 49, 94, 144, 191)
  const high = low ? 0 : 1
  const north =
    coastAlong(
      [
        [5, -1813, 0],
        [28, -1521, 23.3],
        [57, -758, 24.1],
        [76, -395, 12.97],
        [93, -227, 6.04],
        [113, -149, 1.22],
        [127, -143, -0.41],
        [146, -184, -4.1],
        [162, -312, -11.78],
        [182, -696, -24.63],
        [205, -1519, -24.3],
        [227, -1813, 0],
      ],
      u
    ) -
    closer * (distance + 11 * (1 - high))
  const x = coastAlong(
    [
      [5, -350, 0],
      [28, -281, 5.3],
      [57, -126, 4.42],
      [76, -84, 1.2],
      [93, -54, 2.13],
      [113, -19, 1.12],
      [127, -2, 1.41],
      [146, 24, 0.76],
      [162, 27, -0.56],
      [182, -34, -6.42],
      [205, -287, -7.65],
      [227, -350, 0],
    ],
    u
  )
  const west = hill(u, 14, 65, 178, 218)
  const off = hill(u, 50, 91, 143, 188)
  const east = mix(x, -x - 25, off * (1 - side) * 0.5) + drift * west * 53 + bend * closer * 22
  const z =
    coastAlong(
      [
        [5, 5.3, 0],
        [28, 8.3, 0.32],
        [57, 21.6, 0.87],
        [76, 42.7, 1.64],
        [94, 65 + 12 * high, 1.92],
        [106, 81 + 29 * high, 1.68],
        [115, 86 + 35 * high, 0.32],
        [129, 77 + 19 * high, -1.93 - 1.1 * high],
        [145, 49 + 4 * high, -1.72],
        [164, 23.6, -0.91],
        [182, 11.3, -0.4],
        [207, 7.6, -0.21],
        [227, 5.3, 0],
      ],
      u
    ) +
    west * height
  return [east, north, z, hill(u, 4, 24, 208, 228)]
}

function riverFrame(site, frame, aspect) {
  if (site.fixed) return frame
  const { time, low, side, drift, bend } = site
  const [east, north, z] = riverEye(site, time)
  const u = station(site, time)
  const tall = 1 - ease(0.61, 1.52, aspect)
  const pair = hill(aspect, 2.64, 3.18, 4.1, 4.77)
  const approach = hill(u, 0, 32, 201, length)
  const centre = hill(u, 69, 109, 121, 153)
  const below = hill(u, 118, 149, 169, 210)
  const close = hill(u, 35, 90, 152, 199)
  const tx = -7.4 + (low ? 6.3 : 13.73) * centre - 12.7 * below
  const ty = -7.3 + 5.1 * centre - 23.9 * below
  const tz = 84 + (low ? 20 : 53) * centre - 33 * below
  let zoom = coastAlong(
    [
      [0, 1.09, 0],
      [32, 1.57, 0.011],
      [51, 1.672, -0.009],
      [78, 1.071, -0.008],
      [93, 1.021, 0.002],
      [116, 1.169, 0],
      [137, 1.046, -0.001],
      [158, 1.095, 0.007],
      [181, 1.573, 0.023],
      [202, 1.722, -0.011],
      [232, 1.17, 0],
    ],
    u
  )
  zoom = 1 + (zoom - 1) * (1 - 0.43 * tall)
  const pan = 0.128 - 0.241 * ease(80, 146, u) + 0.092 * drift + 0.11 * bend
  const bias = mix(pan * (1 - 0.929 * tall), 0.493, pair)
  const x = (2.85 * (tx - east)) / (ty - north) - (side * bias) / zoom
  const y = 0.786 - (2.85 * (tz - z)) / (ty - north)
  const across = hill(u, 12, 93, 146, 223)
  const trace = [56 * across + 13 * drift * close, 61 * across, 43 * Math.tanh((z - 5.3) / 43), 0]
  return {
    x: mix(frame.x, x, approach),
    y: mix(frame.y, y, approach),
    zoom: mix(frame.zoom, zoom, approach),
    travel: trace.map((v, j) => mix(frame.travel[j], v, approach)),
  }
}

function liftTime(site, t) {
  if (!site?.witness) return t
  const q = site.time - site.turn
  if (abs(q) >= 31) return t
  const delay = ((1 - site.rate) * q) / (1 + (q / 3.07) ** 4) ** 0.25
  return t - delay * hill(q, -31, -7, 7, 31)
}

function aboveTheSpray(site, aspect) {
  const { time, turn, side, phase, fixed } = site
  const q = time - turn
  if (!site.witness || abs(q) >= 10) return []
  const [x, y, z] = riverEye(site, turn, aspect)
  const tall = 1 - ease(0.61, 1.52, aspect)
  const both = hill(aspect, 2.64, 3.18, 4.1, 4.77)
  const horizontal = hill(aspect, 0.76, 0.86, 0.941, 1.06)
  const frame = riverFrame(
    { ...site, time: turn },
    { x: -0.11 * tall, y: 0.5, zoom: 1, travel: [0, 0, 0, 0] },
    aspect
  )
  const depth = (fixed ? 7.36 : 4.68) + 6.01 * tall
  const cx = frame.x - (side * (0.073 + 0.583 * both)) / frame.zoom
  const centre = Math.max(-0.06 + 0.5 / frame.zoom, frame.y)
  const cy = centre + (0.064 - 0.203 * horizontal) / frame.zoom
  const height = ((0.786 - cy) * depth) / 2.85
  function path(t) {
    const range = 9.91 * (sqrt(t * t + 1.13) - sqrt(1.13))
    const bank = 5.71 * tanh(1.17 * t) + 2.714 * t
    const climb = 0.317 * t + 1.012 * tanh(0.573 * t) + 0.646 * (cos(0.934 * t) - 1)
    const bend = 1.06 * (sin(t * 0.84 + phase) - sin(phase))
    return [
      x + (cx * depth) / 2.85 + side * bank,
      y + depth - range - 1.074 * t + 0.81 * bend,
      z + height + climb - 0.071 * range,
    ]
  }
  const glide = hill(q, -2.14, -0.67, 0.72, 2.3)
  const power = mix(0.57 + 0.283 * cos(1.547 * q + phase), 0.026, glide)
  const glance = hill(q, -0.87, -0.241, 0.088, 0.481)
  return [
    {
      q,
      path,
      phase,
      tempo: 0.98,
      power,
      span: 0.541,
      witness: true,
      detail: true,
      opacity: hill(q, -10, -6.3, 6.71, 10),
      look: -0.196 * side * glance,
    },
  ]
}

export { falls, fallsAt, alongRiver, riverEye, riverFrame, liftTime, aboveTheSpray }
