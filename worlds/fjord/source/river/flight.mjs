import { random, clamp, ease, hill, mix, suspended, sun } from './weather.mjs'

import { glidePath } from './alongside.mjs'
import { crossing } from './kin.mjs'
import { skimmers } from './cove.mjs'
import { chase } from './crosswind.mjs'
import { overPoint } from './promontory.mjs'
import { riverFlight } from './falls.mjs'
import { highFlight } from './divide.mjs'
import { upriver } from './narrows.mjs'
import { ascent } from './treeline.mjs'

const { cos, sin, tan, atan2, max, min, exp, abs, tanh, PI } = Math
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
const blend = (a, b, w) => a.map((v, i) => mix(v, b[i], w))
function rotate(q, p) {
  const x = q[0],
    y = q[1],
    z = q[2],
    w = q[3]
  const a = y * p[2] - z * p[1] + p[0] * w
  const b = z * p[0] - x * p[2] + p[1] * w
  const c = x * p[1] - y * p[0] + p[2] * w
  return [p[0] + 2 * (y * c - z * b), p[1] + 2 * (z * a - x * c), p[2] + 2 * (x * b - y * a)]
}
function multiply(left, right) {
  const a = left[0],
    b = left[1],
    c = left[2],
    d = left[3]
  const x = right[0],
    y = right[1],
    z = right[2],
    w = right[3]
  return [
    w * a + x * d + b * z - c * y,
    w * b + y * d + c * x - a * z,
    w * c + z * d + a * y - b * x,
    w * d - a * x - b * y - c * z,
  ]
}
function xyz(x, y, z) {
  const a = sin(x * 0.5),
    b = sin(y * 0.5),
    c = sin(z * 0.5)
  const d = cos(x * 0.5),
    e = cos(y * 0.5),
    f = cos(z * 0.5)
  return [
    a * e * f - d * b * c,
    d * b * f + a * e * c,
    d * e * c - a * b * f,
    d * e * f + a * b * c,
  ]
}
const identity = [0, 0, 0, 1]
const pivots = [
  [[0, 0, 0], -1],
  [[0.177, 0, 0.012], 0],
  [[-0.135, 0, 0], 0],
  [[0.073, -0.059, 0.022], 0],
  [[-0.031, -0.246, 0.034], 3],
  [[0.105, -0.461, 0.032], 4],
  [[-0.006, -0.721, 0.023], 5],
  [[0.073, 0.059, 0.022], 0],
  [[-0.031, 0.246, 0.034], 7],
  [[0.105, 0.461, 0.032], 8],
  [[-0.006, 0.721, 0.023], 9],
].map(([pivot, parent]) => ({ pivot, parent }))
function joints(rotations) {
  const translations = [[0, 0, 0, 0]]
  const bones = [...identity, 0, 0, 0, 0]
  for (let i = 1; i < pivots.length; i++) {
    const { pivot, parent } = pivots[i]
    const inherited = rotate(rotations[parent], pivot)
    const offset = translations[parent]
    const r = rotations[i]
    const local = rotate(r, pivot)
    const x = inherited[0] + offset[0] - local[0]
    const y = inherited[1] + offset[1] - local[1]
    const z = inherited[2] + offset[2] - local[2]
    const translation = [x, y, z, 0]
    translations.push(translation)
    const dual = multiply(translation, r)
    bones.push(r[0], r[1], r[2], r[3], 0.5 * dual[0], 0.5 * dual[1], 0.5 * dual[2], 0.5 * dual[3])
  }
  return bones
}

function pose(q, bank, rate, head, role, offset, effort) {
  const impulse = (when, width) => exp(-(((q - when) / width) ** 2))
  const pulse = (a, b, c, d) => hill(q, a, b, c, d)
  let phase, coast, power, correction
  if (role) {
    const freq = role === 1 ? 3.28 : 3.64
    phase = sun * (freq * q + 0.116 * sin(1.57 * q + role) + 0.061 * cos(3.49 * q + role))
    const ordinary = ease(
      -0.46,
      0.5,
      cos(q * (1.67 - 0.1 * role) + 0.87 * role) + 0.36 * sin(2.1 * q)
    )
    coast = max(
      ordinary * 0.92,
      role === 1 ? pulse(-0.87, -0.49, 0.29, 0.58) : pulse(-0.46, -0.19, 0.39, 0.81)
    )
    power = 0.777 - 0.731 * coast
    correction = 0.059 * sin(3.32 * q + role)
  } else {
    phase = sun * (3.21 * q + 0.096 * sin(2.88 * q - 0.41) + 0.051 * sin(5.26 * q + 1.13)) - 0.73
    const ordinary = ease(
      -0.361,
      0.47,
      cos(1.91 * q + 1.33) + 0.57 * cos(0.74 * q) - 0.19 * sin(q * 3.49)
    )
    coast = ordinary * (1 - ease(-4.19, -3.54, q))
    coast += pulse(-3.6, -3.24, -2.37, -2.05) * 0.97 + pulse(-1.73, -1.43, -1.29, -1.07) * 0.92
    coast +=
      pulse(-0.77, -0.426, 0.307, 0.567) +
      pulse(1.342, 1.66, 2.31, 2.69) * 0.96 +
      pulse(3.38, 3.68, 4.6, 5)
    power = (0.779 + 0.042 * sin(q * 4.36) + 0.041 * cos(q * 2.16 + 1.83)) * (1 - min(coast, 1))
    correction =
      0.117 * impulse(-0.813, 0.151) -
      0.07 * impulse(-0.44, 0.155) +
      0.071 * impulse(0.32, 0.198) -
      0.132 * impulse(0.71, 0.143) +
      0.025 * sin(2.36 * q)
  }
  if (effort != null) {
    power = 0.82 * effort
    coast = 1 - effort
  }
  phase += offset + 0.113 * cos(phase + 0.13) - 0.041 * sin(2 * phase)
  const trim = tanh(0.28 * rate)
  const load = 1 / cos(bank)
  const lift = -0.0181 * power * sin(phase - 0.245) + 0.0032 * sin(5.87 * q) * coast
  const carve = coast * tanh(1.53 * bank) * ease(0.26, 0.89, abs(bank))
  const spread = ease(0.287, 0.795, abs(bank))
  const tail = xyz(
    -0.139 * bank + 0.093 * trim + 0.219 * carve,
    -0.093 + 0.113 * power * sin(phase - 0.4) + 0.036 * cos(q * 2.4) - 0.022 * (load - 1),
    0.071 * bank - 0.092 * trim + 0.047 * sin(q * 2.8 + 0.227)
  )
  const fan = clamp(
    -0.51 +
      0.989 * (load - 1) +
      0.306 * abs(trim) +
      0.11 * cos(q * 2.38 - 0.45) +
      0.15 * power * cos(phase - 0.52),
    -0.82,
    0.88
  )
  const flex = [
    clamp(fan + 0.947 * abs(carve) + 0.417 * spread, -0.82, 0.96),
    tanh(bank * 0.83 - trim * 0.86),
  ]
  const rotations = [identity, xyz(...head), tail]
  for (const sign of [-1, 1]) {
    const beat = phase + sign * (0.055 * correction + 0.021 * trim + 0.012 * sin(q * 1.17))
    const drive = power * (1 - sign * correction * 0.52)
    const stroke = drive * sin(beat)
    const force = -drive * cos(beat)
    const up = drive * ease(-0.66, 0.93, cos(beat + 0.14))
    const folded = drive * ease(-0.64, 0.976, cos(beat - 0.19))
    const coastbend = 0.018 * sin(q * 3.3 + sign * 0.36) + 0.019 * cos(q * 7.56 - 0.4) * coast
    const rest = 0.112 + coastbend + sign * (correction + 0.072 * trim)
    const elbow = rest + drive * (0.964 * sin(beat - 0.138) + 0.032) + 0.096 * up
    const wrist = rest - 0.143 + 1.08 * drive * sin(beat - 0.491) - 0.36 * folded + 0.09 * force
    const tip = rest - 0.277 + 1.139 * drive * sin(beat - 0.746) - 0.265 * folded + 0.062 * force
    const wash = sign * trim * 0.069
    const sweep = 0.095 * sign * correction + 0.046 * sign * trim
    rotations.push(
      xyz(
        sign * (rest + stroke),
        -0.029 + 0.116 * force + wash,
        sign * (0.432 * up - 0.036 + sweep) + carve * 0.127
      ),
      xyz(
        sign * elbow,
        0.016 + 0.184 * force + wash,
        sign * (-0.29 * up - 0.141 * stroke - 0.019 - sweep * 0.91) + carve * 0.214
      ),
      xyz(
        sign * wrist,
        0.024 + 0.334 * force + wash,
        sign * (0.576 * folded - 0.042 - 0.049 * stroke + sweep + 0.178 * impulse(-0.31, 0.17)) +
          carve * (0.272 + sign * 0.036)
      ),
      xyz(
        sign * tip,
        -0.019 + 0.46 * force + wash,
        sign *
          (0.721 * folded +
            0.061 * force -
            0.067 +
            0.061 * sign +
            sweep * 1.72 +
            0.129 * impulse(-0.303, 0.166)) +
          carve * (0.245 + sign * 0.041)
      )
    )
    flex.push(
      clamp(
        0.135 +
          0.142 * (load - 1) -
          0.845 * folded +
          0.258 * force +
          sign * trim * 0.062 +
          0.104 * sin(4.31 * q + 0.25 * sign),
        -1,
        1
      ),
      clamp(
        0.166 * (load - 1) + 0.763 * force + 0.076 * sin(q * 12.39 + sign) - 0.035 * sign * trim,
        -1,
        1
      )
    )
    for (let i = 0; i < 10; i++) {
      const lag = 0.536 + 0.047 * i + 0.084 * sin(i * 2.23)
      const spring = -drive * (0.91 * cos(beat - lag) - 0.154 * sin(2 * beat - 0.25 * i))
      const pulse =
        sin(14.8 * q + i * 0.558 + sign * 1.72) * 0.064 +
        0.047 * cos(q * (21.6 + 0.29 * i) - 0.381 * i)
      flex.push(
        clamp(
          spring + 0.278 * (load - 1) + 0.135 * sign * trim + pulse + 0.031 * sin(i * 5.3 + sign),
          -1,
          1
        )
      )
    }
  }
  return { bones: joints(rotations), flex: [...flex, 0, 0], lift }
}

function coordinate(r) {
  const hz = 120
  const middle = hz * 6
  const count = hz * 11 + 1
  const a = r(0.74, 1.04),
    far = r(0.68, 1.06),
    second = r(0.16, 0.61)
  const turn = r(1.05, 1.34),
    breadth = r(0.704, 0.883)
  const length = r(0.277, 0.419)
  const climb = r(1.52, 2.43)
  const pace = r(8.93, 10.28)
  const course = r(0.126, 0.322)
  const wind = pace - r(2.91, 4.27)
  const sx = r(0.74, 1.62),
    sy = r(7.89, 12.84),
    sz = r(6.31, 7.44)
  const fall = r(0.63, 0.94)
  const bump = (q, when, width, n) => exp(-(((q - when) / width) ** n))
  const base = (q) => {
    const speed =
      pace + 4.2 * (1 - ease(-4, -0.4, q)) + 3.7 * ease(0.22, 2.78, q) + 4.2 * (1 - ease(-6, -3, q))
    const rise =
      climb * ease(0.54, 2.48, q) -
      1.3 * (1 - ease(-4.7, -2, q)) +
      fall * bump(q, -0.89, 0.58, 2) +
      0.085
    return [speed, rise]
  }
  let x = 0,
    y = 0,
    z = 0
  let previous = null
  const points = new Float64Array(count * 6)
  const air = new Float64Array(count * 2)
  let sum = 0
  for (let i = 0; i < count; i++) {
    const q = (i - middle) / hz
    const [speed, rise] = base(q)
    const [v0, h0] = base(q - 0.001)
    const [v1, h1] = base(q + 0.001)
    const pitch = -atan2(rise, speed)
    const force = (9.81 + (h1 - h0) * 500) * cos(pitch) + (v1 - v0) * 500 * sin(pitch)
    const bank =
      -far * bump(q, -turn, breadth, 4) + a * bump(q, 0, length, 2) - second * bump(q, 2.17, 1, 4)
    const rate = (-tan(bank) * force) / speed
    if (i) sum += ((previous + rate) * 0.5) / hz
    air[2 * i] = speed
    air[2 * i + 1] = rise
    points.set([bank, pitch, sum], i * 6 + 3)
    previous = rate
  }
  const adjustment = course - points[middle * 6 + 5]
  previous = null
  for (let i = 0; i < count; i++) {
    const yaw = (points[i * 6 + 5] += adjustment)
    const vx = air[2 * i] * cos(yaw) - wind * cos(course)
    const vy = air[2 * i] * sin(yaw) - wind * sin(course)
    const vz = air[2 * i + 1]
    if (i) {
      x += ((previous[0] + vx) * 0.5) / hz
      y += ((previous[1] + vy) * 0.5) / hz
      z += ((previous[2] + vz) * 0.5) / hz
    }
    points.set([x, y, z], 6 * i)
    previous = [vx, vy, vz]
  }
  const dx = sx - points[middle * 6],
    dy = sy - points[middle * 6 + 1],
    dz = sz - points[middle * 6 + 2]
  let near = 30,
    low = 30,
    flight = 0
  for (let i = 0; i < count; i++) {
    points[i * 6] += dx
    points[i * 6 + 1] += dy
    points[i * 6 + 2] += dz
    near = min(near, points[i * 6 + 1])
    low = min(low, points[i * 6 + 2])
    if (i > middle) flight = max(flight, (points[i * 6] - 0.7) / points[i * 6 + 1])
  }
  if (
    near < 4.91 ||
    low < 4.18 ||
    flight < 1.14 ||
    points[1] < 33 ||
    points[1] > 114 ||
    abs(points[0]) > 63 ||
    points[5] < -2.37 ||
    points[5] > -0.39
  )
    return null
  return (q) => {
    const i = clamp(q * hz + middle, 0, count - 1.001)
    const k = 6 * Math.floor(i)
    return Array.from({ length: 6 }, (_, j) => mix(points[k + j], points[k + 6 + j], i % 1))
  }
}

const journeys = new Map()
function routeStyle(seed) {
  if (!journeys.has(seed)) {
    const r = random(seed, 207)
    let curve
    for (let i = 0; i < 6 && !curve; i++) curve = coordinate(r)
    if (journeys.size > 12) journeys.clear()
    journeys.set(seed, curve)
  }
  return journeys.get(seed)
}

function readTrack(data, k, role) {
  const sample = clamp((k + 27) * 60, 0, 2279.9999)
  const offset = 9 * (role * 2281 + Math.floor(sample))
  return Array.from({ length: 9 }, (_, i) =>
    mix(data[offset + i], data[offset + 9 + i], sample % 1)
  )
}
function navigate(data, entry, q) {
  const { role, seed, exact } = entry
  if (exact) return readTrack(data, q, role)
  const randoms = random(seed, 517 + role)
  const bearing = role ? randoms(-0.18, 0.18) : randoms(-0.067, 0.067)
  const speed = role ? randoms(0.893, 1.131) : randoms(0.971, 1.06)
  const reach = 1 / (speed * speed)
  const Q = q * speed
  const sample = readTrack(data, Q, role)
  const curve = !role && Q > -6 ? routeStyle(seed) : null
  if (!role && Q > -6) {
    if (curve) {
      const w = ease(-6, -3.55, Q)
      const fresh = curve(Q)
      const old = sample.slice(0, 6)
      const entered = blend(old, fresh, w)
      sample[6] += 0.796 * (sample[3] - entered[3])
      sample[7] += 0.65 * (sample[4] - entered[4])
      sample[8] += 0.084 * (sample[3] - entered[3])
      sample.splice(0, 6, ...entered)
    }
  }
  const [x, y, z, roll, pitch, yaw, nod, raise, look] = sample
  const flip = random(seed, 123)() > 0.795 ? -1 : 1
  const up = role ? randoms(-0.18, 1.34) : randoms(-0.09, 0.195)
  const head =
    look +
    randoms(-0.094, 0.096) * hill(Q, -1.39, -0.916, -0.41, -0.04) +
    0.033 * sin(Q * 3.47 + randoms(0, sun))
  const off = role ? randoms(-6.8, 6.8) : randoms(-0.17, 0.16)
  let dx = off,
    dz = up
  if (!role && Q > -6) {
    const [hx, hy, hz] = curve ? curve(0) : readTrack(data, 0, 0)
    const aim = (hx * sin(bearing) + hy * cos(bearing)) * reach
    const px = randoms(0.234, 0.383)
    const py = randoms(0.333, 0.437)
    const align = ease(-6, -3.4, Q)
    dx = mix(off, (px * aim) / 2.85 - (hx * cos(bearing) - hy * sin(bearing)) * reach, align)
    dz = mix(up, ((0.786 - py) * aim) / 2.85 - (hz - 5.3) * reach, align)
  }
  return [
    flip * ((x * cos(bearing) - y * sin(bearing)) * reach + dx),
    (x * sin(bearing) + y * cos(bearing)) * reach,
    5.3 + (z - 5.3) * reach + dz,
    roll * flip,
    pitch,
    flip < 0 ? PI - bearing - yaw : bearing + yaw,
    nod * flip,
    raise,
    head * flip,
  ]
}

function stagePass(data, entry, world) {
  const { q, role } = entry
  const route = navigate(data, entry, q)
  const [cx, , width, height] = world
  const strength = (1 - ease(1.06, 1.69, width / height)) * hill(q, -6.2, -2.6, 1.14, 5)
  if (role || !strength) return route
  const [x, y, z, , , heading] = navigate(data, entry, 0)
  const reach = max(y, 5.483 / width)
  const aim = cx - Math.sign(cos(heading)) * 0.034 * width
  route[0] += strength * ((aim * reach) / 2.85 - x)
  route[1] += strength * (reach - y)
  route[2] += strength * (z - 5.3) * (reach / y - 1)
  return route
}

function companionFlight(entry, common) {
  const { q, seed } = entry
  const route = glidePath(seed)
  const centre = route.centreAt(q).map((v, i) => v - common.uTravel[i])
  if (!visible(centre, 0.535, common.uView)) return null
  const { roll, rate, pitch, yaw, head, phase, power, beat } = route.action(q)
  const gesture = pose(beat, roll, rate, head, 0, phase, power)
  const body = xyz(roll, pitch, yaw)
  const translation = add(centre, rotate(body, [0, 0, gesture.lift]))
  const warm = (0.18 + 0.62 * common.uSun[2]) * hill(q, -5.11, -2.18, 1.93, 5.71)
  return {
    quality: true,
    uCentre: [...translation, 0.535],
    uBody: body,
    uJoints: gesture.bones,
    uFlex: gesture.flex,
    uPassing: [0, 1, warm, q],
  }
}

function cast(data, entry, common) {
  if (entry.glide) return companionFlight(entry, common)
  const { role, q, seed, exact } = entry
  const scene = stagePass(data, entry, common.uWorld)
  const [x, y, z] = scene.slice(0, 3).map((v, i) => v - common.uTravel[i])
  const [roll, pitch, yaw, ...head] = scene.slice(3)
  const span = role ? 0.555 : 0.535
  const view = common.uView
  if (!visible([x, y, z], span, view)) return null
  const rollDelta =
    (navigate(data, entry, q + 1 / 60)[3] - navigate(data, entry, q - 1 / 60)[3]) * 30
  const phase = exact ? 0 : random(seed, role + 61)(0, sun)
  const gesture = pose(q, roll, rollDelta, head, role, phase)
  const body = xyz(roll, pitch, yaw)
  const translation = add([x, y, z], rotate(body, [0, 0, gesture.lift]))
  const visibility = role ? hill(q, -24, -18, 8.8, 10.72) : hill(q, -26, -22, 1.93, 3.92)
  const extent = (2.85 * span * 2.18 * common.uPixels[1]) / (view[3] * y)
  const gold = hill(q, -4.05, -1.82, -1.12, -0.144)
  return {
    quality: extent > 93,
    uCentre: [...translation, span],
    uBody: body,
    uJoints: gesture.bones,
    uFlex: gesture.flex,
    uPassing: [role, visibility, gold, q],
  }
}

function visible(centre, span, view) {
  const [x, y, z] = centre
  if (y < 2.71) return false
  const [cx, cy, w, h] = view
  const radius = span * 1.3 + 0.023
  const cuts = (value, mid, range) => {
    const edge = mid + (value > mid * y ? 0.5 : -0.5) * range
    return Math.abs(value - mid * y) - range * y * 0.5 > radius * Math.hypot(2.85, edge)
  }
  return !cuts(x * 2.85, cx, w) && !cuts((5.3 - z) * 2.85, cy - 0.786, h)
}

function companion(path, time, phase, span, weight, warm, common, partner, glance = 0) {
  const dt = 0.021
  const centre = path(time)
  if (!weight || (!partner && !visible(centre, span, common.uView))) return null
  const before = path(time - dt),
    after = path(time + dt)
  const velocity = after.map((v, i) => (v - before[i]) / (2 * dt))
  const acceleration = after.map((v, i) => (v + before[i] - 2 * centre[i]) / (dt * dt))
  const yaw = atan2(velocity[1], velocity[0])
  const pitch = -atan2(velocity[2], Math.hypot(...velocity.slice(0, 2)))
  const lateral = acceleration[1] * cos(yaw) - acceleration[0] * sin(yaw)
  const bank = 0.909 * tanh(-lateral / max(4.1, 9.81 + acceleration[2]))
  const trim = 0.36 * sin(time * 2.05 + phase)
  const head = [
    -0.746 * bank,
    -0.383 * pitch + 0.043 * cos(phase + time * 1.76) + 0.424 * abs(glance),
    -0.12 * bank + 0.082 * sin(phase + 0.716 * time) + (partner?.look ?? 0) + glance,
  ]
  const gesture = pose(
    time * (partner?.tempo ?? 1) + phase,
    bank,
    trim,
    head,
    1,
    phase,
    partner?.power
  )
  const body = xyz(bank, pitch, yaw)
  const translation = add(partner?.centre ?? centre, rotate(body, [0, 0, gesture.lift]))
  return {
    quality: false,
    uCentre: [...translation, span],
    uBody: body,
    uJoints: gesture.bones,
    uFlex: gesture.flex,
    uPassing: [partner ? 3 : 1, weight, warm, time],
  }
}

function escort(gate, common, cast) {
  const { time, seed, locked } = gate
  if (time < -8.16 || time > 9.26) return
  const width = common.uWorld[2]
  const frame = mix(0.613, 1, ease(0.515, 1.41, width))
  const flow = random(seed, 780)
  const side = flow() < 0.5 ? -1 : 1
  const n = Math.round(flow(24, 32))
  for (let i = 0; i < n; i++) {
    const r = random(seed, 1910 + i)
    const phase = r(0, sun)
    const sign = i % 2 ? -side : side
    const position = (i + r(0.036, 1.56)) / n
    const beat = mix(-3.47, 7.55, position) + 0.47 * sin(position * 9.41 + phase)
    const q = time - beat
    if (q > 1.26 || q < -7.4) continue
    const drift = r(7.3, 11.8) * (locked ? 0.752 : 0.901)
    const lift = r(-0.53, 1.17)
    const orbit = sign * r(0.17, 0.54)
    const initial = r(-1.28, 1.29)
    const bias = r(-0.21, 0.49)
    const lean = r(0.49, 1.32)
    const curve = r(0.38, 0.82)
    const scale = r(0.462, 0.571)
    const twist = r(1.63, 5.68)
    const path = (u) => {
      const bend = 0.571 * Math.log1p(exp((u + 0.557) / 0.571))
      const y = 6.37 - drift * (u - 0.337 * bend)
      const dx = cos(u * 0.81 + phase)
      const a = initial + orbit * u + 0.19 * dx
      const d = 1.19 + 0.56 * lean + (0.061 + 0.034 * bias) * y
      const width = sign * (0.27 + abs(cos(a)) * d * curve + twist * 0.347 * bend)
      const x = frame * (width + u * (0.37 * dx - 0.063)) - 0.037 * y
      const z =
        5.3 +
        (0.075 + 0.047 * bias) * y +
        (d * 0.798 + twist * 0.194 * bend) * sin(a) +
        0.32 * lift +
        0.124 * sin(u * 1.51 + phase)
      return [x, y, z]
    }
    const strength =
      hill(time, -8.14, -4.85, 7.16, 9.17) *
      hill(q, -7.33, -4.38, 0.206, 0.59) *
      ease(2.8, 4.37, path(q)[1])
    const lead = q + 0.29 * cos(phase)
    const glance = sign * (0.34 + 0.18 * sin(phase)) * hill(lead, -1.46, -0.53, 0.22, 1.06)
    const warmth = 0.59 * common.uShaft[1]
    const item = companion(path, q, phase, scale, strength, warmth, common, null, glance)
    if (item) cast.push(item)
  }
  for (let i = 0; i < 5; i++) {
    const sign = i % 2 ? side : -side
    const top = i === 1 || i === 3 ? 1 : -1
    const v = time - mix(-2.54, 5.1, i / 4) - flow(-0.365, 0.36)
    const depth = flow(5.8, 10.43)
    const speed = flow(4.26, 6.19) * (locked ? 0.846 : 1)
    const phase = flow(0, sun)
    const trim = flow(0.068, 0.346)
    const path = (q) => {
      const d = depth - 2.58 * q + 0.61 * q * q
      const x = sign * (1.15 + speed * q) + 0.492 * sin(q * 1.156 + phase)
      const z =
        5.3 +
        0.079 * d +
        top * (0.116 * d + 0.197 + trim - 0.59 * q * q) +
        0.173 * sin(3.4 * q + phase)
      return [x, d, z]
    }
    const strength = hill(v, -3.48, -1.79, 1.46, 2.97)
    const item = companion(path, v, phase, 0.526, strength, 0.43 * common.uShaft[1], common)
    if (item) cast.push(item)
  }
}

function leadRoom({ across, down, scale }, ratio) {
  if (scale < 1) return 0
  if (down !== 0) return min(0.109, 0.125 * ratio)
  return across !== 0 ? 0.14 : 0
}

function lonePass(data, entry, common, hold) {
  const { across, down, scale } = hold.lane
  const { q, seed } = entry
  const [cx, cy, w, h] = common.uWorld
  const r = random(seed, 893)
  const sign = r() < 0.71 ? 1 : -1
  const a = abs(q)
  const k = clamp((a - 0.48) / 2.79)
  const pace = r(0.13, 0.19)
  const u =
    pace * q + (1 - pace) * Math.sign(q) * (2.79 * k * k * k * (1 - 0.5 * k) + max(0, a - 3.27))
  const [x, y, z, roll, pitch, yaw, nod, raise, look] = readTrack(data, u, 0)
  const [x0, y0, z0] = readTrack(data, 0, 0)
  const room = max(4.08 / (h * scale), 2.78 / w)
  const pair = scale === 1 ? ease(2.56, 3.14, w / h) * (1 - ease(4.13, 4.98, w / h)) : 0
  const offset = mix(-0.022 * min(w, h), 0.077 * w, pair) - h * leadRoom(hold.lane, w / h)
  const depth = room + (y - y0) * 0.631
  const px = sign * ((x - x0) * 0.965 + (offset * room) / 2.85) + ((cx + across * h) * depth) / 2.85
  const lift = (z - z0) * 0.635 + (cy - 0.786) * (depth - room) * 0.109
  const centre = [
    px,
    depth,
    5.3 + ((0.786 - cy - (down + 0.006 * scale) * h) * depth) / 2.85 + lift,
  ]
  const opacity = hold.solo
  if (!opacity || !visible(centre, 0.535, common.uView)) return null
  const view = hill(u, -0.389, -0.091, 0.183, 0.527)
  const bank = mix(roll, 1.036 + 0.084 * sin(4.16 * u + 0.43), view)
  const forward = yaw + 0.053 * sin(2.98 * u) + 0.177 * view
  const head = [
    sign * (nod - 0.78 * (bank - roll)),
    raise - 0.026 * view,
    sign * (look - 0.036 * view),
  ]
  const rate = (readTrack(data, u + 0.016, 0)[3] - readTrack(data, u - 0.016, 0)[3]) * 31.25
  const poseNow = pose(u, bank * sign, rate * sign, head, 0, r(0, sun))
  const rotation = xyz(bank * sign, pitch + 0.049 * view, sign === 1 ? forward : PI - forward)
  const actual = add(centre, rotate(rotation, [0, 0, poseNow.lift]))
  return {
    quality: depth < 65,
    uCentre: [...actual, 0.535],
    uBody: rotation,
    uJoints: poseNow.bones,
    uFlex: poseNow.flex,
    uPassing: [0, opacity, 0.09 * view, u],
  }
}

function suspendedFlock(hold, common, cast) {
  const { time, seed, weight } = hold
  if (!weight) return
  const [cx, cy, w, h] = hold.frame
  const { across, down, scale } = hold.lane
  const ratio = w / h
  const flow = random(seed, 425)
  const side = flow() < 0.5 ? -1 : 1
  const count = 8 + Math.round(min(5.4, ratio) * 7.58)
  const perches = []
  const middle = -(random(seed, 893)() < 0.71 ? 1 : -1) * 0.024
  const lane = scale === 1 && ratio > 3.14 && ratio < 4.13 ? 0.078 * ratio : 0
  const pathX = middle - Math.sign(middle) * (lane - leadRoom(hold.lane, ratio)) + across
  for (let i = 0; i < count; i++) {
    const r = random(seed, 18870 + i)
    const factor = r()
    const depth = (6.19 + 0.81 * i + factor * 13.16) / h
    const size = 2.85 / (h * depth)
    let x, y
    for (let j = 0; j < 11; j++) {
      x = r(-0.524, 0.524) * ratio
      y = r(-0.524, 0.531)
      if (
        abs(x - pathX) < min(0.304 * scale + 0.21 * size, ratio * 0.394) &&
        abs(y - down) < 0.39 * scale
      )
        continue
      if (perches.every((p) => Math.hypot(x - p.x, y - p.y) > 0.483 * (size + p.size))) break
    }
    if (
      abs(x - pathX) < min(0.29 * scale + 0.14 * size, ratio * 0.378) &&
      abs(y - down) < 0.39 * scale
    )
      continue
    perches.push({ x, y, size })
    const drift = side * (r() > 0.28 ? 1 : -1)
    const phase = r(0, sun)
    const waver = r(0.78, 1.82)
    const angle = r(0.68, 1.79)
    const speed = r(6.51, 11.7)
    const height = r(-0.722, 0.913)
    const frame = r(0.48, 0.571)
    const radius = r(0.91, 2.71)
    const delay = 0.44 + (side * x * 0.583) / ratio + 0.47 * (1 - factor)
    const q = suspended(time - delay)
    const path = (v) => {
      const x0 = ((cx + x * h) * depth) / 2.85
      const z0 = 5.3 + ((0.786 - cy - y * h) * depth) / 2.85
      const turn = sin(v * angle + phase) - sin(phase)
      const sweep = cos(v * waver + phase) - cos(phase)
      const z = z0 + height * v + 0.59 * turn
      const d = depth + radius * sweep + 1.37 * turn
      return [x0 + drift * speed * v, d, max(1.4, z)]
    }
    const bird = companion(path, q, phase, frame, weight, 0.046, common)
    if (bird) cast.push(bird)
  }
}

function overWater(bird, common, result, warm, low) {
  const { path, q, phase, span, opacity, witness } = bird
  const [east, north, up] = common.uTravel
  const [x, y, z] = path(q)
  const centre = [x - east, y - north, z - up]
  const weight = low ? opacity * ease(2.71, 3.91, centre[1]) : opacity
  if (!weight) return
  const image = [centre[0], centre[1], -z - up]
  const seen = visible(centre, span, common.uView)
  const mirror =
    common.uSummit[3] < 1 && z < (low ? 12 : 17) && visible(image, span * 2.1, common.uWorld)
  if (!seen && !mirror) return
  const m = companion(path, q, phase, span, weight, warm, common, { ...bird, centre })
  if (seen) {
    if (bird.detail) {
      const pixels = (2.18 * 2.85 * span * common.uFilm[3]) / (centre[1] * common.uWorld[3])
      m.quality = pixels > 48
    }
    if (witness) {
      m.quality = true
      m.uPassing[0] = 0
    }
    result.push(m)
  }
  if (mirror) {
    const fade = low ? ease(6, 12, z) : ease(8, 17, z)
    result.push({ ...m, uPassing: [4, weight * (1 - fade), warm, q] })
  }
}

function riverBirds(g, common, result, visibility) {
  const { q } = g
  const opacity = visibility * hill(q, -38.8, -28, 29.1, 38.81)
  if (!opacity) return
  const warm = 0.31 * g.clearing + 0.09 * common.uSun[2]
  for (let i = 0; i < g.count; i++) {
    overWater({ ...crossing(g, i), q, opacity }, common, result, warm, false)
  }
}

function flight(data, shot) {
  const result = shot.passes
    .map((entry) =>
      entry.still ? lonePass(data, entry, shot.common, shot.hold) : cast(data, entry, shot.common)
    )
    .filter(Boolean)
  if (shot.gate) escort(shot.gate, shot.common, result)
  if (shot.hold) suspendedFlock(shot.hold, shot.common, result)
  const { river } = shot
  const inlet = river && !river.fixed ? 1 - shot.common.uFalls[3] : 1
  for (const g of shot.groups) {
    if (river?.fixed && river.witness && abs(g.at - river.at - river.turn) < 46) continue
    riverBirds(g, shot.common, result, inlet)
  }
  if (shot.coast) {
    const { common } = shot
    for (const bird of overPoint(shot.coast, common.uWorld[2] / common.uWorld[3])) {
      overWater(bird, common, result, 0.109 + 0.41 * common.uSun[2], false)
    }
  }
  if (shot.skimming) {
    const { site, time } = shot.skimming
    const { common } = shot
    for (const bird of skimmers(site, time)) {
      overWater(bird, common, result, common.uSun[2] * 0.51, true)
    }
  }
  if (shot.reach) {
    const { site, time } = shot.reach
    const { common } = shot
    const camera = site.fixed ? { ...common, uTravel: common.uStrait } : common
    for (const bird of upriver(site, time)) {
      overWater(bird, camera, result, 0.147 + 0.522 * common.uSun[2], true)
    }
  }
  if (shot.pursuit) {
    for (const bird of chase(shot.pursuit)) {
      overWater(bird, shot.common, result, 0.219 + 0.6 * shot.common.uSun[2], true)
    }
  }
  if (shot.river) {
    const { common } = shot
    const [east, north, z] = common.uFalls
    const camera = { ...common, uTravel: [east, north, z - 5.3, 0] }
    const aspect = common.uWorld[2] / common.uWorld[3]
    for (const bird of riverFlight(shot.river, aspect)) {
      overWater(bird, camera, result, 0.167 + 0.416 * common.uSun[2], true)
    }
  }
  if (shot.crossing) {
    const { common } = shot
    const [east, north, z] = common.uSummit
    const camera = { ...common, uTravel: [east, north, z - 5.3, 0] }
    const aspect = common.uWorld[2] / common.uWorld[3]
    for (const bird of highFlight(shot.crossing, aspect)) {
      overWater(bird, camera, result, 0.093 + 0.421 * common.uSun[2], true)
    }
  }
  if (shot.ascent) {
    const { site, time } = shot.ascent
    const common = shot.common
    for (const bird of ascent(site, time)) {
      const { path, q, phase, span } = bird
      const centre = path(q).map((v, i) => v - common.uTravel[i])
      if (!visible(centre, span, common.uView)) continue
      const weight = ease(2.71, 3.92, centre[1]) * (1 - ease(18, 31.74, q))
      const m = companion(path, q, phase, span, weight, 0.54 * common.uSun[2], common, {
        ...bird,
        centre,
      })
      if (m) result.push({ ...m, quality: true })
    }
  }
  return result
}

export { pose, flight, rotate, xyz, multiply, navigate, routeStyle }
