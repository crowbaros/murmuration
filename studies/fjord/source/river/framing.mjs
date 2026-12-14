import { mix } from './weather.mjs'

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

export { settle, viewfinder }
