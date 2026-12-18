import { random, mix, sun, ease, hill, clamp, weatherAt } from './weather.mjs'
import { xyz } from './flight.mjs'
import { portraitWindow, perch } from './lookout.mjs'

const { sin, cos, exp, max, min } = Math

function held(t, seed) {
  const r = random(seed, 835)
  let ax = 0,
    ay = 0,
    az = 0,
    lift = 0,
    lid = 0
  for (let when = -55; when < -5;) {
    const roll = r(-0.118, 0.132)
    const pitch = r(-0.126, 0.195)
    const yaw = r(-0.535, 0.475)
    const rise = r(-0.012, 0.017)
    const transit = r(0.163, 0.426)
    const amount = ease(when, when + transit, t)
    const blink = r() < 0.46
    if (blink) lid = max(lid, hill(t - when, -0.047, 0.027, 0.052, 0.139))
    ax = mix(ax, roll, amount)
    ay = mix(ay, pitch, amount)
    az = mix(az, yaw, amount)
    lift = mix(lift, rise, amount)
    when += r(1.73, 4.53)
  }
  let listen = hill(t, -5.46, -5, -3.54, -3.13)
  let look = hill(t, -3.56, -3.23, -1.07, -0.63)
  const tremor = r(0, sun)
  const detail = 0.0062 * sin(t * 2.17 + tremor) + 0.0037 * cos(t * 4.32)
  const glance = r(-0.74, -0.43)
  const air = r(0.12, 0.377)
  const stretch = ease(-1.18, -0.68, t)
  const eye = max(
    lid,
    hill(t, -5.45, -5.365, -5.342, -5.24),
    hill(t, -1.823, -1.761, -1.732, -1.642)
  )
  ax = mix(mix(mix(ax, 0.128, listen), -0.067, look), 0, stretch)
  ay = mix(mix(mix(ay, 0.081, listen), -0.155, look), -0.071, stretch)
  az = mix(mix(mix(az, glance, listen), air, look), 0.061, stretch)
  lift = mix(mix(lift, 0.021, look), 0.012, stretch)
  return { head: xyz(ax + detail, ay + detail, az - 0.76 * detail), lift, eye }
}

function patient(t, seed) {
  const i = Math.floor(t / 3.04)
  const glance = (j) => {
    const r = random(seed ^ Math.imul(j, 98721), 871)
    return [
      r(-0.115, 0.109),
      r(-0.171, 0.265),
      r(-0.827, 0.622),
      r(-0.014, 0.02),
      r(0.06, 2.29),
      r(0.154, 0.374),
      r(),
    ]
  }
  const pose = glance(i)
  const before = glance(i - 1)
  const q = t - i * 3.04 - pose[4]
  const turn = ease(0, pose[5], q)
  const at = (k) => mix(before[k], pose[k], turn)
  const eye = pose[6] < 0.65 ? hill(q, -0.042, 0.035, 0.059, 0.193) : 0
  const detail = 0.0052 * sin(t * 2.19) + 0.0037 * cos(t * 4.32)
  return { head: xyz(at(0) + detail, at(1) + detail, at(2) - detail), lift: at(3), eye }
}

function landingTime(q) {
  const a = q < 0 ? 0.57 : 0.38
  const b = q < 0 ? 3.14 : 1.87
  const t = Math.abs(q)
  const x = clamp((t - a) / (b - a))
  return 0.363 * q + Math.sign(q) * 0.637 * ((b - a) * x * x * x * (1 - 0.5 * x) + max(0, t - b))
}

function approachPath(s, seed, yaw) {
  const r = random(seed, 3461)
  const pace = r(8.63, 10.81)
  const turn = r(1.713, 1.805)
  const far = r(2.91, 3.27)
  const bank = r(0.94, 1.07)
  const lead = r(0.361, 0.58)
  function course(t) {
    const entry = ease(0, 0.746, t / bank)
    const bearing =
      mix(yaw * 0.34, -turn, entry) -
      0.328 * ease(0.84, 1.91, t) -
      (far - turn - 0.328) * ease(1.61, 4.57, t)
    const speed = 0.491 + 2.939 * (1 - exp(-1.93 * t)) + (pace - 3.43) * ease(0.22, 2.723, t)
    return [bearing, speed]
  }
  let x = 0,
    y = 0
  const steps = 64
  for (let i = 0; i <= steps; i++) {
    const [angle, speed] = course((s * i) / steps)
    const length = (s * speed * (i === 0 || i === steps ? 1 : i % 2 ? 4 : 2)) / (3 * steps)
    x -= length * cos(angle)
    y -= length * sin(angle)
  }
  const [bearing, speed] = course(s)
  const rollSpeed = (course(s - 0.002)[0] - course(s + 0.002)[0]) / 0.004
  const z = (t) =>
    (0.219 + 0.18 * exp(-3.73 * t) + 0.096 * cos(0.691 * t)) * t +
    lead * (1 - exp(-1.126 * t * t)) +
    0.38 * ease(1.44, 4.87, t)
  const grade = (z(s + 0.002) - z(s - 0.002)) / 0.004
  return {
    x,
    y,
    z: z(s),
    bearing,
    roll: -Math.atan2(rollSpeed * speed, 10.37),
    pitch: Math.atan2(grade, speed),
  }
}

function alight(q, seed, yaw) {
  const t = landingTime(q)
  const s = max(0, -t)
  const r = random(seed, 2401)
  const tempo = r(3.54, 4.02)
  const brake = hill(t, -0.764, -0.163, 0.016, 0.274)
  const wing = 1 - ease(0.029, 0.497, t)
  const body = 1 - ease(-0.202, 0.157, t)
  const retract = 1 - ease(-0.474, -0.147, t)
  const airborne = 1 - ease(-0.089, 0, t)
  const reach = hill(t, -0.417, -0.157, -0.144, -0.037)
  const spread = hill(t, -0.923, -0.253, 0.073, 0.347)
  const hit = hill(t, -0.068, 0.103, 0.133, 0.451)
  const path = approachPath(s, seed, yaw)
  const frequency = tempo * t + 0.064 * sin(2.71 * t) + 0.134 * ease(-0.46, 0.0, t)
  const beat = sun * frequency + 0.36
  const lift = 0.558 + (0.073 - 0.21 * ease(0.28, 1.71, s)) * cos(2.14 * s)
  const working = hill(t, -0.989, -0.512, -0.235, -0.037)
  const glide = hill(s, 0.647, 1.04, 2.16, 2.87) + hill(s, 3.45, 4.126, 5.72, 6.47)
  const power =
    (0.63 * working + lift * (1 - working)) * (1 - 0.91 * glide) * (1 - ease(-0.192, 0.034, t))
  const open =
    0.119 + 0.039 * sin(3.65 * s) + 0.084 * glide + 0.293 * hill(t, -0.92, -0.573, -0.229, -0.171)
  const settle = ease(-0.202, 0.018, t)
  const elevated = 1.043 - 0.512 * ease(0.03, 0.349, t)
  const shoulder = mix(open + power * cos(beat), elevated, settle)
  const wrist = mix(open - 0.033 + power * cos(beat - 0.575), elevated + 0.089, settle)
  const bend = mix(
    -0.12 + 0.448 * power * sin(beat - 0.29),
    0.092 - 0.176 * ease(0.013, 0.27, t),
    settle
  )
  const sweep = mix(
    0.112 + 0.47 * power * max(0, -sin(beat - 0.12)),
    0.031 + 0.371 * ease(0.032, 0.335, t),
    settle
  )
  const pitch =
    mix(path.pitch - 0.058, -0.391, ease(-0.646, -0.126, t)) * (1 - ease(-0.146, 0.118, t))
  const tilt = path.roll + 0.021 * sin(4.08 * s) * ease(0.17, 0.71, s)
  const turn = (path.bearing - yaw) * (1 - ease(-0.186, 0.016, t))
  const heave = 0.016 * power * cos(beat - 0.246) * ease(0.08, 0.25, s)
  const touch = 0.032 * hill(t, -0.511, -0.057, 0.01, 0.158)
  const dx = path.x * cos(yaw) + path.y * sin(yaw) - touch
  const dy = -path.x * sin(yaw) + path.y * cos(yaw)
  const head = xyz(-0.69 * tilt, -0.531 * pitch + 0.065 + 0.177 * brake, 0.123 * tilt)
  return {
    uReach: [wing, body, retract, airborne],
    uHeading: xyz(tilt, pitch, turn),
    uDeparture: [dx / 0.545, dy / 0.545, (path.z + heave) / 0.545, 0],
    uDrive: [shoulder, wrist, bend, sweep],
    body,
    push: hit,
    head,
    spread,
    reach,
  }
}

function turnTo(start, target, weight) {
  const dot = start.reduce((sum, v, i) => sum + v * target[i], 0)
  const angle = Math.acos(clamp(dot, -1, 1))
  if (angle < 0.00001) return start
  const a = sin(angle * (1 - weight)) / sin(angle)
  const b = sin(angle * weight) / sin(angle)
  return start.map((v, i) => a * v + b * target[i])
}

function smoothWing(q, watch, scan) {
  const { wait, seed } = watch
  if (wait < 14.53) return [0, 0, 0, 0]
  const r = random(seed, 2357)
  if (!watch.arrive && r() < 0.43) return [0, 0, 0, 0]
  const t = (q + wait * 0.524 + r(-0.43, 0.43)) * r(0.87, 1.16)
  const reach = hill(t, -1.92, -1.16, 0.696, 1.32)
  const stroke = hill(t, -1.038, -0.467, -0.34, 0.053) + hill(t, 0.074, 0.585, 0.797, 1.28)
  const lift = hill(t, -1.24, -0.953, -0.504, -0.261) + hill(t, -0.122, 0.064, 0.52, 0.729)
  const spread = hill(t, -1.911, -0.823, 0.48, 1.36)
  const shake = hill(t, 1.172, 1.453, 1.67, 2.31)
  const pitch = 0.364 + 0.255 * lift - 0.031 * stroke
  const yaw = -1.938 - 0.36 * stroke
  const roll = 0.138 - 0.19 * stroke
  const turn = xyz(roll, pitch, yaw)
  if (reach > 0) {
    scan.head = turnTo(scan.head, turn, reach)
    scan.lift = mix(scan.lift, 0.061 - 0.017 * lift, reach)
    scan.eye = max(
      scan.eye * (1 - reach),
      hill(t, -1.621, -1.54, -1.483, -1.342),
      hill(t, 0.873, 0.935, 0.98, 1.093)
    )
  }
  return [reach, spread, lift, shake * sin(20.71 * t)]
}

function launchTime(q) {
  const a = 0.176,
    b = 1.81
  const x = clamp((q - a) / (b - a))
  return 0.414 * q + 0.586 * ((b - a) * x * x * x * (1 - 0.5 * x) + max(0, q - b))
}

function liftOff(q, seed) {
  const t = launchTime(q)
  const s = max(0, t)
  const r = random(seed, 544)
  const tempo = r(3.45, 3.944)
  const peak = r(0.94, 1.071)
  const push = hill(t, -0.37, -0.203, -0.137, -0.016)
  const extension = ease(-0.193, 0.064, t)
  const body = ease(-0.123, 0.195, t)
  const feet = ease(0.027, 0.288, t)
  const start = ease(-0.0001, 0.046, t)
  const speed = r(9.13, 10.85)
  const ankle = r(1.91, 2.12)
  const change = s - 1.24 * (1 - exp(-s / 1.24))
  const length = ankle * s + (speed - ankle) * change
  const bearing = r(0.082, 0.231)
  const right = length * cos(bearing)
  const offshore = length * sin(bearing) * ease(0, 1.24, s)
  const height =
    (0.969 + 0.217 * sin(0.73 * s)) * s * exp(-0.88 * s) +
    0.243 * change +
    0.032 * sin(s * 4.69) * ease(0.11, 0.62, s)
  const phase = sun * (tempo * t - 0.16 * sin(1.88 * s) + 0.032 * sin(5.6 * s)) - 0.042
  const beat = max(-0.16, phase)
  const power = 1 - 0.39 * ease(0.12, 0.67, t) + 0.033 * sin(3.72 * s)
  const shoulder = peak * power * cos(beat) + 0.093 + 0.054 * sin(2.71 * s)
  const wrist = peak * power * cos(beat - 0.58) + 0.061
  const flex = -0.17 + 0.493 * power * sin(beat - 0.257)
  const wing = extension
  const flight = [shoulder, wrist, flex, 0.148 + 0.483 * max(0, -sin(beat - 0.137)) * power]
  const pitch = (-0.274 + 0.196 * ease(0.047, 0.392, s)) * body
  const roll = body * (0.135 * sin(0.41 + 2.72 * s) - 0.13 * ease(0.0, 0.69, s))
  const heading = bearing * ease(0, 0.71, s)
  const surge = 0.009 * push + 0.024 * ease(-0.125, 0.023, t)
  const v = body * 0.014 * cos(beat - 0.214)
  return {
    trail: 0.543 * ease(0, 0.052, s) + 1.021 * ease(0.018, 0.134, s),
    uReach: [wing, body, feet, start],
    uHeading: xyz(roll, pitch, heading),
    uDrive: flight,
    uDeparture: [(right + surge) / 0.545, offshore / 0.545, (height + v) / 0.545, 0],
    push,
    body,
  }
}

function discover(t, shot, options = {}) {
  const event = shot.visit
  if (!event) return null
  const { at, seed, wait, approach } = event
  const q = t - at
  const r = random(event.site ?? seed, 701)
  const touch = q + wait
  const flyIn = event.arrive && !options.reduced
  const fixed = options.locked || options.reduced
  const away = !options.reduced && event.depart
  const camera = shot.portraitLens
  const lookout =
    camera != null || event.lookout != null || (fixed && options.cue?.watch?.lookout != null)
  const panel = lookout && options.portrait
  const world = shot.common.uWorld
  const [cx, cy, w, h] = panel ? portraitWindow(world, panel) : world
  const ratio = w / h
  const narrow = 1 - ease(1.29, 1.846, ratio)
  const pair = panel ? 0 : ease(2.52, 3.21, ratio) * (1 - ease(3.89, 4.8, ratio))
  const arrival = fixed ? 1 : ease(-approach, flyIn ? -7.1 : 0, touch)
  const release = event.last?.release ?? 3.2
  const leave = fixed ? 0 : ease(release, release + approach, q)
  const enter = arrival * (1 - leave)
  if (!fixed && enter <= 0) return null
  const reach = r(1.638, 1.846)
  const portrait = 2.333 / w
  const closest = max(reach / h, portrait)
  const hold = fixed ? 0 : ease(-wait + (flyIn ? 1.01 : -1.82), -1.4, q)
  const widen = flyIn && !fixed ? 1 - ease(-1.58, 6.35, touch) : 0
  const pull = away ? (fixed ? 1 : max(widen, ease(-5.27, 1.56, q))) : widen
  const jump = fixed ? max(closest, 4.51 / h, 6.671 / w) : max(closest, 4.06 / h, 3.24 / w)
  const follow = flyIn && !fixed ? 1 - ease(-1.38, 4.67, touch) : 0
  const distance =
    mix(
      closest * (1 + 0.283 * (1 - arrival) - 0.043 * hold),
      mix(jump, max(4.37 / h, 6.21 / w), follow),
      pull
    ) *
    (1 + 0.09 * leave)
  const privateBay = mix(r(-0.14, -0.096), 0.044, narrow)
  const home = mix(privateBay * h, -w * 0.207, pair)
  const distanceToEdge = event.last ? 0.56 * w + 0.945 * h : w * 0.672 + h * 1.96
  const across = panel ? panel[0] * world[2] : 0
  const sweep = (1 - arrival) * (distanceToEdge + across) + leave * (w * 0.633 + h * 1.91 + across)
  const left = mix(-min(0.28 * h, 0.15 * w), -w * 0.214, pair)
  const aim = mix(min(0.228 * h, 0.117 * w), -0.159 * w, pair)
  const viewPoint = fixed
    ? mix(min(0.164 * h, 0.094 * w), -0.152 * w, pair)
    : mix(left, aim, follow)
  const margin = lookout ? 0.051 * (1 - ease(0.32, 0.62, ratio)) : 0
  const spot = mix(home + (0.038 * hold - margin) * h, viewPoint, pull) - sweep
  const stacked = panel ? 0 : ease(0.77, 0.85, ratio) * (1 - ease(0.938, 1.02, ratio))
  const y =
    cy +
    h *
      mix(
        mix(0.162, 0.296, ease(0.646, 1.368, ratio)),
        0.239 + (lookout ? -0.097 : 0.044) * stacked + 0.048 * follow,
        pull
      )
  const x = cx + spot
  const yaw = r(0.137, 0.321)
  const focus = r(0.0062, 0.0106) * min(1, 1.91 / closest)
  const opening = hill(
    q,
    -wait - (flyIn ? 4.18 : 0.63 * approach),
    -wait + (flyIn ? -0.87 : 0.287),
    away ? 0.48 : 1.68,
    away ? 3.41 : 6.71
  )
  const wind = weatherAt(t, options.weather)
  const breathing = shot.rest ? random(seed, 7119) : r
  const angle = breathing(0.21, sun)
  const rhythm = breathing(0.362, 0.517)
  const breath =
    sin(t * rhythm * sun + angle + 0.197 * sin(t * 0.97)) * 0.75 + 0.14 * sin(t * 5.2 + angle)
  const scan = options.reduced ? patient(t, seed) : held(q, seed)
  if (event.last && !options.reduced) {
    const consider = hill(q, -9.77, -9.29, -5.53, -4.87)
    const look = hill(q, -8.47, -8.06, -6.41, -6.18)
    const tip = hill(q, -7.44, -7.26, -6.91, -6.59)
    const turn = xyz(
      -0.124 + 0.263 * tip + 0.055 * look,
      0.071 + 0.152 * look + 0.062 * tip + 0.006 * sin(4.67 * q),
      -0.466 - 0.516 * look - yaw + 0.46 * event.last.interest
    )
    scan.head = turnTo(scan.head, turn, consider)
    scan.lift = mix(scan.lift, 0.013 + 0.006 * tip, consider)
    scan.eye = max(
      scan.eye * (1 - consider),
      hill(q, -8.57, -8.49, -8.44, -8.35),
      hill(q, -6.04, -5.968, -5.934, -5.855)
    )
  }
  const glance = shot.rest?.attention
  if (glance) {
    scan.head = turnTo(scan.head, glance.head, glance.weight)
    scan.eye = max(scan.eye * (1 - glance.weight), glance.blink)
    scan.lift = mix(scan.lift, 0.016, glance.weight)
  }
  const grooming =
    options.reduced || event.lookout != null || glance
      ? [0, 0, 0, 0]
      : smoothWing(q, shot.rest?.watch ?? event, scan)
  const landing = flyIn && touch < 1.48
  const f = landing ? alight(max(-10, touch), seed, yaw) : liftOff(away ? min(q, 14) : -8, seed)
  if (landing) {
    const transition = ease(0.29, 1.47, touch)
    scan.head = turnTo(f.head, scan.head, transition)
    scan.eye = mix(hill(touch, 0.326, 0.414, 0.457, 0.562), scan.eye, transition)
    scan.lift *= transition
  }
  if ((away && q >= 14) || (landing && touch < -8.89)) f.uDeparture[3] = 1
  const still = 1 - f.body
  const load = f.push
  const eyes = scan.eye * still
  const lean = hill(q, -wait + 0.26, -wait + 1.93, -6.8, -6.13)
  const trim = hill(q, -4.35, -3.26, -1.94, -1.114)
  const nod = 0.011 * sin(1.09 * t - 0.79) + 0.0047 * breath
  const cloak = still * (0.0039 * wind.gust + 0.00043)
  const tuck = 0.035 * lean - 0.019 * trim
  const attention = fixed && !flyIn ? 1 - (away ? ease(0.48, 3.41, q) : 0) : opening
  shot.common.uFocus = [
    max(shot.common.uFocus[0], focus * min(1, closest / distance) * attention),
    0,
  ]
  const skirt = panel ? (1 - panel[1]) * max((2.57 * world[3]) / h, (2.42 * world[3]) / w) : 0
  const view = {
    uLookout: [lookout ? 1 : 0, 0, skirt],
    uLookLens: [0, 0, 0],
    uCentre: [(x * distance) / 2.85, distance, 5.3 - ((y - 0.786) * distance) / 2.85, 0.545],
    uBody: xyz(0, 0, yaw),
    uHead: scan.head,
    uBreath: [
      breath * still,
      cloak,
      (9.9 * t) % sun,
      still * (0.0031 * breath + 0.013 * trim - 0.047 * load),
    ],
    uPoise: [
      still * (nod + tuck - 0.167 * load),
      still * (0.014 * sin(1.73 * t) + 0.031 * trim - 0.111 * load),
      0.024 * still * sin(0.697 * t),
      scan.lift * still,
    ],
    uGroom: grooming,
    uVigil: [eyes, f.spread ?? 0, f.reach ?? 0, f.trail ?? 0],
    uPassing: [0, 1, wind.clearing * 0.62, 0],
    uReach: f.uReach,
    uHeading: f.uHeading,
    uDrive: f.uDrive,
    uDeparture: f.uDeparture,
  }
  return camera?.enter ? perch(view, camera, shot.common, options, attention, turnTo) : view
}

export { discover, held, liftOff, launchTime }
