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

function frameHeight(ratio) {
  return Math.min(1, 5.41 / ratio)
}

function viewfinder({ x, y, zoom }, ratio, inland = 0) {
  const coast = 2.825
  const span = frameHeight(ratio) / zoom
  const width = ratio * span
  const w = settle(width, -2 * coast, 2 * coast, 0.04)
  const h = w === width ? span : w / ratio
  const east = settle(x, -coast + w * 0.5, coast - w * 0.5, 0.061)
  const low = settle(y, -0.06 + h * 0.5, 1.06 - h * 0.5, 0.037)
  return [east, mix(low, y, inland), w, h]
}

function paired([left, , w, h], ratio) {
  return (
    h === 1 &&
    ratio >= 3.1 &&
    ratio <= 4.1 &&
    Math.abs(w - 0.5) * ratio < 0.021 &&
    (left === 0 || left + w >= 1 - Number.EPSILON)
  )
}

function flightLane(panel, ratio) {
  if (!panel || paired(panel, ratio)) return { across: 0, down: 0, scale: 1 }
  const [left, top, w, h] = panel
  const x = left + 0.5 * w - 0.5
  const y = top + 0.5 * h - 0.5
  const stack = w === 1 && h < 0.5
  if (stack || (w < 1 && h < 1))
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
    across: w > 0.5 ? Math.sign(x) * clamp(0.58 - horizontal, 0, 0.39) : 0,
    down: h >= 0.5 ? Math.sign(y) * clamp(0.082 - vertical, 0, 0.082) : 0,
    scale: 1,
  }
}

function stillLane(panel, ratio) {
  const lane = flightLane(panel, ratio)
  if (!panel) return lane
  const [left, top, w, h] = panel
  if (w === 1 && h <= 0.5) return { across: 0, down: top + 0.5 * h - 0.5, scale: h }
  if (w === 1 || paired(panel, ratio)) return lane
  const width = w * ratio
  if (width < 1.21) {
    return {
      across: (left + 0.5 * w - 0.5) * ratio,
      down: top + 0.5 * h - 0.5,
      scale: Math.max(0.25, Math.min(h, width / 1.15)),
    }
  }
  if (h < 1 || w > 0.5) return lane
  const space = Math.min(0.66, 0.5 * width)
  const across = clamp(0, (left - 0.5) * ratio + space, (left + w - 0.5) * ratio - space)
  return { ...lane, across }
}

function greatCourse({ across, scale, width, opposite, skyTop }, heading) {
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
  const ceiling = heading > 0 ? Math.max(ridge, valley) : (0.42 - skyTop) / 0.4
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

function greatFlight(panel, ratio, heading, shore) {
  const lane = flightLane(panel, ratio)
  const course = greatCourse(lane, heading)
  const height = frameHeight(ratio)
  if (height === 1 && (!panel || panel[2] === 1 || paired(panel, ratio))) return course
  const [left, top, w, h] = panel ?? [0, 0, 1, 1]
  const equal = !shore && h === 1 && w === 0.5
  if (equal && height === 1) return course
  const level = clamp((ratio - 0.64) / (1.56 - 0.64))
  const aim = shore ? shore[0] * level * level * (3 - 2 * level) : 0
  const right = 1 - left - w
  const flank = Math.min(left, right)
  const high = top > 0.225 && flank * ratio > 0.45
  if (h === 1 || high) {
    const view = ratio * height
    const width = (high ? flank : w) * view
    const target = equal ? heading * 0.25 : left + w * 0.5 - 0.5
    const centre = (high ? -heading * (0.5 - flank * 0.5) : target) * view
    const span = Math.min(height, clamp(width / 0.94, 0.33, 1))
    const spread = Math.sqrt(span)
    const room = Math.max(0, width * 0.5 - 0.2 * span - 0.046 / height)
    const head = heading * (0.276 * span + 0.055 * spread) * Math.min(1, 0.62 * ratio)
    const bearing = clamp(head, centre - room, centre + room)
    const unshifted = aim === 0 && bearing === head
    if (unshifted && spread === 1) return course
    const offset = aim + (bearing - head)
    const normal = unshifted ? 0.379 : mix(0.441, 0.404, ease(4.55, 5.41, ratio))
    const altitude = high ? 0.488 : mix(normal, 0.286 + 0.118 * height, ease(1, 0.87, height))
    return { offset, spread, altitude }
  }
  if (!shore || lane.scale === 1) return course
  course.offset += aim
  course.altitude = Math.max(0.427, course.altitude + 0.5 - shore[1])
  return course
}

function gazePanel(panel, ratio) {
  if (!panel) return [0, 0, 1, 1]
  return paired(panel, ratio) ? [0.5, 0, 0.5, 1] : visibleSky(panel, ratio)
}

function visibleSky([left, top, w, h], ratio) {
  const right = 1 - left - w
  const side = Math.max(left, right)
  if (top > 0.225 && side * ratio > 0.45) {
    w = side
    left = left > right ? 0 : 1 - w
    top = 0
    h = 1
  } else if (w === 1 && top >= h) top = 0
  return [left, top, w, h]
}

function gazeFlight(panel, ratio, world, fromRock) {
  if (!panel) return
  const [x, , fraction, rows] = panel
  if (fraction === 1 && rows === 1) return
  const centred =
    rows === 1 &&
    Math.abs(2 * x + fraction - 1) < 0.001 &&
    fraction * ratio * frameHeight(ratio) > 1.3
  if (!fromRock && (paired(panel, ratio) || (centred && ratio >= 4.85))) return

  const [left, top, w, h] = visibleSky(panel, ratio)
  const height = frameHeight(ratio)
  const width = w * ratio * height
  const east = fromRock ? world[0] : (1 - ease(0.71, 1.43, ratio)) * world[0]
  const centre = east + (left + w * 0.5 - 0.5) * ratio * height
  const ceiling = (fromRock ? world[1] : 0.5) + (top - 0.5) * height
  const bottom = ceiling + h * height
  const ridge = centre < 0 && centre + width * 0.5 > 0.14 ? 0.41 : 0.33
  const spread = clamp(
    Math.min((width - 0.11) / 1.03, (h * height - 0.05) / 0.67, (ridge - ceiling) / 0.27),
    Math.min(0.28, 0.69 * width),
    1
  )
  const room = Math.max(0, width * 0.5 - 0.51 * spread - 0.042 / height)
  const offset = clamp(-0.051, centre - room, centre + room)
  const y = clamp(0.268, ceiling + 0.037 + 0.193 * spread, bottom - 0.034 - 0.384 * spread)
  return { offset, spread, altitude: 0.786 - y }
}

export { settle, frameHeight, viewfinder, stillLane, greatFlight, gazeFlight, gazePanel }
