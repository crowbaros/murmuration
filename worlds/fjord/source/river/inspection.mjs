import { clamp, hill, mix } from './weather.mjs'
import { gazePanel, settle } from './framing.mjs'

function smooth(a, b, x) {
  const v = clamp((x - a) / (b - a))
  return v * v * (3 - 2 * v)
}

function turn(x, y, angle) {
  const c = Math.cos(angle)
  const s = Math.sin(angle)
  return [x * c - y * s, x * s + y * c]
}

function eyesAt(band, ratio, x) {
  const [t, distance, speed, side] = band.uBand
  const phase = band.uWind[2]
  const q = (t - 0.568) * (0.927 + 0.043 * (phase - 0.5))
  const pause = 0.631 * Math.exp(-0.215 * q * q)
  const yaw = 0.997 * Math.tanh(0.284 * q * (1 - pause)) + 0.078 * (phase - 0.5)
  const pitch = 0.238 + 0.146 * Math.cos(0.474 * t - 0.252) + 0.043 * phase
  const tilt = 0.049 * Math.sin(0.467 * t - 0.38) + 0.079 * (phase - 0.5)
  const shape = (a, b, c, d) => smooth(a, b, ratio) * (1 - smooth(c, d, ratio))
  const tall = 1 - smooth(0.71, 1.43, ratio)
  const dual = shape(2.52, 3.1, 4.1, 4.85)
  const stack = shape(0.64, 0.846, 0.937, 1.17)
  const mixed = shape(1.831, 2.031, 2.262, 2.506)
  const wide = Math.min(1, 5.41 / ratio)
  const framed = band.uShape[3]
  const span = framed || clamp(ratio / 0.998, 0.356, 1) * (1 - 0.19 * stack) * wide
  const scale = (2.27 + 0.13 * phase) * span
  const nod = 0.017 * Math.cos(0.385 * t - 0.092)
  const level = framed
    ? band.uWind[0] + span * nod
    : wide < 1
      ? 0.286 + (0.171 + nod) * wide
      : 0.457 + nod + 0.059 * dual + 0.121 * stack
  const pace = t - 0.389 * 8.61 * Math.atan(t / 8.61)
  const pan = span * ((pace * speed * 2.85) / distance + 0.018)
  const aim = framed ? 0.16 * span : 0.189 * tall * span + 0.158 * mixed
  const hold = smooth(-14, -3.1, t) * (1 - smooth(3.4, 14, t))
  const shift = (framed ? band.uShape[2] : 0.611 * dual + tall * x) - side * hold * aim * yaw

  function eye(direction) {
    const [a, b] = turn(-0.0087, -0.0033, pitch)
    const [u, depth] = turn(0.0623 * direction, a, yaw)
    const [east, rise] = turn(u, b, tilt)
    const d = 1 + (depth * scale) / 2.85
    return [shift + (side * (east * scale + pan)) / d, 0.786 - level - (rise * scale) / d]
  }
  return { near: eye(1), far: eye(-1), span }
}

function throughEyes(band, panel, world, name) {
  const [x, y, width, height] = world
  const [t] = band.uBand
  if (Math.abs(t) >= 12) return
  const ratio = width / height
  const [left, top, w, h] = gazePanel(panel, ratio)
  const { near, far, span } = eyesAt(band, ratio, x)
  const detail = hill(t, -12, -6.6, 6.6, 12)
  const count = Math.round(band.number * detail)
  if (name === 'answer') {
    const weight = hill(t, -12, -0.75, 1.95, 12)
    const target = Math.min(height, Math.max(0.655 / h, 1.05 / (w * ratio)) * span)
    const level = height * (target / height) ** weight
    const across = target * ratio
    const aimX = (near[0] + far[0]) / 2 - (left + w / 2 - 0.5) * across
    const aimY = (near[1] + far[1]) / 2 + 0.08 * span - (top + h / 2 - 0.5) * target
    const cx = settle(aimX, -2.825 + across / 2, 2.825 - across / 2, 0.14)
    const cy = settle(aimY, -0.06 + target / 2, 1.06 - target / 2, 0.04)
    return { world: [mix(x, cx, weight), mix(y, cy, weight), level * ratio, level], count }
  }
  const single = name === 'catchlight'
  const weight = hill(t, -11.63, -0.67, 1.64, 11.55)
  const narrow = single ? hill(t, -8.77, -1.89, -1.65, 2.92) : 0
  const both = Math.max(0.237 / h, 0.563 / (w * ratio)) * span
  const one = Math.max(0.106 / h, 0.245 / (w * ratio)) * span
  const keep = Math.min(height, both)
  const level = height * (keep / height) ** weight * (Math.min(keep, one) / keep) ** narrow
  const towards = hill(t, -12, -2.44, 2.91, 12)
  const leading = single
    ? hill(t, -9.6, -2.3, -0.81, 2.57) - 0.17 * hill(t, 0.17, 2.76, 3.48, 7.47)
    : 0
  const centre = (i) => mix(0.5 * (near[i] + far[i]), near[i], leading)
  const cx = centre(0) - (left + w / 2 - 0.5) * ratio * level
  const cy = centre(1) - (top + 0.47 * h - 0.5) * level
  return {
    world: [mix(x, cx, towards), mix(y, cy, towards), level * ratio, level],
    count,
  }
}

export { eyesAt, throughEyes }
