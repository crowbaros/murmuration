import assert from 'node:assert/strict'
import { test } from 'node:test'
import { procession, score, screening } from './currents.mjs'
import { compose } from './director.mjs'
import { discover } from './vigil.mjs'
import { rotate } from './flight.mjs'

function study(t, options = {}, width = 3840, height = 1600) {
  const scene = score(t, width, height, options)
  const bird = discover(t, scene, options)
  return { scene, bird }
}
const watch = (i) => procession(i)[0].watch
const when = (i) => watch(i).at - watch(i).wait * 0.5

test('the camera can find the resting bird without a cue or a spectacle', () => {
  const { at, wait } = watch(1)
  const time = when(1)
  const { scene, bird } = study(time)
  assert.equal(scene.visit.at, at)
  assert.equal(bird.uLookout[0], 1)
  assert.equal(bird.uLookout[1], 0)
  assert.ok(bird.uLookLens[2] > 0)
  assert.equal(bird.uReach[0], 0)
  assert.ok(study(at - wait - 0.52).bird.uReach[0] > 0.98)
  assert.equal(study(at - wait).bird.uLookLens[2], 0)
  assert.equal(study(at - 1).bird.uLookLens[2], 0)
  assert.ok(study(at + 0.5).bird.uReach[0] > 0.98)
  assert.deepEqual(study(time, { natural: true }).bird, bird)
  assert.deepEqual(study(time, { cue: screening('lookout', 0, 9801) }).bird, bird)
  assert.deepEqual(study(time), { scene, bird })
  for (const mode of [{ locked: true }, { reduced: true }]) {
    for (const t of [at - wait, time, at + 0.1]) assert.equal(study(t, mode).bird, null)
  }
})

test('some visits reveal a look at the water and others a stroke of the wing', () => {
  const near = study(when(1)).bird
  const other = study(when(122)).bird
  assert.ok(near.uLookLens[2] > 0 && other.uLookLens[2] > 0)
  assert.notDeepEqual(near.uBody, other.uBody)
  assert.notDeepEqual(near.uHead, other.uHead)
  assert.equal(near.uGroom[0], 0)
  assert.ok(other.uGroom[0] > 0.2)
  assert.notDeepEqual(study(when(1) - 0.4).bird.uHead, near.uHead)
  assert.equal(study(when(10)).bird.uLookout[0], 0)
})

test('the waterfall stays clear of the edge through the close turn on the rock', () => {
  for (const width of [1440, 1620, 1728, 1920]) {
    let last
    for (let i = 0; i <= 21 * 30; i++) {
      const t = 383722 + i / 30
      const { scene } = study(t, { natural: true }, width, 1080)
      const [cx, , w] = scene.common.uWorld
      const right = cx + w / 2
      assert.ok(right > 0.61, [width, t, right].join(' '))
      if (last) assert.ok(Math.abs(right - last) < 0.003)
      last = right
    }
  }
})

test('the close view is continuous at the lens changes and follows the chosen panel', () => {
  const { at, wait } = watch(1)
  const portrait = [0, 0.1, 0.625, 0.8]
  const view = (t) => study(t, { portrait }, 3840, 2160)
  const baseline = view(when(1))
  const opposite = study(when(1), { portrait: [0.375, 0.1, 0.625, 0.8] }, 3840, 2160)
  assert.notDeepEqual(baseline.scene.common.uWorld, opposite.scene.common.uWorld)
  assert.deepEqual(baseline.bird.uHead, opposite.bird.uHead)
  let last
  const step = 1 / 60
  const vector = ({ scene, bird }) => {
    const {
      uWorld: [cx, cy, w, h],
    } = scene.common
    const [x, y, z] = bird.uCentre
    const [a, b, f] = bird.uLookLens[2] ? bird.uLookLens : [0, 0.786, 2.85]
    return [
      cx,
      cy,
      w,
      h,
      (a + (x * f) / y - cx) / w,
      (b + ((5.3 - z) * f) / y - cy) / h,
      f / y / h,
      ...bird.uBody,
    ]
  }
  for (let t = at - wait; t < at - 1.5; t += step) {
    const now = vector(view(t))
    assert.ok(now.every(Number.isFinite))
    if (last)
      assert.ok(
        now.every((v, i) => Math.abs(v - last[i]) < 0.026),
        [t, last, now]
      )
    last = now
  }
})

test('the Witness lands and lifts against the open inlet on a wide desk', () => {
  const { at, wait } = watch(1)
  for (const options of [{}, { portrait: [0, 0, 0.5, 1] }]) {
    for (const t of [at - wait - 0.18, at - wait, at + 0.14]) {
      const { scene, bird } = study(t, options, 7680, 2160)
      const [x, y, z] = bird.uCentre
      const [cx, , width] = scene.common.uWorld
      const east = (2.85 * x) / y
      const down = 0.786 + (2.85 * (5.3 - z)) / y
      assert.ok(east > -0.26 && east < 0.15, String(east))
      assert.ok(down < 0.722, String(down))
      assert.ok((east - cx) / width < -0.12)
      const other = study(t, { ...options, natural: true }, 7680, 2160)
      assert.deepEqual(other.scene.common.uWorld, scene.common.uWorld)
      assert.deepEqual(other.bird.uHeading, bird.uHeading)
    }
  }
})

test('the pan starts before the landing and releases both sides of the desk smoothly', () => {
  const event = procession(1)[0]
  const { at, wait, approach } = event.watch
  const start = at - wait - approach
  const end = at + approach
  const view = (t, left, cue) =>
    compose(t, 7680, 2160, { portrait: [left, 0, 0.5, 1] }, {}, [{ ...event, cue }]).world
  for (const [left, direction] of [
    [0, 1],
    [0.5, -1],
  ]) {
    const shift = (t) => direction * (view(t, left, false)[0] - view(t, left, true)[0])
    assert.equal(Math.abs(shift(start - 20)), 0)
    assert.ok(shift(start) > 0.15)
    assert.ok(shift(at) > 0.67)
    assert.equal(Math.abs(shift(end + 23)), 0)
    let last = 0
    for (let t = start - 20; t < end + 23; t += 1 / 30) {
      const delta = shift(t)
      assert.ok(Math.abs(delta - last) < 0.003, [t, last, delta].join(' '))
      last = delta
    }
  }
})

test('short rests, directed visits and other aspect ratios keep their framing', () => {
  const event = procession(1)[0]
  const { at, wait } = event.watch
  const fixed = { locked: true }
  const t = at - wait
  const view = (options, width, watch, cue) =>
    compose(t, width, 2160, options, {}, [{ ...event, watch, cue }]).world
  for (const [mode, width] of [
    [fixed, 7680],
    [{ reduced: true }, 7680],
    [{}, 3840],
    [{}, 5184],
    [{}, 11520],
  ]) {
    assert.deepEqual(view(mode, width, event.watch, false), view(mode, width, event.watch, true))
  }
  for (const w of [undefined, { ...event.watch, wait: 12 }, { ...event.watch, last: {} }]) {
    assert.deepEqual(view({}, 7680, w, false), view({}, 7680, w, true))
  }
})

test('changing lens preserves an unprompted glance or preening stroke', () => {
  const opts = { locked: true, cue: screening('lookout', 0, 9801) }
  const shore = study(0, opts).bird
  for (const i of [1, 26, 68, 73, 122, 143]) {
    const { at, wait } = watch(i)
    for (let t = at - wait + 2; t < at - 1.6; t += 0.133) {
      const moving = study(t).bird
      const fixed = study(t, opts).bird
      assert.deepEqual(fixed.uCentre, shore.uCentre)
      assert.deepEqual(fixed.uBody, shore.uBody)
      assert.deepEqual(fixed.uLookLens, shore.uLookLens)
      for (const part of ['uHead', 'uGroom', 'uVigil', 'uPoise', 'uBreath']) {
        assert.deepEqual(fixed[part], moving[part], [i, t, part].join(' '))
      }
    }
  }
})

test('a long watch can draw a brief second look with the bill down', () => {
  const shore = { locked: true, cue: screening('lookout', 0, 9801) }
  const poses = []
  for (const id of [1, 68, 143, 8716]) {
    const { at, wait } = watch(id)
    let length = 0
    let last
    for (let n = 120; n < (wait - 2) * 60; n++) {
      const t = at - wait + n / 60
      const { bird, scene } = study(t)
      const head = bird.uHead
      if (last) assert.ok(Math.hypot(...head.map((q, j) => q - last[j])) < 0.055)
      last = head
      const [x, y, z] = rotate(head, [1, 0, 0])
      if (Math.abs(x) >= 0.18 || y >= -0.87 || z >= -0.2) continue
      assert.equal(scene.rest.attention.weight, 1)
      assert.deepEqual(study(t, shore).bird.uHead, head)
      assert.deepEqual(study(t, { natural: true }).bird.uHead, head)
      if (length === 20) {
        assert.ok(poses.every(([u, v]) => Math.hypot(x - u, z - v) > 0.006))
        poses.push([x, z])
      }
      length++
    }
    if (id === 1) assert.equal(length, 0)
    else assert.ok(length >= 35 && length <= 75, [id, length].join(' '))
  }
  assert.equal(poses.length, 3)
})
