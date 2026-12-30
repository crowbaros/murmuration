import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { score, screening, procession } from './currents.mjs'
import { unpackField } from './unpack.mjs'
import { ascent } from './treeline.mjs'
import { flight } from './flight.mjs'

const layouts = [
  [1080, 1920],
  [1920, 1080],
  [11520, 2160],
]
const seed = 9801
const base = 1186
const cue = screening('treeline', base, seed)
const stories = Array.from({ length: 417 }, (_, i) => procession(i)[0]).filter((e) => e.grove)

test('a trip through the trees leaves the sky to the next encounter', () => {
  assert.ok(stories.length > 20 && stories.length < 140)
  assert.deepEqual(new Set(stories.map((e) => e.grove.side)), new Set([-1, 1]))
  for (const e of stories) {
    assert.equal(e.visitor, null)
    assert.equal(e.watch, undefined)
    const { at, stride, depth } = e.grove
    for (const [w, h] of layouts) {
      const view = (q, options = {}) => score(at + q * stride, w, h, options)
      const mid = view(0)
      assert.ok(mid.trees.length > 0)
      assert.equal(mid.common.uTravel[2], depth - 5.3)
      assert.deepEqual(mid.passes, [])
      assert.ok(view(0, { natural: true }).trees.length > 0)
      for (const options of [{ locked: true }, { reduced: true }]) {
        const shot = view(0, options)
        assert.deepEqual(shot.trees, [])
        assert.equal(shot.ascent, null)
      }
      for (const end of [-34, -33.99, 35.99, 36]) {
        const shot = view(end)
        assert.equal(shot.trees.length, 0)
        assert.ok(shot.common.uTravel[2] > 20)
      }
      for (const q of [-62, -35, -3.6, 4.27, 36, 62]) {
        const before = view(q - 0.001),
          after = view(q + 0.001)
        assert.ok(
          before.common.uTravel.every((v, k) => Math.abs(v - after.common.uTravel[k]) < 0.024)
        )
        assert.ok(
          before.common.uWorld.every((v, k) => Math.abs(v - after.common.uWorld[k]) < 0.001)
        )
      }
    }
  }
})

test('the directed visit returns to open air or keeps the observer in one clearing', () => {
  const frame = (t, options) => score(base + t, 1920, 1080, { cue, ...options })
  for (const settings of [{ locked: true }, { reduced: true }]) {
    const first = frame(0, settings)
    assert.ok(first.trees.length > 0)
    for (const t of [26, 31, 55, 157, 380, 2122]) {
      const next = frame(t, settings)
      assert.deepEqual(first.trees, next.trees)
      assert.deepEqual(first.common.uWorld, next.common.uWorld)
      assert.deepEqual(first.common.uTravel, next.common.uTravel)
      if (settings.reduced) assert.equal(next.ascent, null)
    }
  }
  for (const t of [283, 309, 334]) {
    const natural = score(base + t, 1920, 1080)
    for (const key of ['common', 'flocks', 'passes', 'groups', 'trees', 'visit', 'ascent']) {
      assert.deepEqual(frame(t)[key], natural[key])
    }
  }
  for (const t of [341, 380, 2200]) assert.deepEqual(frame(t), score(base + t, 1920, 1080))
})

test('a passing crow and the trees that overlap the join belong to both panels', () => {
  const sample = (x, t) =>
    score(base + t, 3840, 2160, { cue, wall: [x, 0, 3840, 2160, 7680, 2160] })
  const tracks = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
  const data = new Float32Array(tracks.buffer, tracks.byteOffset, tracks.byteLength / 4)
  let overlaps = 0
  for (let n = 0; n < 96; n++) {
    const t = 20 + n * 0.105
    const a = sample(0, t),
      b = sample(3840, t)
    const both = score(base + t, 7680, 2160, { cue })
    const trees = (v) => new Set(v.map((tree) => tree.uRoot.join()))
    assert.deepEqual(trees([...a.trees, ...b.trees]), trees(both.trees))
    assert.ok(a.trees.length + b.trees.length > both.trees.length)
    for (const actor of flight(data, a)) {
      if (!flight(data, b).some((bird) => bird.uCentre[0] === actor.uCentre[0])) continue
      if (actor.uCentre[1] < 50) overlaps++
    }
  }
  assert.ok(overlaps > 1)
})

test('the climbing birds pass through a gap between the boughs', () => {
  const bytes = readFileSync(new URL('../../drafts/river/spruce.bin', import.meta.url))
  const models = unpackField(
    'spruce',
    bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)
  )
  for (const seed of [1, 71, 92, 151, 208, 317, 399, 544, 1580, 9801]) {
    const cue = screening('treeline', base, seed)
    const { trees } = score(cue.at, 11520, 2160, { cue })
    const birds = ascent(cue.grove, cue.at)
    assert.ok(birds.length > 0)
    let nearest = Infinity
    for (const {
      uRoot: [x, y, z, height],
      uSprig: [c, s, w],
      type,
    } of trees) {
      if (Math.abs(x) > 14) continue
      const point = (v, i) => [
        x + (height * w * (c * v[i] - s * v[i + 1])) / 30000,
        y + (height * w * (s * v[i] + c * v[i + 1])) / 30000,
        z + (height * v[i + 2]) / 30000,
      ]
      for (const v of models[type]) {
        for (let i = 0; i < v.length; i += 8) {
          const a = point(v, i),
            b = point(v, i + 4)
          if (Math.max(a[2], b[2]) < 10) continue
          const length = Math.hypot(...b.map((p, j) => p - a[j]))
          const radius = v[i + 3] < 0 ? 0.51 * length : 0.05
          for (const p of [a, b, a.map((p, j) => (p + b[j]) * 0.5)]) {
            for (const { path } of birds) {
              const speed = path(1)[1]
              const pos = path(p[1] / speed)
              const distance = Math.hypot(p[0] - pos[0], p[2] - pos[2]) - radius
              nearest = Math.min(nearest, distance)
            }
          }
        }
      }
    }
    assert.ok(nearest > 0.92 && nearest < 6, seed + ' has clearance ' + nearest)
  }
})
