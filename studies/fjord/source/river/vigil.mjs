import { random, mix, sun, ease, hill, clamp, weatherAt } from './weather.mjs'
import { xyz } from './flight.mjs'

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
  const feet = ease(0.027, 0.337, t)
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
  const r = random(seed, 701)
  const fixed = options.locked || options.reduced
  const away = !options.reduced && event.depart
  const [cx, cy, w, h] = shot.common.uWorld
  const ratio = w / h
  const narrow = 1 - ease(1.29, 1.846, ratio)
  const pair = ease(2.52, 3.21, ratio) * (1 - ease(3.89, 4.8, ratio))
  const arrival = fixed ? 1 : ease(-wait - approach, -wait, q)
  const leave = fixed ? 0 : ease(3.2, 3.2 + approach, q)
  const enter = arrival * (1 - leave)
  if (!fixed && enter <= 0) return null
  const reach = r(1.57, 1.83)
  const portrait = 1.985 / w
  const closest = max(reach / h, portrait)
  const hold = fixed ? 0 : ease(-wait - 1.82, -1.4, q)
  const pull = away ? (fixed ? 1 : ease(-5.27, 1.56, q)) : 0
  const jump = max(closest, 4.06 / h, 3.24 / w)
  const distance =
    mix(closest * (1 + 0.283 * (1 - arrival) - 0.043 * hold), jump, pull) * (1 + 0.09 * leave)
  const privateBay = mix(r(-0.196, -0.112), 0.044, narrow)
  const home = mix(privateBay * h, -w * 0.207, pair)
  const sweep = (1 - arrival) * (w * 0.672 + h * 1.96) + leave * (w * 0.633 + h * 1.91)
  const spot =
    mix(home + 0.038 * hold * h, mix(-min(0.28 * h, 0.15 * w), -w * 0.214, pair), pull) - sweep
  const stacked = ease(0.77, 0.85, ratio) * (1 - ease(0.938, 1.02, ratio))
  const y =
    cy + h * mix(mix(0.162, 0.296, ease(0.646, 1.368, ratio)), 0.239 + 0.044 * stacked, pull)
  const x = cx + spot
  const yaw = r(0.137, 0.321)
  const focus = r(0.0062, 0.0106) * min(1, 1.91 / closest)
  const opening = hill(
    q,
    -wait - 0.63 * approach,
    -wait + 0.287,
    away ? 0.48 : 1.68,
    away ? 3.41 : 6.71
  )
  const wind = weatherAt(t)
  const angle = r(0.21, sun)
  const rhythm = r(0.362, 0.517)
  const breath =
    sin(t * rhythm * sun + angle + 0.197 * sin(t * 0.97)) * 0.75 + 0.14 * sin(t * 5.2 + angle)
  const scan = held(q, seed)
  const f = liftOff(away ? min(q, 14) : -8, seed)
  if (away && q >= 14) f.uDeparture[3] = 1
  const still = 1 - f.body
  const load = f.push
  const eyes = scan.eye * still
  const lean = hill(q, -wait + 0.26, -wait + 1.93, -6.8, -6.13)
  const trim = hill(q, -4.35, -3.26, -1.94, -1.114)
  const nod = 0.011 * sin(1.09 * t - 0.79) + 0.0047 * breath
  const cloak = still * (0.0039 * wind.gust + 0.00043)
  const tuck = 0.035 * lean - 0.019 * trim
  shot.common.uFocus = [
    focus * min(1, closest / distance) * (fixed ? 1 - (away ? ease(0.48, 3.41, q) : 0) : opening),
    0,
  ]
  return {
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
    uVigil: [eyes, 0, 0, 0],
    uPassing: [0, 1, wind.clearing * 0.62, 0],
    uReach: f.uReach,
    uHeading: f.uHeading,
    uDrive: f.uDrive,
    uDeparture: f.uDeparture,
  }
}

export { discover, held, liftOff, launchTime }
