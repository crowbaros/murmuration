import assert from 'node:assert/strict'
import { test } from 'node:test'
import { score, screening, procession } from './currents.mjs'
import { skimmers } from './cove.mjs'

const width = 1920,
  height = 1080
const base = 28940
const cue = screening('cove', base, 9801)
const visits = Array.from({ length: 417 }, (_, i) => procession(i)[0]).filter((e) => e.cove)

test('the cove follows the weather and clears before another approach', () => {
  assert.ok(visits.length > 12 && visits.length < 83)
  assert.deepEqual(new Set(visits.map((e) => e.cove.side)), new Set([-1, 1]))
  assert.ok(visits.slice(1).every((e, i) => e.cove.at - visits[i].cove.at > 330))
  const sizes = new Set()
  for (const e of visits) {
    assert.equal(e.visitor, null)
    assert.equal(e.watch, undefined)
    assert.equal(e.grove, undefined)
    const { at, stride, height: level, side } = e.cove
    const view = (q, options) => score(at + q * stride, width, height, options)
    const middle = view(0)
    assert.equal(middle.common.uTravel[2], level - 5.3)
    assert.equal(middle.common.uShallows[0], 1)
    assert.equal(middle.common.uShallows[2], side)
    assert.deepEqual(middle.skimming, view(0, { natural: true }).skimming)
    const birds = skimmers(e.cove, at + 4)
    sizes.add(birds.length)
    assert.ok(birds.filter((b) => b.witness).length <= 1)
    assert.equal(skimmers(e.cove, at + 11).filter((b) => b.witness).length, 1)
    for (const options of [{ locked: true }, { reduced: true }]) {
      const shot = view(0, options)
      assert.equal(shot.skimming, null)
      assert.deepEqual(shot.common.uShallows, [0, 0, 0, 0])
    }
    for (const q of [-43.99, -22, 0, 12, 32, 43.99]) {
      const shot = view(q)
      assert.deepEqual(shot.common.uMirrorPixels, middle.common.uMirrorPixels)
      assert.equal(shot.visit, null)
      assert.equal(shot.ascent, null)
      assert.deepEqual(shot.passes, [])
      assert.ok(shot.common.uShallows[0] > 0)
    }
    for (const q of [-72, -44, -5, 5, 44, 72]) {
      const one = view(q - 0.001).common,
        two = view(q + 0.001).common
      assert.ok(one.uWorld.every((v, j) => Math.abs(v - two.uWorld[j]) < 0.0003))
      assert.ok(one.uTravel.every((v, j) => Math.abs(v - two.uTravel[j]) < 0.02))
      if (Math.abs(q) === 44) assert.ok(one.uTravel[2] > 0.91)
    }
    assert.deepEqual(middle, view(0))
  }
  assert.ok(sizes.size >= 3)
})

test('a directed descent cannot run into a scheduled pass or a second location', () => {
  for (const t of [517.747, base, 939, 2486, 42632, 509.748]) {
    const cue = screening('cove', t, 9801)
    for (let q = 0; q < 44; q += 0.5) {
      const s = score(cue.cove.at + q * cue.cove.stride, width, height, { cue })
      assert.equal(s.skimming.site.seed, cue.seed)
      assert.deepEqual(s.passes, [])
      assert.equal(s.gate, null)
      assert.equal(s.visit, null)
      assert.equal(s.hold, null)
      assert.equal(s.ascent, null)
    }
    assert.deepEqual(score(t + 560, width, height, { cue }), score(t + 560, width, height))
  }
})

test('a stationary visit keeps the channel in frame and gentle mode omits close birds', () => {
  for (const option of [{ locked: true }, { reduced: true }]) {
    const first = score(base, width, height, { cue, ...option })
    for (const t of [0, 12, 27, 46, 55, 108, 273, 471, 2173]) {
      const current = score(base + t, width, height, { cue, ...option })
      assert.deepEqual(current.common.uWorld, first.common.uWorld)
      assert.deepEqual(current.common.uTravel, first.common.uTravel)
      assert.equal(current.common.uShallows[0], 1)
      if (option.reduced) assert.equal(current.skimming, null)
      else assert.equal(current.skimming.site.seed, cue.seed)
    }
  }
})

test('both panels share the same tide, camera position and approaching flight', () => {
  for (const t of [0, 14.8, 34.1, 46.8, 47.1, 52.7, 76.4]) {
    const master = score(base + t, 7680, 2160, { cue })
    for (const x of [0, 3840]) {
      const shot = score(base + t, 3840, 2160, { cue, wall: [x, 0, 3840, 2160, 7680, 2160] })
      for (const key of ['uShallows', 'uTravel', 'uWorld', 'uDrizzle', 'uSkim', 'uMirrorPixels']) {
        assert.deepEqual(shot.common[key], master.common[key])
      }
      assert.deepEqual(shot.skimming, master.skimming)
    }
  }
})
