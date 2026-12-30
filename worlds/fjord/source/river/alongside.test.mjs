import { test } from 'node:test'
import assert from 'node:assert/strict'
import { flight, rotate } from './flight.mjs'
import { procession, score, screening } from './currents.mjs'
import { cues, transport, epoch } from './transport.mjs'

const sizes = [
  [960, 1920],
  [1080, 1920],
  [3840, 4320],
  [1280, 1024],
  [1920, 1080],
  [5120, 2160],
  [7680, 2160],
  [11520, 2160],
]
const observe = (cue, t, size, options = {}) => {
  const shot = score(cue.visitor + t, ...size, { cue, ...options })
  const birds = flight(null, shot).filter((b) => b.uPassing[0] === 0)
  assert.ok(birds.length <= 1)
  return { ...shot.common, bird: birds[0] }
}
const worldPosition = ({ bird, uTravel }) => bird.uCentre.slice(0, 3).map((x, i) => x + uTravel[i])
const separation = (a, b) => Math.hypot(...a.map((x, i) => x - b[i]))

test('a long glide can happen on its own and can be reached from a shared cue', () => {
  assert.equal(cues.a, 'alongside')
  const start = epoch + 4697
  const ctrl = transport(new URLSearchParams('alongside&natural&seed=27'), false, start)
  const cue = ctrl.options.cue
  assert.ok(ctrl.options.natural && cue.glide)
  assert.equal(cue.seed, 27)
  assert.ok(cue.visitor - ctrl.current(start) > 8)
  assert.deepEqual(
    score(cue.visitor + 380, 1920, 1080, ctrl.options),
    score(cue.visitor + 380, 1920, 1080, { natural: true })
  )
  const day = Array.from({ length: 415 }, (_, i) => procession(i)[0])
  const swift = day.filter((e) => e.visitor != null && e.motif === 'free')
  const long = swift.filter((e) => e.glide)
  assert.ok(long.length > 5 && long.length < swift.length)
  assert.ok(day.filter((e) => e.glide).every((e) => e.visitor != null && e.motif === 'free'))
})

test('the bird stays in frame on the wing before peeling away', () => {
  for (const size of sizes)
    for (const seed of [1, 3, 82, 971, 2034, 9801, 747193]) {
      const cue = screening('alongside', 1150, seed)
      const series = []
      for (let i = -12; i <= 12; i++) {
        const t = i * 0.2
        const view = observe(cue, t, size)
        const {
          bird,
          uWorld: [cx, cy, w, h],
        } = view
        assert.ok(bird?.quality && bird.uPassing[1] === 1)
        const [x, y, z] = bird.uCentre
        const px = 0.5 + ((x * 2.85) / y - cx) / w
        const py = 0.5 + (0.786 - ((z - 5.3) * 2.85) / y - cy) / h
        assert.ok(px > 0.15 && px < 0.8 && py > 0.17 && py < 0.78)
        assert.ok(5.3 + view.uTravel[2] > 1.4)
        if (i === 0) {
          const sizeOnScreen = (2.85 * 1.07) / (y * Math.min(w, h))
          assert.ok(sizeOnScreen > 0.55 && sizeOnScreen < 0.89)
          assert.ok(view.uFocus[0] > 0.003 * h)
          assert.ok(rotate(bird.uBody, [0, 0, 1])[1] < -0.57)
        }
        series.push(view)
      }
      assert.ok(series.at(-1).uTravel[0] - series[0].uTravel[0] > 35)
      assert.ok(new Set(series.map((v) => v.bird.uJoints.join())).size === series.length)
      for (const t of [-14, 14]) {
        const out = observe(cue, t, size)
        assert.equal(out.bird, undefined)
        assert.equal(out.uFocus[0], 0)
      }
    }
})

test('a locked observer sees the same physical crossing and gentle motion omits it', () => {
  for (const size of sizes) {
    const cue = screening('alongside', 1150, 137)
    for (const t of [-0.09, 0, 0.1]) {
      const p = observe(cue, t, size)
      const fixed = observe(cue, t, size, { locked: true })
      assert.ok(separation(worldPosition(p), worldPosition(fixed)) < 1e-9)
      assert.deepEqual(p.bird.uJoints, fixed.bird.uJoints)
      assert.deepEqual(fixed.uTravel, [0, 0, 0, 0])
      assert.equal(fixed.uFocus[0], 0)
      const quiet = observe(cue, t, size, { reduced: true })
      assert.equal(quiet.bird, undefined)
      assert.deepEqual(quiet.uWorld, fixed.uWorld)
    }
  }
})

test('the camera coasts into and out of the tracking shot with continuous speed', () => {
  for (const seed of [0, 7, 273, 9801]) {
    const cue = screening('alongside', 1150, seed)
    const sample = (t) => score(cue.visitor + t, 1920, 1080, { cue }).common
    for (const t of [-33, -26, -9, -7.05, -4.6, -2.45, -1, 0, 1, 2.45, 4.6, 7.05, 12, 22, 36]) {
      const a = sample(t - 0.01),
        b = sample(t),
        c = sample(t + 0.01)
      assert.ok(separation(a.uTravel, c.uTravel) < 0.254)
      assert.ok(
        separation(
          b.uTravel,
          c.uTravel.map((x, i) => (a.uTravel[i] + x) / 2)
        ) < 0.0015
      )
      assert.ok(separation(a.uWorld, c.uWorld) < 0.005)
    }
  }
})
