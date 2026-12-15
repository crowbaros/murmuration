import assert from 'node:assert/strict'
import { test } from 'node:test'
import { procession, score, screening } from './currents.mjs'
import { discover } from './vigil.mjs'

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
