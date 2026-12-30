import {
  clamp,
  mix,
  ease,
  hill,
  hash,
  random,
  sun,
  weatherLine,
  weatherAt,
  illumination,
  suspended,
} from './weather.mjs'
import { inletSky } from './calendar.mjs'
import { focusWater, brush, crosswind, encounter, onWater } from './crosswind.mjs'
import { divide, divideAt, thermalAt } from './divide.mjs'
import { gathering, gatheringAt, frontBands } from './gathering.mjs'
import { falls, alongRiver, riverEye, liftTime } from './falls.mjs'
import { shoreAt } from './promontory.mjs'
import { families } from './kin.mjs'
import { compose } from './director.mjs'
import { stillLane, greatFlight, gazeFlight } from './framing.mjs'
import { throughEyes } from './inspection.mjs'
import { fromStone, linger } from './lookout.mjs'
import { lastBird, alone, tide } from './last.mjs'
import { diveTime, followTurn, narrows, visitNarrows, straitAt, reachAt } from './narrows.mjs'
import { channel, inletVisit, coveAt, shoals } from './cove.mjs'
import { approach, excursion, grove, treetops } from './treeline.mjs'

const spacing = 207.71
function horizonTime(i) {
  const broad = 138 * (weatherLine(i, 21.73, 823) - 0.5)
  const local = 103 * (weatherLine(i, 9.47, 602) - 0.5)
  return i * spacing + broad + local + random(i, 49)(-31.5, 31.5)
}

const archive = new Map()
const motifs = {
  free: 0,
  great: 1,
  plume: 2,
  passage: 3,
  still: 4,
  eclipse: 5,
  inversion: 6,
  leviathan: 7,
  awakening: 8,
}
const spectacles = [...Object.keys(motifs).filter((name) => name !== 'free'), 'last']
const names = Object.keys(motifs)
const leadTime = { encounter: 18.8, witness: -5.5, leviathan: 23.8, awakening: 22.4 }

function prospect(i) {
  const at = horizonTime(i)
  const sky = weatherAt(at)
  const r = random(i, 915)
  const seed = hash(i, 67)
  const energy = r() - 0.24 * sky.squall
  const favour = r()
  const moon = sky.moon > 0.54 && sky.y > 0.075 && sky.y < 0.283
  const signature = moon && favour < 0.74 ? 'eclipse' : favour > 0.674 ? 'passage' : 'great'
  const reflected = sky.gust < 0.68 && sky.squall < 0.4 && sky.night < 0.89
  const shape = reflected && r() < 0.49 ? 'inversion' : r() < 0.55 ? 'plume' : 'still'
  return { at, seed, energy, signature, shape, sky }
}

function principal(i, current) {
  if (current.sky.squall > 0.8) return false
  for (let j = i - 3; j <= i + 3; j++) {
    if (j === i) continue
    if (Math.abs(horizonTime(j) - current.at) >= 535) continue
    const other = prospect(j)
    if (other.energy > current.energy && other.sky.squall <= 0.8) return false
  }
  return true
}

function cloudbank({ sky, seed }) {
  if (sky.night >= 0.64 || sky.squall >= 0.56) return false
  if (sky.seaFog <= 0.12 && sky.clearing <= 0.2 && sky.cover <= 0.46) return false
  return random(seed, 492)() < 0.39
}

function inSunlight({ sky, seed }) {
  if (sky.night > 0.42 || sky.squall > 0.29 || sky.seaFog > 0.43) return false
  return sky.sun >= 0.21 && sky.cover < 0.77 && random(seed, 2370)() >= 0.48
}

function firstOpening(i, current, eligible, interval) {
  if (!eligible(current)) return false
  for (let j = i - 1; current.at - horizonTime(j) < interval; j--) {
    const other = prospect(j)
    if (eligible(other) && principal(j, other)) return false
  }
  return true
}

function figure(i, current, r) {
  const { sky, at, signature, shape } = current
  if (principal(i, current)) {
    if (firstOpening(i, current, cloudbank, 3133)) return 'leviathan'
    if (firstOpening(i, current, inSunlight, 5250)) return 'awakening'
    for (let j = i - 1; j >= i - 6; j--) {
      const last = prospect(j)
      if (at - last.at > 1260) break
      if (!principal(j, last)) continue
      if (last.signature !== signature) break
      if (signature === 'great') return 'passage'
      return 'great'
    }
    return signature
  }
  if (sky.squall > 0.72 || r() < 0.22 + sky.squall * 0.4) return 'free'
  const previous = prospect(i - 1)
  if (shape === previous.shape && !principal(i - 1, previous)) {
    if (shape !== 'plume') return 'plume'
    if (sky.gust < 0.68 && sky.squall < 0.4 && r() < 0.48) return 'inversion'
    return 'free'
  }
  return shape
}

function opportunity(i) {
  const start = horizonTime(i)
  const gap = horizonTime(i + 1) - start
  const centre = start + gap * 0.5
  return alone(centre, gap, hash(i, 67), weatherAt(centre))
}

function solitude(i) {
  const quiet = opportunity(i)
  if (!quiet) return
  for (let j = i - 1; quiet.at - horizonTime(j + 1) < 1380; j--) {
    const prior = opportunity(j)
    if (prior && quiet.at - prior.at < 1380) return
  }
  return quiet
}

function procession(i) {
  if (archive.has(i)) return archive.get(i)
  const current = prospect(i)
  const { at, seed, sky } = current
  const gap = horizonTime(i + 1) - at
  const r = random(seed, 319)
  let motif = figure(i, current, r)
  const prior = prospect(i - 1)
  const room = at - prior.at >= 164
  if (!room && motif === 'still') motif = 'free'
  const opening = sky.runoff > 0.34 && sky.squall < 0.22
  const likely = motif === 'free' ? 0.32 : motif === 'inversion' ? 0.12 : 0.2
  const meet = room && sky.squall < 0.72 && r() < likely + (opening ? 0.18 : 0)
  const delay = motif === 'free' && r() < 0.48 ? r(-14, -5) : r(14, 29)
  const visitor =
    motif === 'still'
      ? at + r(-0.32, 0.33)
      : meet && motif !== 'leviathan' && motif !== 'awakening'
        ? at + delay
        : null
  const shore = sky.wind + r(-0.42, 0.42) >= 0 ? 1 : -1
  const climb = sky.squall > 0.46 ? -0.92 : opening ? 0.95 : r(-0.8, 0.9)
  const habit = Math.floor(r(0, 6))
  const events = [{ at, seed, motif, visitor, scale: 1, anchor: true, shore, climb, habit }]
  if (motif === 'free' && visitor != null && random(seed, 5099)() < 0.61) events[0].glide = true
  const rest = r() < 0.24 + sky.squall * 0.3
  const count = Math.max(0, Math.round(gap / r(54, 99)) - (rest ? 2 : 1))
  const answer = r() < 0.48 + 0.21 * Math.abs(sky.wind)
  for (let j = 1; j <= count; j++) {
    const fraction = (j + r(-0.19, 0.2)) / (count + 1)
    const companion = j === 1 && answer
    const heading = companion || r() < 0.45 ? shore : -shore
    const size = Math.pow(r(), 1.37)
    const scale = companion ? 0.14 + size * 0.51 : 0.23 + 0.8 * size
    const course = companion ? (habit + 1) % 6 : Math.floor(r(0, 6))
    events.push({
      at: at + gap * fraction,
      seed: hash(seed, 125 + j),
      motif: 'free',
      visitor: null,
      scale,
      anchor: false,
      shore: heading,
      climb: companion ? -0.62 * climb : r(-1, 1),
      habit: course,
    })
  }
  const scout = random(seed, 940)
  const lift = at + clamp(gap * scout(0.485, 0.636), 96, 132)
  const ledge = weatherAt(lift)
  const likelyRest = 0.051 + 0.157 * ledge.clearing + 0.056 * (1 - ledge.gust)
  if (gap > 169 && ledge.squall < 0.443 && ledge.night < 0.827 && scout() < likelyRest) {
    const wait = scout(8.8, 21.63),
      approach = scout(12.3, 19.67)
    events[0].watch = {
      at: lift,
      seed: hash(seed, 407),
      wait,
      approach,
      depart: scout() > 0.173,
      arrive: scout() < 0.54,
    }
  }
  if (!events[0].watch && visitor == null) {
    const quiet = solitude(i)
    if (quiet) events[0].watch = quiet
    else {
      const site = excursion(at, gap, seed, ledge)
      if (site) events[0].grove = site
      else {
        const c = inletVisit(i, at, gap, seed, ledge)
        if (c) events[0].cove = c
        else {
          const course = visitNarrows(i, horizonTime)
          if (course) events[0].narrows = course
        }
      }
    }
  }
  if (archive.size > 24) archive.clear()
  archive.set(i, events)
  return events
}

const reach = 238

function scenes(t, cue) {
  const k = Math.floor(t / spacing)
  const focus = cue?.narrows ? cue.narrows.at + 90 * cue.narrows.stride : (cue?.cove?.at ?? cue?.at)
  const begin = cue?.narrows ? cue.narrows.at - reach : cue?.at - (cue?.gathering ? reach : 124)
  const release = cue?.gathering
    ? 107
    : cue?.narrows
      ? 151
      : cue?.watch?.last
        ? 112
        : cue?.cove
          ? 103
          : 69
  const list = []
  for (let j = k - 3; j <= k + 3; j++) {
    for (const entry of procession(j)) {
      let event = entry
      if (
        Math.abs(t - event.at) > reach &&
        !(event.watch?.last && Math.abs(t - event.watch.at) < reach)
      )
        continue
      if (event.anchor && event.motif === 'free' && event.visitor == null) {
        const front = gatheringAt(j, procession, horizonTime)
        if (front) event = { ...event, gathering: front }
      }
      if (cue?.falls) {
        const { at, duration } = cue.falls
        if (event.at > at - 259 && event.at < at + duration + 77) continue
      }
      if (cue?.crosswind) {
        const dt = event.at - cue.crosswind.at
        if (!event.anchor && dt >= 18) {
          list.push(event)
          continue
        }
        if (dt > -302 && dt < 112) continue
      }
      if (cue?.divide) {
        const { at, duration } = cue.divide
        if (event.at > at - 261 && event.at < at + duration + 89) {
          if (event.at < at - 38 || event.at > at + 74)
            list.push({
              at: event.at,
              seed: event.seed,
              scale: event.scale,
              anchor: event.anchor,
              shore: event.shore,
              habit: event.habit,
              climb: event.climb,
              visitor: null,
              motif: 'free',
            })
          continue
        }
      }
      if (cue?.gathering && event.at > begin && event.at < cue.at - 57 && !event.anchor) {
        list.push(event)
        continue
      }
      if (cue && event.at > begin && event.at < focus + release) continue
      if (event.watch && cue && Math.abs(event.watch.at - focus) < (event.watch.last ? 149 : 111))
        list.push({ ...event, watch: undefined })
      else list.push(event)
    }
  }
  if (cue && Math.abs(t - cue.at) <= reach) list.push(cue)
  return list
}

function visitors(event) {
  if (event.visitor == null) return []
  if (event.motif === 'still' || event.glide) return [[0, 0]]
  if (event.first)
    return [
      [0, 0],
      [1, 6],
      [2, 3.5],
    ]
  const r = random(event.seed, 370)
  const choice = r()
  const cast = [[0, 0]]
  if (choice < 0.27 || choice > 0.815) cast.push([1, r(5.6, 9.75)])
  if (choice > 0.57) cast.push([2, r(2.28, 4.58)])
  return cast
}

function screening(name, time, seed) {
  if (name === 'gaze' || name === 'catchlight' || name === 'answer')
    return { observe: name, seed: seed >>> 0 }
  if (name === 'falls') {
    const site = falls(time, seed >>> 0)
    return {
      at: time + 29,
      seed: site.seed,
      visitor: null,
      motif: 'free',
      cue: true,
      anchor: true,
      scale: 0.43,
      climb: 0.623,
      shore: site.side,
      habit: 3,
      falls: site,
    }
  }
  if (name === 'gathering') {
    const site = gathering(time + 40, seed >>> 0)
    return {
      at: site.at,
      seed: site.seed,
      motif: 'free',
      cue: true,
      anchor: true,
      scale: 1,
      shore: site.side,
      visitor: null,
      gathering: site,
    }
  }
  if (name === 'crosswind') {
    const site = crosswind(time + 58, seed >>> 0)
    return {
      at: time + 15,
      seed: site.seed,
      visitor: null,
      motif: 'free',
      cue: true,
      anchor: true,
      scale: 0.364,
      climb: -0.932,
      shore: site.side,
      habit: 1,
      crosswind: site,
    }
  }
  if (name === 'divide') {
    const site = divide(time, seed >>> 0)
    return {
      at: time + 24.6,
      seed: site.seed,
      visitor: null,
      motif: 'free',
      cue: true,
      anchor: true,
      scale: 0.438,
      climb: 0.926,
      shore: site.side,
      habit: 4,
      divide: site,
    }
  }
  if (name === 'last') {
    const at = time + 30.8
    return {
      motif: 'free',
      at,
      seed: seed >>> 0,
      scale: 0.27,
      visitor: null,
      cue: true,
      anchor: true,
      watch: lastBird(at, seed >>> 0),
    }
  }
  if (name === 'narrows') {
    const site = narrows(time, seed >>> 0)
    return {
      at: time + 45 * site.stride,
      seed: site.seed,
      visitor: null,
      motif: 'free',
      cue: true,
      anchor: true,
      scale: 0.386,
      climb: 0.916,
      shore: -site.side,
      habit: 4,
      narrows: site,
    }
  }
  if (name === 'cove') {
    const c = channel(time, seed >>> 0)
    const at = time + 42 * c.stride
    return {
      at: time + 19 * c.stride,
      seed: c.seed,
      visitor: null,
      motif: 'free',
      cue: true,
      anchor: true,
      scale: 0.168,
      climb: -0.68,
      shore: c.side,
      habit: 2,
      cove: { ...c, at },
    }
  }
  if (name === 'treeline') {
    const site = grove(time, seed >>> 0)
    const at = time + 30 * site.stride
    return {
      motif: 'free',
      at,
      seed: site.seed,
      visitor: null,
      anchor: true,
      cue: true,
      grove: { ...site, at },
      scale: 0.417,
      shore: site.side,
      habit: 3,
    }
  }
  const portrait = name === 'lookout' || name === 'profile'
  if (name === 'roost' || name === 'landing' || portrait) {
    const arrive = name === 'landing'
    const at = time + (portrait ? 34.6 : arrive ? 27.4 : 18.4)
    const watch = {
      at,
      seed: seed >>> 0,
      ...(portrait ? { lookout: time, profile: name === 'profile' } : {}),
      wait: portrait ? 43.1 : arrive ? 17.8 : 10.5,
      approach: arrive ? 17.8 : 10.6,
      depart: true,
      arrive,
    }
    return {
      motif: 'free',
      at,
      visitor: null,
      seed: seed >>> 0,
      scale: 0.176,
      anchor: true,
      cue: true,
      watch,
    }
  }
  if (name === 'alongside')
    return {
      motif: 'free',
      at: time - 11,
      visitor: time + 12,
      seed: seed >>> 0,
      scale: 0.3,
      anchor: true,
      cue: true,
      glide: true,
    }
  const witness = name === 'witness'
  const first = name === 'encounter'
  const motif = first ? 'great' : witness ? 'free' : name
  if (!Object.hasOwn(motifs, motif)) throw Error('Unknown event')
  const at = time + (leadTime[name] ?? 9.6)
  const visitor = witness ? time + 8.3 : first ? at + 15.5 : motif === 'still' ? at : null
  return { motif, at, visitor, seed: seed >>> 0, scale: 1, anchor: true, cue: true, first, witness }
}

function schools(t, event, motif, reduced) {
  if (event.gathering) return frontBands(t, event.gathering, reduced)
  const { at, seed, scale } = event
  const r = random(seed, 928)
  const f = motifs[motif]
  const centre = t - at
  const direction = event.shore ?? (event.first ? 1 : r() < 0.5 ? 1 : -1)
  const sky = weatherAt(at)
  const climb = event.climb ?? 0
  const vector = [climb, sky.wind, sky.gust, 0]
  const twist = r(0, sun)
  const depth = motif === 'awakening' ? r(345, 391) : f ? r(612, 725) : r(498, 1071)
  const lateral =
    motif === 'awakening'
      ? r(10.83, 12.08)
      : motif === 'leviathan'
        ? r(10.73, 13.26)
        : r(12.8, 22.7) * (f && f !== 2 ? 0.84 : 1)
  const emergence = f !== 0
  const density = 1 - 0.58 * sky.squall
  const count =
    f === 5
      ? Math.round(r(12300, 18500))
      : f === 4
        ? Math.round(r(11870, 19600))
        : f === 6
          ? Math.round(r(13860, 18990))
          : f === 3
            ? Math.round(r(25500, 31500))
            : emergence
              ? 38170
              : Math.round(r(4930, 29010) * scale * density)
  const bands = []
  function add(
    local,
    number,
    distance,
    speed,
    sign,
    style,
    pulse,
    half,
    height,
    level,
    kind,
    variant
  ) {
    const uSeed = [r(1, 100), r(3, 86), r(0, sun), r(0.85, 1.13)]
    if (Math.abs(local * speed) > 1.07 * distance + 525) return
    bands.push({
      number,
      uBand: [local, distance, speed, sign],
      uShape: [style, pulse, half, height],
      uWind: [level, kind, variant, reduced ? 0.55 : 1],
      uSeed,
      uFlow: kind === 1 ? [event.first ? -1 : 0, sky.wind, sky.gust, 0] : vector,
    })
  }
  const style = event.habit ?? Math.floor(r(0, 6))
  const reach = emergence ? r(107, 159) : r(78, 173) * Math.sqrt(scale)
  const size = r(0.67, 1.3)
  const level = f
    ? r(0.297, 0.37)
    : clamp(r(0.18, 0.505) + 0.078 * climb - 0.064 * sky.squall, 0.138, 0.53)
  const variant = r()
  add(centre, count, depth, lateral, direction, style, twist, reach, size, level, f, variant)
  if (f === 3 && centre > -45 && centre < 12.6) {
    const stage = random(seed, 854)
    const count = Math.floor(stage(1460, 2385))
    const crossing = stage(10.21, 13.6)
    const roll = stage(-1, 1)
    bands.push({
      number: count,
      uBand: [centre, 104, crossing, direction],
      uShape: [style, twist, reach, size],
      uWind: [level, 3, variant, 1],
      uSeed: [stage(2, 98), stage(7, 76), stage(0.1, sun), stage(0.91, 1.05)],
      uFlow: [roll, sky.wind, sky.gust, 2],
    })
  }
  if (f === 4 && Math.abs(centre) < 17) {
    const flock = random(seed, 386)
    bands.push({
      number: Math.floor(flock(279, 473)),
      uBand: [centre, 132, flock(10.53, 14.92), direction],
      uShape: [style, twist, reach, size],
      uWind: [level, 4, variant, 1],
      uSeed: [flock(2, 97), flock(6, 66), flock(0.3, sun), flock(0.94, 1.12)],
      uFlow: [climb, sky.wind, sky.gust, 3],
    })
  }
  if (f === 5 && centre > -19 && centre < 30) {
    const rise = random(seed, 536)
    bands.push({
      number: Math.floor(rise(39, 72)),
      uBand: [centre, 111, rise(10.47, 14.43), direction],
      uShape: [style, twist, reach, size],
      uWind: [level, 5, variant, 1],
      uSeed: [rise(2, 96), rise(7, 79), rise(0.33, sun), rise(0.93, 1.086)],
      uFlow: [climb, sky.wind, sky.gust, 4],
    })
  }
  if (f === 6 && bands.length && centre > -14 && centre < 14) {
    bands.push({ ...bands[0], uFlow: [climb, sky.wind, sky.gust, 1] })
  }
  if (r() < 0.63 && !reduced && f !== 5 && f !== 6 && f !== 4) {
    const delay = r() < 0.45 ? r(10, 24) : r(-28, -12)
    const sign = r() < 0.54 ? -direction : direction
    const n = Math.floor(r(406, 7120) * scale)
    add(
      centre - delay,
      n,
      r(930, 1310),
      r(17, 24),
      sign,
      Math.floor(r(0, 6)),
      twist + r(1, 4),
      r(58, 128),
      r(0.34, 0.88),
      r(0.137, 0.31),
      0,
      r()
    )
  }
  if (r() < 0.67 && sky.squall < 0.92 && f !== 4 && f !== 6) {
    const dt = r(9, 22)
    add(
      centre - dt,
      Math.floor(r(18, 465)),
      depth * 0.765,
      lateral * 1.06,
      direction,
      2,
      twist + 0.72,
      r(34, 90),
      0.51,
      r(0.24, 0.43),
      0,
      r()
    )
  }
  return bands
}

function strays(t) {
  const a = Math.floor(t / 28.6)
  const list = []
  for (let j = a - 3; j <= a + 3; j++) {
    const r = random(j, 273)
    const u = t - j * 28.6 - r(-12.31, 12.31)
    const depth = r(321, 636)
    const speed = r(12, 21)
    if (Math.abs(u * speed) > depth * 1.05 + 210) continue
    list.push({
      number: Math.floor(r(3, 18)),
      uBand: [u, depth, speed, r() > 0.56 ? 1 : -1],
      uShape: [6, r(0, sun), r(24, 86), r(0.47, 0.72)],
      uWind: [r(0.17, 0.57), 0, r(), 1],
      uFlow: [0, 0, 0.4, 0],
      uSeed: [r(1, 97), r(1, 87), r(0, sun), r(0.8, 1.26)],
    })
  }
  return list
}

// The old coastal move can centre on the Moon. Keep the same slow pan
// across the far ridge when the real Moon is outside the composition.
function moonGuide(sky) {
  const inReach = hill(sky.x, -0.84, -0.51, 0.51, 0.84) * hill(sky.y, -0.04, 0.1, 0.37, 0.53)
  const weight = inReach * ease(0.08, 0.43, sky.moon)
  return {
    ...sky,
    moon: sky.moon * inReach,
    x: mix(0.16, sky.x, weight),
    y: mix(0.278, sky.y, weight),
  }
}

function plan(t, width, height, options, cameraOnly) {
  const wall = options.wall || [0, 0, width, height, width, height]
  const [left, top, w, h, span, rise] = wall
  const aspect = span / rise
  const reduced = !!options.reduced
  const exclude = options.exclude
  const natural =
    reduced ||
    !!options.natural ||
    (exclude?.length === spectacles.length && spectacles.every((name) => exclude.includes(name)))
  let requested = options.cue
  if (requested && exclude) {
    const name = requested.observe ? 'awakening' : requested.watch?.last ? 'last' : requested.motif
    if (exclude.includes(name)) requested = null
  }
  // Camera moves and the Stillness can retime the air, never the ephemeris.
  const calendar = options.observer && !requested ? inletSky(t, options.observer) : null
  const observe = requested?.observe
  // A suppressed cue must not reserve the sky or stage its own follow-up passes.
  const spectacle = requested && (requested.motif !== 'free' || requested.watch?.last)
  const cue = observe || (natural && spectacle) ? null : requested
  const fixed = options.locked || reduced
  const pursuit = reduced
    ? null
    : encounter(t, cue, fixed, Math.floor(t / spacing), procession, horizonTime)
  t = onWater(pursuit, t)
  if (pursuit) pursuit.time = t - pursuit.at
  const upland = divideAt(t, Math.floor(t / spacing), cue, fixed, procession, horizonTime)
  const river = alongRiver(t, Math.floor(t / spacing), cue, fixed, procession, horizonTime)
  if (river && !reduced) {
    t = liftTime(river, t)
    river.time = t - river.at
  }
  const events = scenes(t, cue).map((e) => {
    // Leave the original opportunities and their seeds alone. An omitted
    // figure becomes ordinary flight, never a second draw from the score.
    const motif =
      natural ||
      exclude?.includes(e.motif) ||
      (calendar && e.motif === 'eclipse') ||
      river?.fixed ||
      pursuit?.fixed ||
      (upland?.fixed && e.motif === 'inversion')
        ? 'free'
        : e.motif
    const skipVisitor = reduced || river?.fixed || pursuit?.fixed || motif !== e.motif
    const event = { ...e, motif, visitor: skipVisitor ? null : e.visitor }
    if (e.watch?.last && (natural || exclude?.includes('last'))) delete event.watch
    return event
  })
  const strait = straitAt(events, t, cue, fixed)
  t = followTurn(strait, t)
  if (strait) strait.time = (t - strait.at) / strait.stride
  const stoppage = events.find((e) => e.motif === 'still' && Math.abs(t - e.at) < 30)
  const hold = stoppage
    ? { time: t - stoppage.at, seed: stoppage.seed, locked: !!options.locked }
    : null
  const air = hold ? stoppage.at + suspended(hold.time) : t
  const sky = weatherAt(air, options.weather, calendar)
  if (!calendar) {
    sky.x = mix(-0.043 + 0.15 * sky.x, sky.x, ease(0.59, 1.54, aspect))
    sky.y = Math.max(0.147, sky.y)
    sky.x = Math.max(0.175 * ease(2.52, 3.08, aspect) * (1 - ease(4.2, 4.92, aspect)), sky.x)
  }
  const guide = calendar ? moonGuide(sky) : sky
  // Only the inspection lens takes its framing from a particular flock.
  // The second ray of a water pixel usually needs no birds or lighting.
  const skipBirds = cameraOnly && !observe
  let flocks = skipBirds ? [] : strays(air)
  const passes = []
  let eclipse = 0,
    umbra = 0,
    inversion = [0, 0, 0, 0]
  let gate = null,
    breach = [0, 0, 0, 0],
    shaft = [0, 0, 0, 0]
  for (const event of skipBirds ? [] : events) {
    const { motif, at, visitor, seed } = event
    if (motif === 'passage' && Math.abs(t - at) < 16) {
      gate = { seed, time: t - at, locked: !!options.locked }
      // Give the water, mist and passing wings one change of light. At
      // night only scattered skylight and the visible Moon can fill the gap.
      const day = calendar ? 0.14 + 0.36 * sky.sun : 1
      const light = mix(day, 0.046 + 0.211 * sky.moon, ease(0.32, 0.89, sky.night))
      shaft = [
        hill(t - at, -10, -2.7, 3.8, 12.1),
        light * hill(t - at, -5.8, 1.63, 6.3, 15.8),
        t - at,
        random(seed, 826)(),
      ]
    }
    if (motif === 'eclipse') {
      eclipse = Math.max(eclipse, hill(t - at, -58, -10, 10, 62))
      umbra = Math.max(umbra, hill(t - at, -4.3, 0.54, 1.13, 5.94))
    }
    if (motif === 'leviathan' && Math.abs(t - at) < 39) {
      const q = t - at
      breach = [
        q,
        hill(q, -34, -5, 4, 37),
        event.shore ?? (random(seed, 928)() < 0.5 ? 1 : -1),
        random(seed, 638)(),
      ]
    }
    if (motif === 'inversion' && Math.abs(t - at) < 14)
      inversion = [
        t - at,
        hill(t - at, -14, -6, 7, 14),
        event.shore ?? (random(seed, 928)() < 0.5 ? 1 : -1),
        random(seed, 339)(0, sun),
      ]
    flocks.push(...schools(motif === 'still' ? t : air, event, motif, reduced))
    if (visitor != null) {
      for (const [role, lead] of visitors(event)) {
        const q = t - visitor + lead
        if (event.glide) {
          if (Math.abs(q) < 15) passes.push({ q, seed, role, glide: true })
          continue
        }
        if (q > (role ? -24 : -26) && q < (role ? 11 : 8))
          passes.push({ q, seed, role, exact: !!event.first, still: motif === 'still' })
      }
    }
  }
  // Gentle viewing keeps the requested perched crow, even for The Last Bird.
  const directed = reduced ? requested?.watch : cue?.watch
  let finale = null
  let silence = 0
  if (!reduced) {
    const waves = []
    for (const e of events) {
      const view = e.watch
      if (!view?.last || (fixed && !e.cue)) continue
      const q = t - view.at
      const hold = view.last.silence
      if (q > -54 && q < 91) finale = view
      if (skipBirds) continue
      silence = Math.max(silence, hill(q, -32, -14, hold + 6, hold + 32))
      flocks =
        silence >= 1
          ? []
          : flocks.filter((band) => {
              const centre = q - band.uBand[0]
              return centre < -84 || centre > 96
            })
      waves.push(...tide(t, view))
    }
    flocks.push(...waves)
  }
  const current = events.find((e) => {
    if (!e.watch || e.cue) return false
    const { at, wait, approach } = e.watch
    return t >= at - wait - approach && t < at + approach + (e.watch.last?.release ?? 3.2) + 0.8
  })?.watch
  let visit = fixed ? null : (current ?? null)
  if (
    directed &&
    (fixed || t <= directed.at + directed.approach + (directed.last?.release ?? 3.2) + 0.8)
  ) {
    visit =
      fixed && !reduced && current && t > directed.at + 24
        ? { ...current, site: directed.seed, arrive: true, depart: true }
        : directed
  }
  const rest = current && (visit === current || visit?.site != null) ? linger(t, current) : null
  const portraitLens = rest && !fixed ? rest.lens : fromStone(t, directed, fixed)
  const groups = families(air, events, cue, reduced).filter(
    (g) => !pursuit || Math.abs(g.at - pursuit.at) >= 18
  )
  const coast = shoreAt(t, Math.floor(t / spacing), cue, fixed, procession, horizonTime, {
    natural,
    exclude,
  })
  const cove = coveAt(events, t, cue, fixed)
  const site = approach(events, t, cue, fixed)
  const { world: wide, travel } = compose(
    t,
    span,
    rise,
    {
      ...options,
      natural,
      aspect,
      site,
      finale,
      cove,
      strait,
      divide: upland,
      pursuit,
      river,
      coast,
      portraitLens,
    },
    guide,
    events,
    groups
  )
  const shallows = shoals(cove, air)
  const inlet = reachAt(strait, travel, sky)
  let world = wide
  const shore = portraitLens?.fixed && options.portrait ? world : null
  let framed = false
  if (hold && !skipBirds) {
    hold.frame =
      shore ?? compose(stoppage.at, span, rise, { ...options, aspect }, guide, [stoppage]).world
    hold.lane = stillLane(options.portrait, aspect)
    const { across, down, scale } = hold.lane
    const shifted = across !== 0 || down !== 0 || scale < 1
    hold.weight = hill(hold.time, -13.96, -7.62, 7.38, 13.87)
    hold.solo = hill(t - stoppage.visitor, -15.2, -10.41, 3.86, 6.54)
    framed = shifted && (hold.weight > 0 || hold.solo > 0)
  }
  const scale = clamp(aspect * 0.701, 0.23, 1)
  for (const band of flocks) {
    const kind = band.uWind[1]
    if (kind === 1) {
      const { offset, spread, altitude } = greatFlight(
        options.portrait,
        aspect,
        band.uBand[3],
        shore
      )
      band.uShape[2] = offset
      band.uShape[3] = spread
      band.uWind[0] = altitude
      if (options.portrait && (offset !== 0 || spread !== 1 || altitude !== 0.379)) framed = true
    }
    if (kind === motifs.awakening) {
      const turn = !fixed && options.portrait && events.find((e) => e.motif === 'awakening')
      const reference = turn
        ? compose(turn.at, span, rise, { ...options, aspect }, sky, [turn]).world
        : world
      const gaze = gazeFlight(options.portrait, aspect, reference, portraitLens?.fixed)
      band.uShape[3] = gaze?.spread ?? 0
      if (gaze) {
        band.uShape[2] = gaze.offset
        band.uWind[0] = gaze.altitude
        framed = true
      }
      band.uFlockView = [0, 0, 0, 0]
      if (observe && !fixed) {
        const camera = throughEyes(band, options.portrait, wide, observe)
        if (camera) {
          world = camera.world
          band.uFlockView = [camera.count, wide[0], wide[2], wide[3]]
          if (options.portrait) framed = true
        }
      }
    }
    if (kind === 1 || kind === 2 || kind === 7)
      band.number = Math.round(band.number * Math.pow(scale, 0.51))
  }
  const lens = { ...inlet, uWorld: world, uTravel: travel, uShallows: shallows }
  if (cameraOnly) return lens
  const view = [
    world[0] + world[2] * ((left + 0.5 * w) / span - 0.5),
    world[1] + world[3] * ((top + 0.5 * h) / rise - 0.5),
    (world[2] * w) / span,
    (world[3] * h) / rise,
  ]
  const factor = Math.min(
    width / w,
    height / h,
    (options.limit || 16384) / Math.max(span, rise),
    Math.sqrt(26600000 / (span * rise))
  )
  const buffer = [Math.max(1, Math.round(span * factor)), Math.max(1, Math.round(rise * factor))]
  const film = [
    (width * left) / w,
    (height * (rise - top - h)) / h,
    (width * span) / w,
    (height * rise) / h,
  ]
  const quiet = hold ? hill(hold.time, -9.7, -1.83, 2.67, 10.1) : 0
  const riding = !fixed && passes.find((p) => p.glide)
  const spray =
    river?.witness && !reduced
      ? hill(river.time - river.turn, -0.387, -0.095, 0.119, 0.418) * (fixed ? 0.0037 : 0.0064)
      : 0
  const witness = !fixed && passes.find((p) => p.exact && p.role === 0)
  const portrait = witness ? hill(witness.q, -3.4, -0.69, 0.47, 3.6) * 0.0026 : 0
  const focus = riding ? hill(riding.q, -5.09, -1.61, 1.02, 5.31) * 0.00673 : 0
  const depth = pursuit && !fixed ? 0.0047 * hill(pursuit.time, -16, -5, 5, 16) : 0
  const slip =
    upland && !upland.fixed && upland.catchUp != null && !reduced
      ? 0.00367 * hill(upland.time - upland.catchUp, -4.83, -1.368, 1.26, 4.614)
      : 0
  const bank =
    strait && !fixed
      ? hill(t - diveTime(strait), -1.91, 1.41, 2.38, 5.56) *
        mix(0.0021, 0.0046, ease(0.57, 1.71, aspect))
      : 0
  const within = inlet.uStrait[3] !== 0
  const skim = within
    ? [world[0], 0.978, world[2] + 0.2, 0.571]
    : [world[0], 0.927, world[2] + 0.084, 0.326]
  const mirror = within
    ? [0.74, 0.59]
    : shallows[0]
      ? [1 + 0.181 / Math.max(0.5, aspect), 0.68]
      : null
  const mirrorPixels = buffer.map((extent, i) => {
    if (mirror) return Math.ceil(extent * mirror[i])
    // Leave equal margins around the bird at the main view's texel pitch.
    // Four successive 2× reductions must average entire pairs. Grow by
    // 16 on each side so a change of lens never shifts the sample grid.
    const pitch = world[i + 2] / extent
    const pixels = 32 * Math.ceil(skim[i + 2] / (32 * pitch))
    skim[i + 2] = pitch * pixels
    return pixels
  })
  if (options.weather) {
    // Keep each band's membership and path seed stable as the wind turns.
    for (const band of flocks) {
      if (band.uShape[0] === 7) continue // The Last Bird uses these lanes for phase.
      band.uFlow[1] = sky.wind
      band.uFlow[2] = sky.gust
    }
  }
  const common = {
    ...lens,
    ...brush(pursuit),
    uFalls: river ? riverEye(river, river.time, aspect) : [0, 0, 0, 0],
    uWaterFocus: focusWater(pursuit, travel),
    ...thermalAt(upland, t, sky),
    uSkim: skim,
    uMirrorPixels: mirrorPixels,
    uFocus: [
      Math.max(quiet * 0.0054, focus, portrait, bank, slip, depth, spray) * world[3],
      bank > 0 ? 1 : 0,
    ],
    uStill: quiet,
    uSilence: silence,
    uShaft: shaft,
    uBreach: breach,
    uInversion: inversion,
    uFilm: film,
    uView: view,
    uPixels: [width, height],
    uBuffer: buffer,
    uGrain: film.slice(0, 2).map(Math.round),
    ...illumination(air, reduced, options.dim, sky, eclipse, umbra, calendar),
  }
  return {
    common,
    framed,
    flocks,
    passes,
    events,
    visit,
    rest,
    portraitLens,
    gate,
    hold,
    groups,
    coast: coast && coast.time >= 0 ? coast : null,
    pursuit,
    river: reduced ? null : river,
    crossing: upland && !reduced ? upland : null,
    reach: strait && !reduced ? { site: strait, time: t } : null,
    skimming: cove && !reduced ? { site: cove, time: t } : null,
    trees: treetops(site, common),
    ascent: site && !reduced ? { site, time: t } : null,
  }
}

function score(t, width, height, options = {}) {
  return plan(t, width, height, options, false)
}

// Estimate how far the ray moves across the inlet in 1/20 of a world
// second. A shared shot must give the same answer after a seek, on every
// tile of a panorama and at any display cadence.
function exposure(t, width, height, options = {}) {
  const frame = score(t, width, height, options)
  const c = frame.common
  const [x, y, w, h] = c.uWorld
  c.uWaveView = [0, 0, 0, 0]
  c.uWaveTravel = [0, 0, 0, 0]
  if (!options.locked && !options.reduced && y + h / 2 > 0.786) {
    const end = plan(t + 1 / 20, width, height, options, true)
    const [u, v, a, b] = end.uWorld
    const level = (f) => Math.max(0.31, 5.3 + f.uTravel[2]) - f.uShallows[0] * f.uShallows[3]
    const local = (f) => mix(f.uShallows[0], 1, f.uReachMist[1])
    c.uWaveView = [u - x, v - y, a / w - 1, b / h - 1]
    c.uWaveTravel = [
      end.uTravel[0] - c.uTravel[0],
      end.uTravel[1] - c.uTravel[1],
      level(end) - level(c),
      local(end) - local(c),
    ]
  }
  return frame
}

export { horizonTime, procession, screening, score, exposure, motifs, names }
