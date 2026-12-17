import { ease, hill, mix, random } from './weather.mjs'
import { xyz, rotate, multiply } from './flight.mjs'

const { sin, atan2, hypot, min } = Math
const degrees = Math.PI / 180

function action(t) {
  const breathe = sin(t * 2.93 + 0.62 * sin(t * 0.817)) * 0.73 + 0.23 * sin(4.9 * t - 0.17)
  const tip = hill(t, 0.87, 1.22, 2.54, 2.97)
  const turn = hill(t, 3.06, 3.55, 8.42, 8.88)
  const look = hill(t, 4.82, 5.07, 7.13, 7.42)
  const press = hill(t, 6.08, 6.49, 7.65, 8.62)
  const settle = ease(9.41, 10.08, t)
  const neck = 1.3 * sin(0.84 * t + 0.6) + 0.35 * breathe
  const tail = sin(t * 1.68 + 0.57)
  const wing = hill(t, 8.98, 9.34, 9.37, 9.93)
  const blink = (at) => hill(t - at, -0.068, 0, 0.012, 0.102)
  return {
    eye: blink(3.165) + blink(8.59),
    pose: {
      uLookBody: [
        (1.05 * turn + 0.21 * breathe - 0.74 * settle) * degrees,
        (0.091 * breathe - 0.12 * turn) / 54.5,
        (0.118 * turn + 0.079 * press) / 54.5,
        (0.31 * tip - 0.29 * turn - 0.17 * press) / 54.5,
      ],
      uLookHead: xyz(
        (-0.6 + 4 * tip - 2.1 * turn - 4.3 * look) * degrees,
        (3.1 + neck - 3.8 * tip + 2.74 * turn + 2.36 * press - 2.5 * settle) * degrees,
        (-6.5 -
          4.67 * tip -
          29.3 * turn -
          12.6 * look +
          2.03 * press +
          7.63 * settle +
          0.94 * sin(1.39 * t)) *
          degrees
      ),
      uLookFan: xyz(
        0,
        0.372 + (-1.1 * turn + 1.29 * wing + 0.53 * tail) * degrees,
        (1.1 * turn + 0.19 * tail) * degrees
      ),
      uLookNear: xyz(
        0.48 * wing * degrees,
        (0.18 * breathe + 2.18 * wing) * degrees,
        0.45 * wing * degrees
      ),
      uLookFar: xyz(-0.19 * wing * degrees, (0.14 * breathe + 0.65 * wing) * degrees, 0),
      uLookLift: [
        (-0.086 * breathe - 0.431 * wing) / 54.5,
        (0.09 * wing) / 54.5,
        (0.068 * breathe + 0.121 * wing) / 54.5,
        (0.057 * wing) / 54.5,
      ],
    },
  }
}

function lens(enter, close, detail) {
  const x = 12.51 + 11.24 * close - 0.35 * detail
  const y = 221 - 92 * close - 26 * detail
  const z = 2.16 + 18.67 * close + 3.47 * detail
  const dx = -1.2 + 8.2 * close + 2.7 * detail - x
  const dz = 16.71 + 10.9 * close + 2.39 * detail - z
  const pitch = -atan2(dz, hypot(dx, y))
  const rotation = multiply(xyz(pitch, 0, 0), xyz(0, 0, atan2(dx, y)))
  const [a, b, c] = rotate(rotation, [-0.01 * x, 0.01 * y, -0.01 * z])
  return {
    centre: [a, b, 5.3 + c],
    rotation,
    focal: 66 + 18 * close + 14 * detail,
    close,
    detail,
    enter,
  }
}

function fromStone(t, watch, fixed) {
  if (watch?.lookout == null) return null
  const time = t - watch.lookout
  const enter = fixed ? 1 : hill(time, -8.5, -0.26, 16.8, 26.3)
  if (enter === 0) return null
  const detail = watch.profile ? (fixed ? 1 : 1 - ease(12.11, 23.95, time)) : 0
  const close = watch.profile ? detail : fixed ? 0 : hill(time, 0.27, 10.48, 12.23, 23.9)
  return { ...lens(enter, close, detail), time, fixed }
}

function quietVisit(watch) {
  return watch && !watch.last && watch.wait >= (watch.arrive ? 14 : 13)
}

function paired(ratio) {
  return hill(ratio, 2.61, 3.24, 4.09, 4.82)
}

function approachView(t, events, ratio) {
  const width = paired(ratio)
  if (!width) return 0
  let lead = 0
  for (const { watch, cue } of events) {
    if (cue || !quietVisit(watch)) continue
    const { at, wait, approach } = watch
    const q = t - at
    const pan = hill(q, -wait - approach - 17, -wait - 2.3, 2.7, approach + 20)
    const shift = mix(0.704, 1, ease(-wait + 1, -1.9, q))
    lead = Math.max(lead, pan * shift)
  }
  return lead * width
}

function linger(t, watch) {
  if (!quietVisit(watch)) return null
  const { seed, at, wait, arrive } = watch
  const r = random(seed, 6137)
  const alert = wait < 14.53 || r() < 0.53
  const q = t - at
  const start = -wait + (arrive ? 1.71 : 0.42)
  const end = -2.07
  const centre = mix(start, end, r(0.41, 0.55))
  const enter = hill(q, start, centre - 0.76, centre + 0.74, end)
  const close = r(0.07, 0.24) + r(0.15, 0.41) * hill(q, start, centre + 0.08, centre + 0.93, end)
  const check = q - centre + r(0.41, 1.06)
  const pause = r(1.62, 2.71)
  const glance = hill(check, -0.41, 0, pause, pause + 0.46)
  const lift = hill(check, 0.28, 0.62, pause - 0.5, pause - 0.11)
  let attention = null
  if (alert) {
    const roll = r(-0.119, -0.056) + 0.023 * lift
    const pitch = r(0.065, 0.119) - 0.042 * lift
    const yaw = r(-0.743, -0.567) - 0.073 * lift
    const release = min(pause, 2.14)
    const face =
      arrive && wait >= 16.5 && pause > 1.86
        ? hill(check, 0.32, 0.72, release - 0.56, release - 0.084)
        : 0
    const dip = hill(check, 0.49, 0.92, release - 0.55, release - 0.12)
    attention = {
      weight: glance,
      head: xyz(
        mix(roll, r(-0.04, 0.021), face),
        mix(pitch, r(0.247, 0.301) + 0.105 * dip, face) + 0.0061 * sin(check * 4.9),
        mix(yaw, r(-1.417, -1.363) - 0.091 * dip, face) + 0.0041 * sin(check * 3.8)
      ),
      blink: hill(check, -0.39, -0.321, -0.3, -0.217),
    }
  }
  return { lens: { ...lens(enter, close, 0), fixed: false }, attention, watch }
}

function portraitWindow([x, y, w, h], panel) {
  const [left, top, width, height] = panel
  return [x + w * (left + width / 2 - 0.5), y + h * (top + height / 2 - 0.5), w * width, h * height]
}

function placement(ratio, detail) {
  const mixed = hill(ratio, 1.85, 2.01, 2.15, 2.36)
  const pair = paired(ratio)
  const triple = ease(4.81, 5.29, ratio)
  const left =
    (0.107 + 0.052 * detail) * mixed +
    (0.224 + 0.086 * detail) * pair +
    (0.013 + 0.053 * detail) * triple
  return { left, mixed, spread: pair + triple }
}

function sensor(world, detail, fixed, panel) {
  const [x, y, w, h] = world
  const ratio = w / h
  const { left, mixed, spread } = panel
    ? { left: 0, mixed: 0, spread: 0 }
    : placement(ratio, detail)
  const stack = panel ? 0 : hill(ratio, 0.77, 0.85, 0.938, 1.02)
  const up = (0.034 + 0.151 * detail) * stack
  const room = fixed ? 0.836 : 1 - 0.115 * spread
  const width =
    min(2.4 * h, w * mix(1.04, 1, ease(1.15, 2.4, ratio))) * mix(1, mix(room, 0.71, mixed), detail)
  return [x - left * w, y - up * h, width]
}

function perch(view, camera, scene, options, attention, turnTo) {
  const [x, y, z] = view.uCentre
  const {
    enter,
    centre: [a, b, c],
    rotation,
    focal,
    close,
    detail,
    time,
  } = camera
  const panel = options.portrait
  const frame = panel ? portraitWindow(scene.uWorld, panel) : scene.uWorld
  const [cx, cy, width] = sensor(frame, detail, camera.fixed, panel)
  const scale = (width * focal) / 36
  const depth = mix(y, b, enter)
  const left = mix((2.85 * x) / y, (scale * a) / b, enter)
  const down = mix((2.85 * (5.3 - z)) / y, (scale * (5.3 - c)) / b, enter)
  const projection = mix(2.85, scale, enter)
  const act = options.reduced || time == null ? 0 : hill(time, -8, -0.25, 12.86, 17.37)
  view.uCentre = [(left * depth) / projection, depth, 5.3 - (down * depth) / projection, 0.545]
  view.uBody = turnTo(view.uBody, rotation, enter)
  const room = time == null ? 0.057 * frame[3] * ease(1.57, 2.32, frame[2] / frame[3]) : 0
  view.uLookLens = [cx * enter, mix(0.786, cy + room, enter), projection]
  view.uLookout[1] = act
  if (act > 0) {
    const { eye, pose } = action(time)
    Object.assign(view, pose)
    view.uVigil[0] = mix(view.uVigil[0], eye, act)
  }
  const focus = (0.0054 + 0.0042 * close) * frame[3]
  scene.uFocus[0] = mix(scene.uFocus[0], focus * attention, enter)
  return view
}

export { approachView, fromStone, linger, placement, portraitWindow, perch }
