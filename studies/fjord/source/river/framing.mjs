import { clamp, ease, mix } from './weather.mjs'

function settle(value, lo, hi, room) {
  const radius = Math.min((hi - lo) * 0.5, room)
  const corner = (distance) => {
    if (distance <= -radius) return 0
    if (distance >= radius) return distance
    const p = 0.5 + (0.5 * distance) / radius
    return radius * p * p * p * (2 - p)
  }
  if (value < lo + radius) return lo + corner(value - lo)
  if (value > hi - radius) return hi - corner(hi - value)
  return value
}

function viewfinder({ x, y, zoom }, ratio, inland = 0) {
  const h = Math.min(1, 5.41 / ratio) / zoom
  const w = ratio * h
  const east = settle(x, -2.825 + w * 0.5, 2.825 - w * 0.5, 0.061)
  const low = settle(y, -0.06 + h * 0.5, 1.06 - h * 0.5, 0.037)
  return [east, mix(low, y, inland), w, h]
}

function flightLane(panel, ratio) {
  if (!panel) return { across: 0, down: 0, scale: 1 }
  const [left, top, w, h] = panel
  const x = left + 0.5 * w - 0.5
  const y = top + 0.5 * h - 0.5
  const stack = w === 1 && h < 0.5
  if (stack || (w >= 0.5 && w < 1 && h < 1))
    return {
      across: x * ratio,
      down: y,
      scale: Math.max(0.25, h),
      width: w * ratio,
      opposite: left === 0 || left + w >= 1 - Number.EPSILON ? (1 - w) * ratio : 0,
      skyTop: stack ? 0 : top,
    }
  const horizontal = (0.5 * w - Math.abs(x)) * ratio
  const vertical = 0.5 * h - Math.abs(y)
  return {
    across: w > 0.5 ? Math.sign(x) * clamp(0.58 - horizontal, 0, 0.27) : 0,
    down: h >= 0.5 ? Math.sign(y) * clamp(0.082 - vertical, 0, 0.082) : 0,
    scale: 1,
  }
}

function greatFlight({ across, scale, width, opposite, skyTop }, heading) {
  const approachingJoin = heading * across < 0
  if (scale === 1) return { offset: approachingJoin ? across : 0, spread: 1, altitude: 0.379 }
  if (skyTop > 0.407 && opposite > 0.45) {
    const span = clamp((opposite - 0.15) / 0.96, 0.25, 0.58)
    return {
      offset: -Math.sign(across) * (width * 0.5 + 0.027) - heading * 0.041,
      spread: Math.sqrt(span),
      altitude: 0.7 - 0.42 * span,
    }
  }
  const left = across - 0.5 * width
  const ridge = (0.388 - skyTop) / 0.4
  const valley = (0.52 - skyTop - left) / 1.27
  const ceiling = heading > 0 ? Math.max(ridge, valley) : scale
  const span = clamp(Math.min((0.68 - skyTop) / 0.76, ceiling), 0.25, scale)
  const margin = approachingJoin ? 0.51 * span + 0.087 : 0.47 * span + 0.032
  const room = Math.max(0, 0.5 * width - margin)
  const target = -0.064 - heading * (0.26 * span + 0.036)
  const aim = mix(across, target, ease(0.02, 0.14, skyTop))
  const centre = heading < 0 ? Math.max(aim, -0.632 + 0.35 * span) : aim
  const turn = clamp(centre - across, -room, room)
  return {
    offset: across + turn,
    spread: Math.sqrt(span),
    altitude: 0.786 - 0.4 * span - skyTop,
  }
}

export { settle, viewfinder, flightLane, greatFlight }
