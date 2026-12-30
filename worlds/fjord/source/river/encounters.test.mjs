import { suspended } from './weather.mjs'
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFileSync } from 'node:fs'
import { score, screening } from './currents.mjs'
import { flight } from './flight.mjs'

const bytes = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const data = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.length / 4)
const windows = [
  [960, 1920],
  [1440, 2560],
  [3840, 4320],
  [1920, 1080],
  [5120, 2160],
  [7680, 2160],
  [11520, 2160],
]
function evaluate(at, cue, options = {}, [width, height] = [1920, 1080]) {
  const view = score(at, width, height, { ...options, cue })
  const cast = flight(data, view)
  return { ...view, cast }
}

test('the air pauses without running backwards and rejoins the clock', () => {
  let last = -32
  for (let k = -3200; k <= 3200; k++) {
    const t = k / 100
    const v = suspended(t)
    assert.ok(v >= last && v - last <= 0.013)
    if (Math.abs(t) < 1.52) assert.equal(v, 0)
    if (Math.abs(t) >= 30) assert.equal(v, t)
    last = v
  }
})

test('one bird moves while the sky, the view, and individually posed neighbours hold', () => {
  for (const size of windows)
    for (const locked of [true, false]) {
      for (const seed of [1, 17, 37, 141, 281, 906, 9801]) {
        const cue = screening('still', 691, seed)
        const { at } = cue
        const a = evaluate(at - 0.1, cue, { locked }, size)
        const b = evaluate(at + 0.1, cue, { locked }, size)
        assert.deepEqual(a.common, b.common)
        assert.equal(a.common.uStill, 1)
        assert.equal(a.passes.length, 1)
        assert.equal(a.cast.filter((c) => !c.uPassing[0]).length, 1)
        const [hero, ...birds] = a.cast
        assert.equal(hero.uPassing[0], 0)
        assert.equal(hero.quality, true)
        assert.ok(birds.length >= 4)
        assert.notDeepEqual(hero.uCentre, b.cast[0].uCentre)
        assert.deepEqual(birds, b.cast.slice(1))
        assert.equal(new Set(birds.map((p) => p.uJoints.join())).size, birds.length)
        assert.equal(a.flocks.filter((f) => f.uFlow[3] === 3).length, 1)
        assert.equal(b.flocks.filter((f) => f.uFlow[3] === 3).length, 1)
      }
    }
})

test('the corridor opens around the viewer and its reflected light lingers', () => {
  for (const size of windows)
    for (const locked of [false, true]) {
      const cue = screening('passage', 691, 9801)
      const scene = (t) => evaluate(cue.at + t, cue, { locked }, size)
      const start = scene(-10),
        mid = scene(0.5),
        after = scene(10),
        shore = scene(16)
      assert.equal(start.cast.length, 0)
      assert.equal(start.common.uShaft[1], 0)
      assert.ok(mid.common.uShaft[1] > 0.8)
      assert.ok(mid.flocks.some((f) => f.uFlow[3] === 2))
      assert.ok(mid.cast.length > 0)
      assert.ok(mid.cast.every((c) => c.uPassing[0] !== 0))
      assert.equal(after.cast.length, 0)
      assert.ok(after.common.uShaft[1] > 0.2)
      assert.equal(shore.common.uShaft[1], 0)
      assert.ok(!shore.flocks.some((f) => f.uFlow[3] === 2))
      if (locked) assert.deepEqual(start.common.uWorld, mid.common.uWorld)
      else assert.ok(start.common.uWorld[3] > mid.common.uWorld[3])
    }
})

test('a split view uses the same poses and flight phases on both halves', () => {
  for (const name of ['passage', 'still']) {
    const cue = screening(name, 691, 9801)
    for (const q of [-4.1, -0.6, 0.03, 0.71, 2.6, 6.36]) {
      const all = evaluate(cue.at + q, cue, {}, [7680, 2160])
      const views = [0, 3840].map((left) =>
        evaluate(cue.at + q, cue, { wall: [left, 0, 3840, 2160, 7680, 2160] }, [3840, 2160])
      )
      for (const v of views) {
        assert.deepEqual(v.common.uWorld, all.common.uWorld)
        assert.deepEqual(v.flocks, all.flocks)
      }
      const key = (c) => JSON.stringify(c)
      assert.deepEqual(new Set(views.flatMap((v) => v.cast).map(key)), new Set(all.cast.map(key)))
    }
  }
})

test('gentle and ordinary flight stay out of the corridor and keep time moving', () => {
  for (const name of ['passage', 'still', 'eclipse']) {
    const cue = screening(name, 691, 8421)
    for (const options of [{ natural: true }, { reduced: true }]) {
      const a = evaluate(cue.at, cue, options)
      assert.equal(a.gate, null)
      assert.equal(a.hold, null)
      assert.equal(a.common.uStill, 0)
      assert.deepEqual(a.common.uShaft, [0, 0, 0, 0])
      assert.ok(a.flocks.every((f) => f.uFlow[3] === 0))
      if (options.reduced) assert.equal(a.cast.length, 0)
    }
  }
})
