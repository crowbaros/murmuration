import { clamp, mix, hill, ease, random, sun } from './weather.mjs'

const { cos, sin, tanh, atan2, abs, max, min, sign } = Math
const paths = new Map()
function journey(seed) {
  const r = random(seed, 7305)
  const speed = r(9.73, 10.98),
    tempo = r(0.936, 1.033),
    mark = r(-0.046, 0.076)
  const approach = r(0.49, 0.661),
    away = r(0.48, 0.657)
  const turn = r(0.456, 0.631)
  const start = r(3.24, 3.87),
    end = r(2.52, 3.12)
  const swing = r(0.844, 1.106),
    exit = r(0.841, 1.16)
  const wave = r(0, sun),
    phase = r(0, sun)
  const centre = r(20.8, 24.34),
    height = r(7.26, 8.13)
  const heading = (q) =>
    -approach +
    approach * (1 + tanh((tempo * q + start) / swing)) -
    0.5 * (approach + away) * (1 + tanh((tempo * q - mark) / turn)) +
    away * (1 + tanh((tempo * q - end) / exit))
  const altitude = (q) =>
    height +
    0.23 * sin(1.327 * q + wave) +
    0.456 * cos(0.641 * q + 0.6 * wave) +
    1.17 * (1 - ease(-6.4, -1.17, q)) +
    2.27 * ease(0.78, 5.84, q)
  const pace = (q) =>
    speed + 0.553 * cos(q * 0.81 + wave) - 0.562 * hill(q, -1.6, -0.29, 0.51, 1.64)
  const hz = 120,
    reach = 15,
    mid = hz * reach,
    line = new Float64Array((mid * 2 + 1) * 2)
  function velocity(q) {
    const a = heading(q),
      v = pace(q)
    return [cos(a) * v, sin(a) * v]
  }
  line[2 * mid + 1] = centre
  for (const side of [-1, 1]) {
    for (let i = 1; i <= mid; i++) {
      const j = (mid + side * i) * 2
      const [dx, dy] = velocity((side * (i - 0.5)) / hz)
      line[j] = line[j - side * 2] + (dx * side) / hz
      line[j + 1] = line[j + 1 - side * 2] + (dy * side) / hz
    }
  }
  function centreAt(q) {
    const u = clamp(q * hz + mid, 0, mid * 2 - 0.00001)
    const i = Math.floor(u)
    const k = i * 2
    const p = u - i
    const a = (i - mid) / hz
    const before = velocity(a)
    const after = velocity(a + 1 / hz)
    const at = (j) => {
      const x = line[k + j],
        y = line[k + 2 + j]
      return (
        mix(x, y, p * p * (3 - 2 * p)) + (p * (1 - p) * ((1 - p) * before[j] - p * after[j])) / hz
      )
    }
    return [at(0), at(1), altitude(q)]
  }
  const step = 1 / 80
  const bank = (q) => {
    const yawRate = (heading(q + step) - heading(q - step)) / (2 * step)
    const g = 9.81 + (altitude(q + step) + altitude(q - step) - 2 * altitude(q)) / (step * step)
    return atan2(-yawRate * pace(q), g)
  }
  function action(q) {
    const roll = bank(q),
      rate = (bank(q + step) - bank(q - step)) / (2 * step)
    const yaw = heading(q)
    const pitch =
      -atan2((altitude(q + step) - altitude(q - step)) / (2 * step), pace(q)) -
      0.081 * ease(0.41, 0.91, abs(roll))
    const glance = hill(q, -1.98, -1.48, -1.18, -0.767)
    const attention = hill(q, 0.29, 0.49, 0.71, 1.15)
    const head = [
      -0.853 * roll - 0.036 * rate + 0.038 * cos(q * 2.18 + wave),
      -0.697 * pitch + 0.035 * sin(q * 2.79 + phase) + 0.127 * glance - 0.042 * attention,
      -0.181 * roll -
        0.028 * rate -
        0.374 * glance +
        0.139 * attention +
        0.036 * sin(3.53 * q + phase),
    ]
    const u = tempo * q
    const glide = max(
      hill(u, -1.76, -1.17, 0.786, 1.28),
      hill(u, 2.03, 2.56, 3.09, 3.53),
      hill(u, -4.49, -3.95, -3.18, -2.75)
    )
    const power = (1 - glide) * (0.85 + 0.119 * cos(q * 2.31 + phase))
    return { roll, rate, pitch, yaw, head, phase, power, beat: u }
  }
  return { centreAt, action }
}

function glidePath(seed) {
  if (!paths.has(seed)) {
    if (paths.size >= 8) paths.clear()
    paths.set(seed, journey(seed))
  }
  return paths.get(seed)
}

function drift(q) {
  const p = clamp((abs(q) - 2.45) / 4.6)
  return abs(q) < 2.45 ? q : sign(q) * (2.45 + 4.6 * (p - 2.5 * p ** 4 + 3 * p ** 5 - p ** 6))
}

function paceBird(q, seed, world, travel) {
  const weight = hill(q, -30.51, -6.85, 6.85, 34.17)
  if (!weight) return travel
  const [cx, cy, w, h] = world
  const t = drift(q)
  const [x, y, z] = glidePath(seed).centreAt(t)
  const d = max(4.24 / h, 4.08 / w) + 0.315 * t * t
  const ratio = w / h
  const stacked = hill(ratio, 0.72, 0.86, 0.94, 1.1)
  const pair = hill(ratio, 2.6, 3.13, 4.16, 4.81)
  const aimX = cx + mix((-0.115 + 0.048 * t) * min(h, w * 0.81), -0.179 * w + 0.061 * t * h, pair)
  const aimY = cy + h * (-0.039 + 0.027 * sin(1.24 * t) - 0.117 * stacked)
  const camera = [x - (aimX * d) / 2.85, y - d, z - 5.3 - ((0.786 - aimY) * d) / 2.85, 0]
  return travel.map((v, i) => mix(v, camera[i], weight))
}

export { glidePath, paceBird }
