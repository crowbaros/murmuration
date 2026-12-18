import { random, weatherAt, sun, ease, hill, mix } from './weather.mjs'
import { crossingAt } from './divide.mjs'

function gathering(at, seed, heading) {
  const r = random(seed, 5367)
  const drift = r() < 0.53 ? -1 : 1
  const side = heading ?? drift
  const phase = r(0.57, sun + 0.57)
  const depth = r(729, 634)
  const speed = r(12.1, 14.73)
  const height = r(0.921, 1.071)
  const span = r(0.925, 1.103)
  const east = r(19, 33)
  const rise = r(5.5, 9)
  const turn = Math.floor(random(seed, 1345)(0, 4))
  const sky = weatherAt(at)
  return {
    at,
    seed,
    side,
    turn,
    phase,
    depth,
    speed,
    height,
    span,
    east,
    rise,
    wind: sky.wind,
    gust: sky.gust,
  }
}

const candidates = new Map()
const fronts = new Map()
function pressure(i, sequence, when) {
  if (candidates.has(i)) return candidates.get(i)
  if (candidates.size >= 96) candidates.clear()
  candidates.set(i, null)
  const [event] = sequence(i)
  const { at, seed, motif, visitor, watch, narrows } = event
  if (motif !== 'free' || visitor != null || watch?.last || narrows) return null
  const sky = weatherAt(at)
  if (sky.squall > 0.54 || sky.night > 0.889) return null
  const [previous] = sequence(i - 1)
  if (previous.watch?.last || previous.narrows) return null
  for (const { grove, cove } of [previous, event]) {
    if (grove && Math.abs(grove.at - at) < 62 * grove.stride + 35) return null
    if (cove && Math.abs(cove.at - at) < 72 * cove.stride + 35) return null
  }
  for (let j = i - 3; j <= i; j++) {
    const site = crossingAt(j, sequence, when)
    if (site && at + 45 > site.at && at - 45 < site.at + site.duration) return null
  }
  const draw = random(seed, 718)() - 0.27 * sky.clearing - 0.12 * sky.seaFog + 0.13 * sky.squall
  const view = { at, seed, side: event.shore, draw }
  candidates.set(i, view)
  return view
}

function gatheringAt(i, sequence, when) {
  if (fronts.has(i)) return fronts.get(i)
  if (fronts.size >= 48) fronts.clear()
  fronts.set(i, null)
  const current = pressure(i, sequence, when)
  if (!current) return null
  const { at, seed, side, draw } = current
  for (let j = i - 6; j <= i + 6; j++) {
    if (i === j || Math.abs(when(j) - at) >= 1086) continue
    const other = pressure(j, sequence, when)
    if (other && other.draw < draw) return null
  }
  const site = gathering(at, seed, side)
  fronts.set(i, site)
  return site
}

function frontBands(t, site, reduced) {
  const { at, seed, side, depth, phase, speed, height, span, wind, gust } = site
  const q = t - at
  if (Math.abs(speed * q) > 1.23 * depth + 536) return []
  const r = random(seed, 3516)
  const bands = [37000, 32000, 31000].map((count) => ({
    number: reduced ? Math.round(0.23 * count) : count,
    uBand: [q, depth, speed, side],
    uShape: [8, phase, span, height],
    uWind: [0, 0, site.turn, reduced ? 0.63 : 1],
    uSeed: [r(1, 96), r(2, 82), r(0, sun), r(0.95, 1.047)],
    uFlow: [0, wind, gust, 0],
  }))
  if (reduced) return bands
  for (const [offset, distance, level] of [
    [-15.8, 162, 0.372],
    [-0.57, 235, 0.504],
    [11.62, 119, 0.263],
    [29, 309, 0.36],
  ]) {
    const speed = r(11.36, 14.82)
    const u = q - offset
    bands.push({
      number: Math.floor(r(6, 22)),
      uBand: [u, distance, speed, side],
      uShape: [6, r(0, sun), r(62, 147), r(0.46, 0.91)],
      uWind: [level, 0, r(), 1],
      uSeed: [r(1, 97), r(1, 87), r(0, sun), r(0.98, 1.09)],
      uFlow: [r(-0.78, 0.91), wind, gust, 0],
    })
  }
  return bands
}

function throughFlock(t, site, frame, aspect) {
  const q = t - site.at
  const weight = hill(q, -47, -18, 15, 48)
  if (!weight) return frame
  const { side, rise, east, turn } = site
  const tall = 1 - ease(0.642, 1.43, aspect)
  const ahead = Math.tanh(0.082 * q)
  const x = side * ([0.105, -0.016, 0.067, 0.021][turn] + [0.42, 0.381, 0.272, 0.367][turn] * ahead)
  const y = [0.485, 0.487, 0.512, 0.442][turn] + 0.072 * (1 - hill(q, -23, -3, 3, 25))
  const zoom =
    1 +
    0.056 * ease(3, 19, q) +
    0.085 * (1 - ease(-22, -3, q)) +
    [0.11, 0.057, 0.094, 0][turn] * hill(q, -17, -4, 5, 21)
  const path = [east + 5.28 * side * ahead, -9 + 16 * ease(-26, 27, q), rise + 1.61 * ahead, 0]
  return {
    x: mix(frame.x, mix(x, -0.11 + side * 0.183 * ahead, tall), weight),
    y: mix(frame.y, y, weight),
    zoom: mix(frame.zoom, zoom, weight),
    travel: frame.travel.map((v, j) => mix(v, path[j], weight)),
  }
}

export { gathering, gatheringAt, frontBands, throughFlock }
