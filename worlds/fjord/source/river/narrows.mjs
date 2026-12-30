import { sun, clamp, hash, random, ease, hill, mix, weatherAt } from './weather.mjs'

const length = 180

function narrows(at, seed, room = 200) {
  const r = random(seed, 8361)
  return {
    at,
    seed,
    side: r() < 0.5 ? 1 : -1,
    stride: Math.min(room / length, r(0.91, 1.098)),
    altitude: r(2.8, 8.7),
    track: r(-3.6, 4.1),
    elevation: r(58, 71),
    lean: r(-0.182, 0.188),
    turn: r(-0.53, 0.53),
    arc: r(-12, 18),
    glow: r(0.16, 0.68),
    finish: r(-0.29, 0.37),
    rate: r(0.083, 0.192),
  }
}

function visitNarrows(i, when) {
  function draw(j) {
    const start = when(j)
    const span = when(j + 1) - start
    if (span < 207) return 1
    const sky = weatherAt(start + span * 0.591)
    if (sky.squall > 0.784) return 1
    const r = random(hash(j, 67), 1359)
    return r() / (0.36 + 0.29 * sky.seaFog + 0.19 * sky.clearing + 0.16 * sky.sun)
  }
  const drawHere = draw(i)
  if (drawHere >= 1) return
  for (let j = i - 5; j <= i + 5; j++) {
    if (j !== i && Math.abs(when(j) - when(i)) < 986 && draw(j) < drawHere) return
  }
  const start = when(i) + 25
  return narrows(start, hash(i, 3592), when(i + 1) - start - 34)
}

function straitAt(events, t, cue, fixed) {
  if (fixed) {
    const site = cue?.narrows
    return site ? { ...site, time: (t - site.at) / site.stride, fixed: true } : null
  }
  for (const e of events) {
    const site = e.narrows
    if (!site) continue
    if (cue && !e.cue) {
      const focus = cue.cove?.at ?? cue.at
      if (site.at < focus + 136 && site.at + length * site.stride > cue.at - 111) continue
    }
    const time = (t - site.at) / site.stride
    if (time >= 0 && time < length) return { ...site, time, fixed: false }
  }
  return null
}

function coastAlong(stations, t) {
  if (t <= stations[0][0]) return stations[0][1]
  for (let i = 1; i < stations.length; i++) {
    const [b, y, v] = stations[i]
    if (t > b) continue
    const [a, x, u] = stations[i - 1]
    const r = (t - a) / (b - a)
    return mix(x, y, r * r * (3 - 2 * r)) + r * (1 - r) * (b - a) * ((1 - r) * u - r * v)
  }
  return stations.at(-1)[1]
}

function diveTime(site) {
  return site.at + (115.57 + site.turn * 0.94) * site.stride
}

function followTurn(site, t) {
  if (!site || site.fixed) return t
  const delta = t - diveTime(site) - 1.751
  if (Math.abs(delta) >= 26) return t
  const loss = ((1 - site.rate) * delta) / (1 + (delta / 3.23) ** 4) ** 0.25
  return t - loss * hill(delta, -26, -8.3, 7.9, 26)
}

function channelEye(site, q) {
  const { altitude, turn, side, track, arc, elevation } = site
  const retreat = -291 + arc
  const north = coastAlong(
    [
      [10, 0, 0],
      [25, -63, -9.7],
      [41, retreat + 53, -8.51],
      [54, retreat, 0],
      [82, -263 + 0.68 * arc, 1.513],
      [107, -215 + arc * 0.36, 2.427],
      [124, -164, 3.9],
      [143, -75, 4.33],
      [157, -19, 3.14],
      [167, 0, 0],
    ],
    q
  )
  const rush = 16.4 * (ease(111.3, 123.1, q) - 0.56 * ease(91, 112, q) - 0.44 * ease(123, 149, q))
  const east = coastAlong(
    [
      [5, 0, 0],
      [37, -28 + track * 4.31, 0.0],
      [59, -9 + track, 0.711],
      [80, 6.58 + track, 0.19],
      [110, track, -0.334],
      [129, -2.61 + track * 0.372, 0.221],
      [148, 1.83 + 0.411 * track, 0.069],
      [169, 0, 0],
    ],
    q
  )
  const level = coastAlong(
    [
      [0, 5.3, 0],
      [16, 27 + altitude, 2.94],
      [34, elevation, 0],
      [46, elevation - 3.13, -0.63],
      [65, 34 + altitude, -1.57],
      [83, 11.3 + altitude, -0.832],
      [106, altitude + 0.47, -0.115],
      [122, altitude * 0.742 + 0.77 - 0.59 * turn, 0],
      [147, 5.67 + altitude * 0.76, 0.268],
      [158, 8.1 + altitude * 0.73, 0],
      [176, 6, 0],
    ],
    q
  )
  return [side * east, north + rush, level - 5.3, 0]
}

function company(site) {
  const draw = random(site.seed, 2982)
  const count = Math.floor(draw(3.61, 7.27))
  const speed = draw(9.12, 9.942)
  const point = diveTime(site)
  return { count, speed, point, eye: channelEye(site, (point - site.at) / site.stride) }
}

function escortPosition(site, aspect) {
  const travel = channelEye(site, site.time)
  const { side, stride, at } = site
  const {
    speed,
    point,
    eye: [x, y, z],
  } = company(site)
  const u = site.time * stride - (point - at)
  const narrow = 1 - ease(0.47, 1.583, aspect)
  const session = hill(u, -8.41, -0.23, 4.5, 11.86)
  const clearance = 3.925 * u + 0.37 + 8.62 * narrow
  const trail = -0.19 - 3.193 * ease(0.94, 3.768, u)
  const course = -1.068 - 2.873 * Math.tanh(1.652 * (u - 1.891))
  const arc = mix(trail, course, narrow) * (1 - ease(3.032, 7.757, u))
  const climb = 1.47 * ease(1.48, 3.82, u)
  const dip = mix(z + climb, -2.65, ease(3.34, 10.42, u))
  travel[0] = mix(travel[0], x + side * arc, session)
  travel[1] = mix(travel[1], y + speed * u - clearance, session)
  travel[2] = mix(travel[2], dip, hill(u, -7.2, 0.11, 10.35, 19.78))
  return travel
}

function channelFrame(site, frame, aspect) {
  const { time: q, altitude, lean, side, turn, finish } = site
  const tall = 1 - ease(0.66, 1.57, aspect)
  if (site.fixed) return frame
  const drive = hill(q, 0, 24, 158, length)
  const sky = hill(q, 1, 29, 42, 73)
  const basin = hill(q, 58, 95, 123, 161)
  const wind = Math.sin(0.078 * q + turn)
  const x =
    side * (0.16 * wind * sky + lean * sky + 0.059 * Math.cos(0.127 * q + turn) * basin) +
    finish * ease(128, 161, q)
  const y = 0.526 - 0.217 * sky + 0.063 * basin + 0.017 * wind + 0.022 * turn
  const tilt = hill(q, 83, 102, 127, 146)
  const follow = hill(q, 102, 114, 125, 138)
  const zoom = 1.04 + 0.457 * sky + 0.087 * basin + 0.086 * tilt + 0.3 * ease(134, 164, q)
  const pair = hill(aspect, 2.63, 3.12, 4.17, 4.9)
  const vertical = hill(aspect, 0.82, 0.879, 0.957, 1.11)
  const mixed = hill(aspect, 1.89, 2.046, 2.131, 2.349)
  const followX = mix(0.071 + 0.153 * mixed, -0.258, pair)
  const target = mix(x, followX * side, follow)
  const travel = escortPosition(site, aspect)
  const crossing = hill(q, 0, 22, 166, length)
  return {
    x: mix(frame.x, target * (1 - 0.84 * tall), drive),
    y: mix(frame.y, y - (0.022 - 0.19 * vertical) * follow + altitude * 0.0021 * tilt, drive),
    zoom: mix(frame.zoom, 1 + (zoom - 1) * (1 - 0.71 * tall), drive),
    travel: travel.map((v, i) => mix(frame.travel[i], v, crossing)),
  }
}

function reachAt(site, travel, sky) {
  if (!site || (!site.fixed && (site.time < 23 || site.time >= 166))) {
    return { uStrait: [0, 0, 0, 0], uReachMist: [0, 0, 0, 0] }
  }
  const { side, time, glow, track, arc } = site
  const camera = site.fixed ? [side * track, -268 + arc, 0] : travel.slice(0, 3)
  const weight = site.fixed ? 1 : hill(time, 23, 53, 141, 166)
  const fog = clamp(
    0.36 * glow + 0.22 * sky.fog + 0.38 * sky.seaFog + 0.27 * sky.squall + 0.18 * sky.runoff
  )
  return { uStrait: [...camera, side], uReachMist: [fog, weight, 0, 0] }
}

function climbOut(site, t) {
  const { seed, side, stride, at } = site
  const r = random(seed, 1712)
  const count = Math.floor(r(3.8, 7.8))
  const through = at + stride * r(8.6, 13.7)
  const speed = r(8.7, 11.1)
  const distance = r(83, 136)
  const surge = r(-1, 1)
  const air = t - through
  const flock = []
  if (air < -24 || air >= 41) return flock
  for (let i = 0; i < count; i++) {
    const g = random(seed, 942 + i)
    const phase = g(0, sun)
    const lag = i * g(0.482, 0.59) + g(-0.092, 0.1)
    const spacing = (i % 2 ? 1 : -1) * (i + 1) * 3.45 + g(-0.89, 0.92)
    const height = g(-3.22, 2.71)
    const q = air - lag
    function path(u) {
      const x =
        side * (speed * u - 9.82 * Math.sin(0.272 * u + surge) + 3.27 * Math.sin(0.297 * u + phase))
      const y =
        distance +
        spacing +
        14.71 * Math.cos(0.297 * (u + lag) + surge) +
        1.78 * Math.cos(0.48 * u + phase) +
        1.62 * (u + lag)
      const z =
        10.6 +
        height +
        51 * ease(-16.2, 10.1, u) +
        64 * ease(5.3, 37, u) +
        2.67 * Math.sin(0.389 * u + phase)
      return [x, y, z]
    }
    flock.push({
      path,
      q,
      phase,
      tempo: g(0.88, 1.092),
      span: g(0.48, 0.552),
      opacity: ease(0, 4.6, t - at) * hill(air, -24, -17, 28, 41),
      power: 0.79 + 0.172 * Math.sin(0.71 * q + phase),
      witness: false,
    })
  }
  return flock
}

function upriver(site, t) {
  const { seed, side } = site
  const result = climbOut(site, t)
  const {
    count,
    point,
    speed,
    eye: [cx, cy, cz],
  } = company(site)
  const reach = t - point
  if (reach < -25 || reach >= 48) return result
  const base = cz + 5.3
  for (let i = 0; i < count; i++) {
    const g = random(seed, 1257 + i)
    const witness = i === 0
    const q = reach + (witness ? 0 : 2.84 + i * 1.137 + g(-0.133, 0.171))
    const phase = g(0, sun)
    const tempo = g(0.89, 1.087)
    const band = i % 2 ? 1 : -1
    const lane = band * g(1.2, 3.83)
    const climb = g(0.66, 2.35)
    const soar = g(14, 37)
    const rift = g(-0.133, 0.13)
    function path(u) {
      const y = cy + speed * u
      const bend = ease(2.1, 7.9, u)
      const coast = ease(10, 21, u)
      const wild = ease(15, 27, u)
      const turn =
        1.89 * Math.sin(0.61 * u + site.turn) +
        0.713 * Math.sin(0.93 * u + phase) +
        0.37 * site.turn
      const track = witness
        ? -1.68 - 3.76 * Math.tanh(1.57 * (u - 2.012)) + 1.534 * ease(1.775, 3.221, u)
        : lane + 1.087 * Math.sin(0.83 * u + phase)
      const near = mix(cx, 0, bend) + side * mix(track, turn + (witness ? 0 : 0.583 * lane), bend)
      const x =
        near +
        wild * (rift * (y + 24) + 13.56 * Math.sin(0.191 * u + phase) + side * (u - 21) * 3.43)
      const safe =
        1.17 + 0.281 * Math.sin(0.91 * u + phase) + 0.19 * Math.cos(1.21 * u + phase) + climb
      const glide =
        base + 0.97 + 2.43 * Math.tanh(0.897 * (u - 1.93)) + 0.159 * Math.sin(1.61 * u + 0.38)
      const high = base + 1.78 + climb + 2.53 * Math.cos(0.379 * u + phase)
      const z =
        mix(witness ? glide : high, safe, witness ? ease(3.31, 10.12, u) : ease(1.221, 6.7, u)) +
        (14.3 + site.altitude) * (1 - ease(-9.2, -0.06, u)) +
        (witness ? 3.1 : 1.71) * coast +
        soar * ease(15, 29.8, u) +
        0.123 * wild * (y - 35)
      return [x, y, z]
    }
    const stretch = hill(q, -0.72, 0.182, 2.68, 3.27)
    const climbNow = hill(q, 13.4, 16.82, 23.6, 27.8)
    const glide = 0.444 + 0.381 * Math.sin(1.28 * q + phase) + 0.125 * Math.sin(2.416 * q + phase)
    const effort = mix(
      mix(clamp(glide, 0.07, 1), 0.927, climbNow),
      witness ? 0.063 : 0.127,
      stretch
    )
    const opacity = hill(reach, -25, -18, 32, 48)
    result.push({
      path,
      q,
      phase,
      tempo,
      span: witness ? 0.551 : g(0.471, 0.553),
      power: effort,
      opacity,
      witness,
    })
  }
  return result
}

export {
  diveTime,
  followTurn,
  upriver,
  narrows,
  visitNarrows,
  straitAt,
  channelFrame,
  channelEye,
  coastAlong,
  reachAt,
}
