import { mix, ease, hill, random, weatherLine, weatherAt, moonRadius } from './weather.mjs'

import { approachView, placement } from './lookout.mjs'
import { settle, frameHeight, viewfinder } from './framing.mjs'
import { coastline, moonLead, moonStart } from './promontory.mjs'
import { riverFrame } from './falls.mjs'
import { throughFlock } from './gathering.mjs'
import { paceBird } from './alongside.mjs'
import { follow } from './kin.mjs'
import { crossFrame } from './crosswind.mjs'
import { divideFrame, highCountry } from './divide.mjs'
import { channelFrame } from './narrows.mjs'
import { atWater } from './cove.mjs'
import { throughTrees } from './treeline.mjs'
import { watchWater } from './last.mjs'

const mean = 106.279
const stops = [
  [0.057, 0.489, 1.018, 5, -11, 0.68],
  [0.501, 0.611, 1.559, 32, 23, 2.36],
  [-0.449, 0.535, 1.246, 46, 27, 4.77],
  [-0.034, 0.682, 1.479, 18, 17, -2.44],
  [0.238, 0.354, 1.428, 23, 39, 6.61],
  [-0.113, 0.486, 1.079, 73, -63, 16.91],
  [-0.183, 0.578, 1.286, -11, -63, 3.46],
  [-0.132, 0.613, 1.774, 29, 48, 2.21],
  [0.728, 0.486, 1.224, 52, -23, 8.52],
]

const timeFor = (i) => i * mean + 82 * (weatherLine(i, 8.319, 23) - 0.5) + random(i, 1907)(-22, 22)
function stop(i) {
  const sky = weatherAt(timeFor(i))
  const r = random(i, 1711)
  const a = r(),
    previous = random(i - 1, 1711)()
  let index = Math.floor(a * stops.length)
  if (index === Math.floor(previous * stops.length)) index = (index + 4) % stops.length
  if (sky.clearing > 0.67 && a < 0.432) index = 1
  if (sky.night > 0.61 && sky.squall < 0.37 && a > 0.597) index = 4
  if (sky.runoff > 0.65 && sky.squall > 0.52 && a < 0.268) index = 6
  let [x, y, z, east, north, rise] = stops[index]
  // A pale Moon still needs room above a high pass. Only turn the
  // camera towards it when it is bright enough to lead the shot.
  const high = index === 4
  if (high && sky.moon > 0.6) x = sky.x - 0.114
  if (index === 3 && sky.clearing > 0.29) x = -0.11
  const pose = [
    x + r(-0.07, 0.07),
    y + r(-0.042, 0.044),
    z * r(0.979, 1.072),
    east + r(-8, 7),
    north + r(-15, 17),
    rise + r(-0.83, 1.57),
  ]
  return { pose, high: high ? 1 : 0 }
}

function absorb(a, b) {
  return mix(a, 1, b)
}

function trip(t, events, ratio, groups, sky, compact) {
  let i = Math.floor(t / mean)
  while (t < timeFor(i)) i--
  while (t >= timeFor(i + 1)) i++
  const start = timeFor(i)
  const duration = timeFor(i + 1) - start
  const p = (t - start) / duration
  const a = stop(i),
    b = stop(i + 1)
  const r = random(i + 241, 1881)
  const ramp = ease(r(0.012, 0.148), r(0.863, 0.992), p)
  const move = 0.58 * ramp + 0.42 * p * p * (3 - 2 * p)
  const arc = 16 * p * p * (1 - p) * (1 - p)
  const path = a.pose.map((v, k) => mix(v, b.pose[k], move))
  let [x, y, zoom, east, north, rise] = path
  x += r(-0.051, 0.095) * arc + 0.024 * (2 * weatherLine(t, 56, 576) - 1)
  y += r(-0.027, 0.022) * arc + 0.006 * Math.sin(t / 26.87)
  zoom += r(-0.036, 0.043) * arc
  east += r(-8, 8) * arc
  north += r(-34, 26) * arc
  rise += r(-0.71, 1.14) * arc
  const tall = 1 - ease(0.73, 1.69, ratio)
  if (tall) {
    x = mix(x, settle(x, -0.239, 0.524, 0.067), tall)
    zoom = 1 + (zoom - 1) * (1 + 0.37 * tall)
  }
  let shore = 0
  for (const e of events) {
    const q = t - e.at
    if (e.motif === 'free' && !e.first) {
      const pass = hill(q, -37, -8, 12, 41)
      const interest = e.scale * (e.anchor ? 0.51 : 0.392) * pass
      const lead = (e.shore ?? 1) * (0.085 + 0.316 * Math.tanh(q * 0.074))
      x = mix(x, lead, interest)
      const height = 0.481 - 0.09 * (e.climb ?? 0)
      y = mix(y, height, interest)
      if (e.anchor && !e.cue && e.climb < 0) {
        // A falling bank can cross beneath a second stream. Let the
        // lens open with the descent while the camera still follows it.
        const drop = ease(0.18, 0.86, -e.climb) * (1 - ease(1.78, 2.6, ratio))
        zoom = mix(zoom, settle(zoom, 0, 1.52, 0.12), pass * drop)
      }
    } else {
      shore = absorb(shore, hill(q, -49, -17, 13, 56))
    }
    if (e.visitor != null) shore = absorb(shore, hill(t - e.visitor, -39, -12, 6, 47))
    if (e.watch) {
      const { at, wait, approach } = e.watch
      shore = absorb(
        shore,
        hill(t - at, -wait - approach - 27, -wait - approach + 1, approach + 5, approach + 34)
      )
    }
  }
  x = mix(x, (0.5 - weatherLine(t, 56, 576)) * 0.181 + 0.021 * Math.sin(t / 43.71), shore)
  y = mix(y, 0.49 + 0.015 * Math.sin(t / 78.36) - 0.014 * Math.sin(t / 40.87), shore)
  zoom = mix(zoom, 1 + 0.116 * weatherLine(t, 69, 287), shore)
  const scale = 1 - shore
  const travel = [east * scale, north * scale, rise * scale, 0].map((v) => v || 0)
  const frame = follow(groups, x, y, settle(zoom, 1, 3, 0.021), travel, ratio)
  const moon = ease(0, moonLead, duration * mix(a.high, b.high, p))
  return moonView(frame, ratio, sky, moon, compact)
}

// Keep the lower edge on the low flight as the lens opens. Tilt only
// as the lens reaches its widest angle.
function moonView(frame, ratio, sky, weight, compact = 1) {
  const look = weight * ease(0.08, 0.28, sky.moon)
  if (look) {
    const span = frameHeight(ratio)
    const height = span / (1 + (frame.zoom - 1) * compact)
    const top = frame.y - 0.5 * height
    const lift = look * (top - settle(top, -1, sky.y - 0.096, 0.065))
    const room = span - height
    const gain = settle(lift, -1, room, Math.min(0.04, room))
    frame.y -= lift - 0.5 * gain
    if (gain) frame.zoom = 1 + (span / (height + gain) - 1) / compact
  }
  return frame
}

function compose(t, width, height, options, sky, events, groups = []) {
  const ratio = options.aspect ?? width / height
  const compact = Math.min(1, ratio / 1.12)
  let x = 0,
    y = 0.5,
    zoom = 1,
    passage = 0,
    travel = [0, 0, 0, 0]
  const lock = options.locked || options.reduced
  if (!lock) {
    const sweep = trip(t, events, ratio, groups, sky, compact)
    const altitude = options.site ? throughTrees(options.site, sweep) : sweep
    const route = options.finale ? watchWater(t, options.finale, altitude) : altitude
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
    for (const e of events) {
      const u = t - e.at
      if (e.motif !== 'free') {
        const weight = hill(u, -23, -3, 4, 22)
        const aim = e.motif === 'eclipse' ? sky.x * 0.68 : e.motif === 'passage' ? -0.083 : 0
        x = mix(x, aim, weight)
        y = mix(y, e.motif === 'inversion' ? 0.543 : e.motif === 'passage' ? 0.534 : 0.495, weight)
        const lane = e.motif === 'passage' ? hill(u, -9, 2.63, 3.79, 17.5) : 0
        zoom = mix(zoom, 1.008 + 0.262 * lane, weight)
        if (e.motif === 'passage') passage = hill(u, -18, -7, 10, 21)
      }
      if (e.visitor != null) {
        const q = t - e.visitor
        if (e.glide) {
          const weight = hill(q, -21, -3.7, 3.17, 23)
          x = mix(x, 0.058 * Math.tanh(q * 0.21), weight)
          y = mix(y, 0.495 + 0.038 * Math.cos(q * 0.349), weight)
          zoom = mix(zoom, 1.217 + 0.116 * Math.cos(q * 0.36), weight)
          continue
        }
        const weight = hill(q, -8.8, -1.78, 0.99, 12.9)
        const heading = !e.first && random(e.seed, 123)() > 0.795 ? -1 : 1
        x = mix(x, heading * (0.031 + 0.011 * q), weight)
        y = mix(y, 0.501, weight)
        zoom = mix(zoom, 1.11, weight)
      }
    }
  }
  const tall = 1 - ease(0.62, 1.48, ratio)
  x *= mix(0.96, 0.5, tall)
  if (tall) {
    let centre = -0.11
    for (const event of events) {
      const u = t - event.at
      if (event.motif !== 'free' && !lock) {
        const pick = event.motif === 'eclipse' ? sky.x * 0.62 : -0.06
        centre = mix(centre, pick, hill(u, -20, -1, 4, 19))
      }
      if (event.visitor != null && !event.glide && !lock) {
        const heading = !event.first && random(event.seed, 123)() > 0.795 ? -1 : 1
        centre = mix(centre, 0.068 * heading, hill(t - event.visitor, -10.7, -2.5, 1.6, 9.1))
      }
    }
    x += tall * centre
  }
  zoom = 1 + (zoom - 1) * compact
  if (!lock)
    for (const event of events) {
      if (event.motif === 'eclipse') {
        const q = t - event.at
        const weight = hill(q, -16.73, -1.82, 3.1, 23.87)
        x = mix(x, sky.x - 0.195 * compact, weight)
        y = mix(y, sky.y + 0.185, weight)
        zoom = mix(zoom, 1.188 + 0.288 * compact, weight)
      }
      if (event.motif !== 'still') continue
      const q = t - event.at
      const weight = hill(q, -12.2, -2.29, 2.96, 15.57)
      x = mix(x, -0.052 - 0.048 * tall, weight)
      y = mix(y, 0.346, weight)
      zoom = mix(zoom, 1.31 + 0.367 * compact, weight)
    }
  if (!lock)
    for (const e of events) {
      if (!e.gathering) continue
      const route = throughFlock(t, e.gathering, { x, y, zoom, travel }, ratio)
      x = route.x
      y = route.y
      zoom = route.zoom
      travel = route.travel
    }
  if (!lock && options.coast) {
    const { time, name, duration } = options.coast
    const start = { x, y, zoom, travel }
    const route = time < 0 ? start : coastline(options.coast, start, ratio, sky)
    if (name === 'moon') {
      // Hand the lens back to the long shot once it has settled.
      const begin = moonStart(options.coast, options)
      const weight = hill(time, begin, begin + moonLead, 0.3 * duration, 0.4 * duration)
      moonView(route, ratio, sky, weight)
      // The preceding bank can pull a portrait view sideways as well as down.
      // Ease the pan just far enough for the rim to clear the frame.
      const width = (ratio * frameHeight(ratio)) / route.zoom
      const room = Math.max(0, 0.47 * width - moonRadius)
      const centre = settle(route.x, sky.x - room, sky.x + room, 0.046)
      route.x = mix(route.x, centre, weight * ease(0.08, 0.28, sky.moon))
    }
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
  }
  if (options.cove) {
    const route = atWater(options.cove, { x, y, zoom, travel }, ratio)
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
  }
  if (options.strait) {
    const route = channelFrame(options.strait, { x, y, zoom, travel }, ratio)
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
  }
  if (options.divide) {
    const route = divideFrame(options.divide, { x, y, zoom, travel }, ratio, events, sky)
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
  }
  if (options.pursuit) {
    const route = crossFrame(options.pursuit, { x, y, zoom, travel }, ratio)
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
  }
  if (options.river) {
    const route = riverFrame(options.river, { x, y, zoom, travel }, ratio)
    x = route.x
    y = route.y
    zoom = route.zoom
    travel = route.travel
  }
  const flight = options.divide
  const inland = flight && !flight.fixed ? highCountry(flight, 12) : 0
  const { enter = 0, close = 0, detail = 0 } = options.portraitLens ?? {}
  const advance = lock ? 0 : approachView(t, events, ratio)
  const lead = mix(advance, 1, enter)
  if (lead) {
    if (enter && !lock) {
      const focus = 1.132 + 0.419 * close
      let aim = -0.14 - 0.097 * close
      if (options.portraitLens.time == null && !options.portrait) {
        // On an unprompted visit, leave spray and a little rock beyond
        // the waterfall. Ease the background round before the close look.
        const bank = 0.66 - (0.5 * ratio) / focus
        aim = mix(aim, settle(aim, bank, 1, 0.091), ease(1.08, 1.38, ratio))
      }
      x = mix(x, aim, enter)
      y = mix(y, 0.533 + 0.011 * close, enter)
      zoom = mix(zoom, focus, enter)
    }
    y -= 0.08 * advance * (1 - enter)
    if (options.portrait) {
      const [left, top, w, h] = options.portrait
      const span = frameHeight(ratio)
      x += (0.5 - left - w * 0.5) * ratio * ((lead * span) / zoom)
      y += (0.5 - top - h * 0.5) * ((enter * span) / zoom)
    } else {
      const { left } = placement(ratio, detail)
      x += (lead * left * Math.min(ratio, 5.41)) / zoom
    }
  }
  // The ridge has its own approach to the corridor. Leave sky above the
  // Moon after both routes have set their lenses, keeping the low edge.
  const frame = { x, y, zoom }
  if (passage) moonView(frame, ratio, sky, passage)
  const world = viewfinder(frame, ratio, inland)
  if (!lock)
    for (const e of events)
      if (e.glide && e.visitor != null) travel = paceBird(t - e.visitor, e.seed, world, travel)
  return { world, travel }
}

function optics(common, limit = 16384) {
  if (!common.uFocus[0]) return null
  const [width, height] = common.uPixels
  const [x, y, w, h] = common.uView
  const [gx, gy] = common.uGrain
  const step = 2 ** Math.max(3, Math.ceil(Math.log2((0.004 * height) / h)))
  const padding = Math.ceil((0.017 * height) / (h * step)) * step
  const fit = (size, offset) => {
    const edge = padding + (offset % step)
    const extent = Math.min(limit, Math.ceil((size + edge + padding) / step) * step)
    const before =
      extent < size + edge + padding ? Math.max(0, Math.floor((extent - size) / 2)) : edge
    return [extent, before, (extent - size) * 0.5 - before]
  }
  const [fw, left, dx] = fit(width, gx)
  const [fh, bottom, dy] = fit(height, gy)
  return {
    uBorder: [left, bottom],
    uFilm: [common.uFilm[0] - left, common.uFilm[1] - bottom, ...common.uFilm.slice(2)],
    uPixels: [fw, fh],
    uView: [x + (w * dx) / width, y - (h * dy) / height, (w * fw) / width, (h * fh) / height],
    uGrain: [gx - left, gy - bottom],
  }
}

export { compose, optics }
