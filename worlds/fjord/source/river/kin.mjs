import { random, hash, weatherLine, weatherAt, mix, ease, hill, sun } from './weather.mjs'

const { sin, cos, abs, exp, max, tanh } = Math
const spacing = 38.157
const stagger = 0.584
const when = (i) => i * spacing + random(i, 7061)(-9, 10) + 41 * (weatherLine(i, 7.97, 6311) - 0.5)

function passage(at, seed, forced, heading) {
  const { wind, squall, gust, clearing } = weatherAt(at)
  const r = random(seed, 719)
  const kind = r()
  const course =
    forced ||
    (kind < 0.284 + gust * 0.19
      ? 'skim'
      : kind < 0.54 + 0.14 * clearing && squall < 0.53
        ? 'wheel'
        : kind < 0.795
          ? 'climb'
          : 'pair')
  const low = course === 'skim'
  const rising = course === 'wheel'
  const flock = course === 'pair' ? 1 + Math.floor(r(0, 2)) : Math.floor(r(1.78, 10.9))
  const count = forced
    ? Math.floor(r(4.6, 8.8))
    : Math.max(1, Math.round(flock * (1 - 0.48 * squall)))
  const sign = heading ?? (wind + r(-0.78, 0.78) > 0 ? 1 : -1)
  const speed = r(9.1, 13.82) + wind * sign * 1.9
  const depth = low ? r(112, 164) : rising ? r(147, 203) : r(99, 185)
  const strength = forced ? 0.758 : r(0.18, 0.61)
  const arc = r(0, sun)
  const level = low ? r(1.07, 1.84) : rising ? r(17, 26) : r(9, 21)
  return { at, seed, course, count, sign, speed, depth, level, strength, arc, gust, wind, clearing }
}

function families(t, events, cue, reduced) {
  const v = Math.floor(t / spacing)
  const groups = []
  const path = cue?.first ? { at: cue.at + 58.91, seed: hash(cue.seed, 36), type: 'skim' } : null
  for (let i = v - 2; i <= v + 2; i++) {
    const at = when(i)
    const q = t - at
    if (abs(q) > 39 || (path && abs(at - path.at) < 39)) continue
    if (
      events.some(
        (e) =>
          (e.motif !== 'free' && abs(e.at - at) < 43) ||
          (e.visitor != null && abs(e.visitor - at) < 31) ||
          (e.watch && abs(e.watch.at - at) < (e.watch.last ? 88 : 57)) ||
          (e.anchor && e.motif === 'free' && abs(e.at - at) < 14)
      )
    )
      continue
    const seed = hash(i, 1338)
    const group = passage(at, seed)
    if (reduced) group.depth += 68
    groups.push({ ...group, q })
  }
  if (path && abs(t - path.at) < 39) {
    const group = passage(path.at, path.seed, path.type, 1)
    if (reduced) group.depth += 68
    groups.push({ ...group, q: t - path.at })
  }
  return groups
}

function follow(groups, x, y, zoom, travel, ratio) {
  for (const g of groups) {
    const { q, course, sign, strength } = g
    const weight = hill(q, -26, -6, 6, 27) * strength
    const low = course === 'skim'
    const rising = course === 'wheel'
    // Give a long climbing file time to clear the far shore. In a wide
    // panorama both ends of the file already fit in the picture.
    const spread = course === 'climb' ? ease(2, 7, g.count) * (1 - ease(1.78, 2.6, ratio)) : 0
    const pan = q - spread * (stagger * (g.count - 1) + 1.8)
    const height = low
      ? 0.714
      : rising
        ? 0.487 - 0.133 * tanh(q * 0.14)
        : 0.566 - 0.083 * tanh(q * 0.16)
    const centre = rising
      ? -0.164 + 0.124 * sign * tanh(q * 0.197)
      : 0.027 + 0.227 * sign * tanh(pan * 0.136)
    x = mix(x, centre, weight)
    y = mix(y, height, weight)
    zoom = mix(zoom, low ? 1.62 : 1.41, weight)
    if (spread) {
      // Open the lens through the tail of the climb, even after the
      // leaders have flown past the camera and the pan starts to ease.
      const tail = hill(q, -22, -2, 10, 28) * strength
      zoom = mix(zoom, 1, spread * tail * (2 - tail))
    }
    travel = travel.map((v, j) =>
      mix(v, j === 0 ? sign * 14 * tanh(q * 0.136) : 0, weight * (low ? 1 : 0.57))
    )
  }
  return { x, y, zoom, travel }
}

function crossing(g, index) {
  const { course, sign, count, depth, seed, speed, arc, level, gust, wind } = g
  const r = random(seed, 404 + index)
  const phi = r(0, sun)
  const f = index / max(1, count - 1)
  const lag = stagger * (index - 0.5 * (count - 1)) + r(-0.065, 0.064)
  const lane = (index % 2 === 1 ? -1 : 1) * (2.73 + index * 1.29) + r(-1.19, 1.29)
  const height = r(-0.3, 0.97)
  const freq = r(0.61, 1.39)
  const sudden = r()
  const leap = index === 0 || sudden < 0.22
  const wing = r(0.459, 0.576)
  const timeScale = r(0.884, 1.126)
  const mass = r(0.84, 1.04)
  const shift = r(-0.31, 0.31)
  const tilt = r(-0.78, 0.71)
  const late = index === count - 1 && count > 3 ? r(0.62, 2.96) : 0
  const wheel = course === 'wheel'
  const base = depth + (course === 'pair' ? lane * 1.19 : lane)
  const offset = lag + late
  function path(elapsed) {
    const t = elapsed - offset
    const wash = sin(arc + 0.372 * t + 0.37 * f)
    const swell = sin(t * freq * 0.87 + phi)
    const bounce = 0.174 * sin(1.41 * t + phi) + 0.116 * cos(0.78 * t + 0.33 * index)
    const x = sign * (t * speed + 3.9 * sin(arc + 0.372 * t) + 0.382 * swell) + shift
    const y =
      base + 10.4 * cos(arc + 0.279 * t) + 2.88 * sin(0.552 * t - phi) + wind * 4.8 * sin(t * 0.172)
    if (course === 'skim') {
      const slip = 1 - ease(-13.2, -2.82, t)
      const release = ease(-2.61, 8.72, t + 0.84 * tilt)
      const bend = cos(0.638 * t + 0.46 * f + arc)
      const rise = leap ? 17.8 : 3.7 + 5.1 * tilt
      const z =
        level +
        height +
        0.29 * wash +
        0.166 * swell +
        0.426 * bend * bend +
        8.6 * slip +
        rise * release
      return [
        x,
        y + (leap ? 9 : 3) * release + 4.76 * bend,
        0.85 + 0.25 * Math.log1p(exp((z - 0.85) * 4)),
      ]
    }
    if (wheel) {
      const angular = 0.343 + 0.033 * gust
      const radius = speed / angular + lane * 0.208 + 1.12 * sin(0.27 * elapsed + arc)
      const sweep = arc < 2.83 ? Math.PI : sun
      const a = sweep + 0.178 * sin(arc)
      const stop = (sweep - 0.58 - 0.137 * cos(arc)) / angular
      const rotation = (v, s) => [
        radius * sin(v) + s * speed * cos(v),
        radius * cos(v) - s * speed * sin(v),
      ]
      const spin = rotation(a + t * angular, 0)
      const side = t < 0 ? -1 : 1
      const tangent = rotation(a + side * stop * angular, t - side * stop)
      const weight = ease(stop - 1.42, stop + 1.42, abs(t))
      const dx = mix(spin[0], tangent[0], weight)
      const dy = mix(spin[1], tangent[1], weight)
      const lead = -0.046 * depth + wind * 1.26 * elapsed + 2.8 * sin(elapsed * 0.371 + arc)
      const z =
        1 +
        level +
        1.58 * height +
        14.64 * tanh(elapsed * 0.108) +
        1.3 * sin(a + t * angular + arc) +
        bounce
      return [lead + sign * dx + shift, depth + dy + 0.31 * swell, z]
    }
    if (course === 'climb') {
      const crest = ease(-8.67, 6.58, t - 1.41 * f)
      const bank = (leap ? 13.5 : 7.35) * (1 - tanh(t * 0.278))
      const z = level * 0.53 + 2.48 * height + (13.8 + 7.13 * gust) * crest + 2.37 * wash + bounce
      return [x, y + bank, z]
    }
    const near = sin(arc + 0.439 * elapsed)
    const swing = index ? -1 : 1
    const play = swing * 6.34 * sin(0.738 * t + arc)
    const z =
      level + 3.28 * near + 2.16 * swing * sin(0.693 * elapsed + arc + 0.55) + height + bounce
    return [x + 4.23 * near, y + play + 11.81 * tanh(0.27 * t), z]
  }
  const q = g.q
  const effort =
    course === 'climb'
      ? hill(q - offset, -9, -5, 2, 6)
      : course === 'skim'
        ? hill(q - offset, -0.9, 1, 4.4, 7.7) * (leap ? 0.98 : 0.53)
        : wheel
          ? 0.04
          : 0.41
  const glide = wheel ? 0.79 : course === 'skim' ? 0.71 : 0.36
  const stroke = sin(q * 0.967 * freq + phi) + 0.48 * cos(1.476 * q + 0.65 * phi)
  const drive = mix(0.123, 1, ease(-1.34 + glide * 1.7, 0.25 + glide * 0.92, stroke))
  const power = mass * max(effort, drive)
  return { path, phase: phi, span: wing, tempo: timeScale, power, offset }
}

export { families, crossing, follow }
