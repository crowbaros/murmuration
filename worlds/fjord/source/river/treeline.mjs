import { random, hash, sun, ease, mix, hill } from './weather.mjs'

function grove(at, seed) {
  const r = random(seed, 689)
  return {
    at,
    seed,
    side: r() > 0.5 ? 1 : -1,
    stride: r(0.91, 1.19),
    depth: r(8.17, 9.83),
    cross: r(2.32, 3.23),
    pan: r(-0.087, 0.087),
  }
}

function approach(events, t, cue, lock) {
  if (lock) return cue?.grove ? { ...cue.grove, time: 0, fixed: true } : null
  for (const event of events) {
    const site = event.grove
    if (
      !site ||
      (cue && !event.cue && Math.abs(site.at - (cue.cove?.at ?? cue.at)) < (cue.cove ? 155 : 114))
    )
      continue
    const time = (t - site.at) / site.stride
    if (time > -62 && time < 62) return { ...site, time, fixed: false }
  }
  return null
}

function throughTrees(site, sweep) {
  const { time: q, side, depth, cross, pan } = site
  const track = hill(q, -62, -35, 36, 62)
  const low = hill(q, -35, -3.6, 4.27, 36)
  const slide = Math.tanh(q / 17.63)
  const lean = 2 * ease(-40, 42, q) - 1
  const x = -0.122 + pan + side * (0.093 * slide - 0.041 * lean)
  const y = 0.553 - 0.098 * low - 0.035 * lean
  const zoom = 1.072 + 0.224 * ease(-27.5, 34.1, q)
  const east = side * (cross * slide + 2.592 * ease(-3.76, 19.31, q))
  const north = 7.14 * lean + 5.74 * ease(-2.7, 19.6, q)
  const travel = [east, north, mix(26.55, depth, low) - 5.3, 0]
  return {
    x: mix(sweep.x, x, track),
    y: mix(sweep.y, y, track),
    zoom: mix(sweep.zoom, zoom, track),
    travel: travel.map((v, k) => mix(sweep.travel[k], v, track)),
  }
}

const stands = new Map()

function forest(seed) {
  if (stands.has(seed)) return stands.get(seed)
  const r = random(seed, 707)
  const result = []
  const clear = r(-0.052, -0.032)
  const flip = r() > 0.5 ? 1 : -1
  function tree(x, y, h) {
    const spin = r(0, sun)
    result.push({
      type: Math.floor(r(0, 5)),
      uRoot: [x + clear * y, y, r(-0.69, 0.11), h],
      uSprig: [Math.cos(spin), Math.sin(spin), r(1.03, 1.21), r(0, sun)],
    })
  }
  tree(flip * r(5.21, 5.83), r(25.18, 27.38), r(16.53, 17.72))
  tree(-flip * r(3.16, 4.16), r(27.01, 29.51), r(13.78, 14.93))
  tree(-flip * r(7.37, 7.92), r(18.53, 20.94), r(17.68, 19.45))
  for (const [row, y, limit] of [
    [0, 21, 23],
    [1, 29, 33],
    [2, 37, 42],
    [3, 44, 49],
  ]) {
    let x = -limit - r(-1.9, 1.46)
    while (x < limit) {
      const centre = Math.abs(x)
      const height = r(11.56, 16.85) - 0.62 * row
      const edge = ease(2.24, 0.237 * y + 2.31, centre)
      const crown = mix(r(9.79, 11.82), height, edge)
      if (centre > 6.8 || row > 0) tree(x, y + r(-2.41, 2.62), crown)
      x += r(2.22, 3.79)
    }
  }
  result.sort((a, b) => b.uRoot[1] - a.uRoot[1])
  if (stands.size >= 10) stands.clear()
  stands.set(seed, result)
  return result
}

function treetops(site, common) {
  if (!site || site.time < -34 || site.time > 36) return []
  const {
    uView: [cx, cy, w, h],
    uTravel: [east, north, rise],
  } = common
  const out = []
  for (const tree of forest(site.seed)) {
    const [x, y, base, height] = tree.uRoot
    const ground = base - (site.fixed ? site.depth - 5.3 : 0)
    const span = height * 0.51
    const top = ground + 1.09 * height
    const depth = y - north
    const edge = cx + (Math.sign(2.85 * (x - east) - cx * depth) * w) / 2
    if (Math.abs(2.85 * (x - east) - cx * depth) > 0.5 * w * depth + span * Math.hypot(2.85, edge))
      continue
    const bottom = cy + h / 2
    if (2.85 * (5.3 + rise - top) > (bottom - 0.786) * depth + Math.abs(bottom - 0.786) * span)
      continue
    out.push({ ...tree, uRoot: [x, y, ground, height] })
  }
  return out
}

function excursion(at, gap, seed, weather) {
  const r = random(seed, 7004)
  if (gap < 184 || weather.squall > 0.83 || r() > 0.284 + 0.195 * weather.clearing) return
  return grove(at + Math.min(gap * r(0.47, 0.551), 149), hash(seed, 2927))
}

function ascent(site, t) {
  const r = random(site.seed, 508)
  const { seed, stride, side, depth, fixed } = site
  const time = t - site.at
  if (time < -16 || time > 38) return []
  const first = r(-10.61, -7.28) * stride
  const count = Math.floor(r(1.5, 4.43))
  const last = r(1.66, 4.32)
  const speed = r(9.19, 10.8)
  const plan = []
  for (let i = 0; i < count; i++) {
    const v = random(seed, 609 + i)
    const offset = first + i * 1.368 + v(-0.19, 0.19) + (i === count - 1 && count > 1 ? last : 0)
    const q = time - offset
    if (q < -2 || q > 33) continue
    const span = v(0.486, 0.564)
    const phase = v(0, sun)
    const bearing = v(-0.343, 0.343)
    const drift = v(-0.25, 0.29)
    const turn = side * (i % 2 === 0 ? 1 : -1)
    const arch = v(2.1, 3.44)
    const aim = v(0.92, 1.29)
    const origin = fixed ? depth - 5.3 : 0
    function path(u) {
      const y = u * speed
      const fall = Math.log1p(Math.exp((y - 19.66) / 4.3)) * 4.3
      const z =
        8.28 +
        (depth - 8.28) * 0.49 -
        3.62 +
        0.462 * y -
        0.415 * fall +
        drift +
        0.21 * Math.sin(u * 1.766 + phase)
      const landing = (1 - ease(-4.61, 18.2, y)) * turn * arch
      const steer = ease(35.24, 78.26, y)
      const curve = (bearing * y + Math.sin(u * 0.547 + phase) * 7.51) * steer
      const x = -0.043 * y + landing + curve + 0.263 * Math.cos(0.61 * u + phase)
      const altitude = z + steer * (3.71 * Math.sin(0.51 * u + phase) + aim * 0.082 * y)
      return [x, y, altitude - origin]
    }
    const coast = ease(1.22, 2.89, q)
    const trim = ease(-0.24, 0.72, Math.cos(q * 0.989 + phase * 2))
    const power = mix(0.918, 0.031 + 0.682 * trim, coast)
    plan.push({ path, q, span, phase, tempo: v(0.94, 1.057), power })
  }
  return plan
}
export { grove, approach, throughTrees, treetops, excursion, ascent }
