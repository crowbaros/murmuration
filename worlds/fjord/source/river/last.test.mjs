import assert from 'node:assert/strict'
import { test } from 'node:test'
import { score, screening, procession } from './currents.mjs'
import { weatherAt } from './weather.mjs'
import { discover } from './vigil.mjs'
import { transport, epoch, cues } from './transport.mjs'

const base = 1091
const seed = 9801
const visit = () => screening('last', base, seed)
function read(t, options, w = 1920, h = 1080) {
  const scene = score(t, w, h, options)
  return { scene, close: discover(t, scene, options) }
}

test('The Last Bird lets the Witness go and holds the empty ledge', () => {
  const cue = visit()
  const { at, last } = cue.watch
  const when = (q) => read(at + q, { cue })
  const first = when(-28)
  assert.ok(first.scene.flocks.some((g) => g.uBand[3] === -1 && g.uShape[0] === 7))
  const seated = when(-7)
  assert.equal(seated.close.uReach[0], 0)
  assert.equal(seated.close.uGroom[0], 0)
  assert.ok(seated.close.uHead[2] < -0.5 && seated.close.uHead[2] > -0.68)
  const look = when(-7.8).close
  assert.ok(seated.close.uHead[0] > look.uHead[0] + 0.1)
  assert.ok(seated.close.uVigil[0] < 0.01)
  assert.equal(when(0.35).close.uReach[0], 1)
  assert.ok(when(8).close)
  for (const q of [-8, -3, 0, 3, 6, last.silence - 4.3]) {
    const { scene } = when(q)
    assert.deepEqual(scene.groups, [])
    assert.deepEqual(scene.passes, [])
    assert.deepEqual(scene.flocks, [])
  }
  const firstBird = when(last.silence + 0.15).scene.flocks
  assert.equal(firstBird.length, 1)
  assert.equal(firstBird[0].number, 1)
  assert.equal(firstBird[0].uBand[3], 1)
  const more = when(last.silence + 28).scene.flocks
  assert.ok(more.length >= 5 && more.reduce((n, g) => n + g.number, 0) > 5000)
  assert.deepEqual(when(395), read(at + 395, {}))
})

test('the return belongs to one coast across the wall', () => {
  assert.equal(cues.b, 'last')
  const stamp = epoch + 862
  const a = transport(new URLSearchParams('last&left&seed=9801&sync=' + stamp), false, stamp)
  const b = transport(new URLSearchParams('last&right&seed=9801&sync=' + stamp), false, stamp + 386)
  assert.equal(a.current(stamp), base)
  for (const delay of [1, 19, 23, 26, 29.5, 31, 40, 46, 54, 61.6, 73, 86, 104, 120, 230, 549]) {
    const sample = (s) => read(s.current(stamp + delay), s.options, 3840, 2160)
    const left = sample(a),
      right = sample(b)
    assert.deepEqual(left.scene.common.uWorld, right.scene.common.uWorld)
    assert.deepEqual(left.scene.flocks, right.scene.flocks)
    assert.deepEqual(left.close, right.close)
  }
})

test('the fixed view keeps its rock, and gentle viewing keeps its crow', () => {
  const cue = visit()
  const first = read(base, { cue, locked: true })
  for (const t of [3, 14, 26, 35, 49, 81, 90, 120, 166, 300, 410, 800]) {
    const fixed = read(base + t, { cue, locked: true })
    assert.deepEqual(fixed.close.uCentre, first.close.uCentre)
    assert.deepEqual(fixed.close.uBody, first.close.uBody)
    const gentle = read(base + t, { cue, reduced: true })
    assert.equal(gentle.close.uReach[0], 0)
    assert.ok(gentle.scene.flocks.every((g) => g.uShape[0] !== 7))
  }
})

test('an empty inlet is rare, weather dependent and free of other near passes', () => {
  const watches = Array.from({ length: 834 }, (_, i) => procession(i)[0]).filter(
    (e) => e.watch?.last
  )
  assert.ok(watches.length >= 6 && watches.length < 39, String(watches.length))
  const gaps = new Set()
  for (const e of watches) {
    assert.equal(e.visitor, null)
    const { at, last } = e.watch
    const sky = weatherAt(at)
    assert.ok(sky.squall <= 0.48 && sky.night <= 0.87)
    gaps.add(Math.round(last.silence))
    for (const t of [-8, 0, 3, 5]) {
      const { scene, close } = read(at + t, {})
      assert.ok(close)
      assert.deepEqual(scene.flocks, [])
      assert.deepEqual(scene.groups, [])
      assert.deepEqual(scene.passes, [])
      assert.equal(scene.trees.length, 0)
    }
    assert.ok(read(at, { locked: true }).scene.flocks.every((g) => g.uShape[0] !== 7))
  }
  assert.ok(gaps.size >= 3)
  for (let i = 1; i < watches.length; i++)
    assert.ok(watches[i].watch.at - watches[i - 1].watch.at >= 1380)
})

test('the approaching rock and the camera both ease in and out', () => {
  for (const [w, h] of [
    [1080, 1920],
    [1920, 1080],
    [11520, 2160],
  ]) {
    for (const seed of [3, 4, 7, 32, 9801]) {
      const cue = screening('last', base, seed)
      let prior
      for (let j = 0; j <= 432; j++) {
        const { scene } = read(base + j / 4, { cue }, w, h)
        const [x, y, , size] = scene.common.uWorld
        if (prior) {
          const speed =
            ((Math.abs(prior.x - x) + Math.abs(prior.y - y) + 0.5 * Math.abs(prior.size - size)) *
              4) /
            size
          assert.ok(speed < 0.108, [j / 4, speed])
        }
        prior = { x, y, size }
      }
    }
  }
})

test('a natural link skips the departure until the viewer explicitly selects it', () => {
  const start = epoch + base
  const player = transport(new URLSearchParams('last&natural&seed=9801'), false, start)
  const picture = () => read(player.current(start) + 30.8, player.options)
  assert.equal(player.options.natural, true)
  assert.equal(picture().scene.common.uSilence, 0)
  assert.ok(picture().scene.flocks.length)
  player.select('last', start, seed)
  assert.equal(player.options.natural, false)
  assert.equal(picture().scene.common.uSilence, 1)
  const gentle = read(base + 30.8, { cue: visit(), natural: true, reduced: true })
  assert.equal(gentle.scene.common.uSilence, 0)
  assert.equal(gentle.close.uReach[0], 0)
})
