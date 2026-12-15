import assert from 'node:assert/strict'
import { test } from 'node:test'
import fs from 'node:fs'
import { score, screening } from './currents.mjs'
import { rotate, multiply, flight } from './flight.mjs'
const bytes = fs.readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const tracks = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4)
const sum = (a, b) => a.map((x, i) => x + b[i])
function apply(part, index, local) {
  const bones = part.uJoints
  const q = bones.slice(index * 8, index * 8 + 4)
  const d = bones.slice(index * 8 + 4, index * 8 + 8)
  const shift = multiply(d, [-q[0], -q[1], -q[2], q[3]])
    .slice(0, 3)
    .map((v) => 2 * v)
  const pos = rotate(part.uBody, sum(shift, rotate(q, local))).map((v) => v * part.uCentre[3])
  return sum(pos, part.uCentre)
}
function framing(width, height, locked) {
  const limits = [99, 99, 99, 99]
  let minx = 99,
    miny = 1,
    maxy = 0,
    clipped = 0,
    primary = 0
  const total = 1024
  for (let seed = 0; seed <= total; seed++) {
    const base = 691,
      cue = screening(seed === total ? 'encounter' : 'witness', base, seed)
    let min = [99, 99, 99, 99],
      primaryOk = true
    for (const q of [-0.117, 0, 0.117]) {
      const s = score(cue.visitor + q, width, height, { cue, locked })
      const part = flight(tracks, s).find((v) => v.uPassing[0] === 0)
      if (!part) {
        min[0] = -1
        if (!q) primaryOk = false
        continue
      }
      const [cx, cy, w, h] = s.common.uView
      const front = (p) => [
        0.5 + ((2.85 * p[0]) / p[1] - cx) / w,
        0.5 + (0.786 - (2.85 * (p[2] - 5.3)) / p[1] - cy) / h,
      ]
      const tip = front(apply(part, 1, [0.4857, 0, 0.0356]))
      const mid = front(apply(part, 1, [0.274, -0.07, 0.0689]))
      if (!q) {
        minx = Math.min(minx, Math.abs(mid[0] - 0.5))

        miny = Math.min(miny, mid[1])
        maxy = Math.max(maxy, mid[1])
      }
      for (const v of [
        tip,
        front(apply(part, 6, [-0.13, -1.14, 0.047])),
        front(apply(part, 10, [-0.135, 1.139, 0.03])),
        front(apply(part, 6, [0.13, -1, 0.0])),
        front(apply(part, 10, [0.13, 1, 0.0])),
        front(apply(part, 2, [-0.604, 0, -0.029])),
      ]) {
        const margins = [v[0], 1 - v[0], v[1], 1 - v[1]]
        margins.forEach((m, i) => {
          min[i] = Math.min(m, min[i])
          limits[i] = Math.min(limits[i], m)
        })
        if (!q && Math.min(...margins) < 0) primaryOk = false
      }
    }
    if (Math.min(...min) < 0) clipped++
    if (!primaryOk) primary++
  }
  assert.equal(primary, 0, 'cropped at the bank')
  assert.equal(clipped, 0, 'cropped during the reveal')
  assert.ok(Math.min(...limits) > 0.01, JSON.stringify(limits))
  if (width / height >= 3.5) assert.ok(minx > 0.025)
  if (width === 3840 && height === 4320) assert.ok(miny > 0.07 && maxy < 0.47)
}

for (const [width, height] of [
  [960, 1920],
  [1080, 1920],
  [3840, 4320],
  [1280, 1024],
  [1920, 1080],
  [5120, 1440],
  [7680, 2160],
  [11520, 2160],
]) {
  test('the bank fits ' + width + ' × ' + height + ' with a moving and a fixed camera', () => {
    framing(width, height, false)
    framing(width, height, true)
  })
}

test('two approaching profiles show a clear eye and a lowered bill at 4K', () => {
  for (const [time, locked, cue] of [
    [91280 + 982 + 307 / 60, false, undefined],
    [691 + 8.85, true, screening('passage', 691, 9801)],
  ]) {
    const s = score(time, 3840, 2160, { cue, locked })
    const [cx, cy, w, h] = s.common.uView
    const pixel = ([x, y, z]) => [
      3840 * (0.5 + ((2.85 * x) / y - cx) / w),
      2160 * (0.5 + (0.786 - (2.85 * (z - 5.3)) / y - cy) / h),
    ]
    const visitors = flight(tracks, s).filter((bird) => {
      if (bird.uPassing[0] !== 1) return false
      const [x, y] = pixel(bird.uCentre)
      return x > 3000 && x < 3600 && y > 200 && y < 500
    })
    assert.equal(visitors.length, 1)
    const bird = visitors[0]
    const [x, y] = pixel(apply(bird, 1, [0.274, -0.071, 0.069]))
    const [tip, height] = pixel(apply(bird, 1, [0.4857, 0, 0.0356]))
    assert.ok(tip - x > 36 && tip - x < 60)
    assert.ok(height > y && height - y < 20)
  }
})
