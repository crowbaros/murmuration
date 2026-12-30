import assert from 'node:assert/strict'
import { test } from 'node:test'
import { horizonTime, procession, score, screening } from './currents.mjs'
import { narrows, upriver, diveTime, followTurn } from './narrows.mjs'
import { weatherAt } from './weather.mjs'

const t0 = 1040
const cue = screening('narrows', t0, 9801)
const view = (t, options) => score(t, 1920, 1080, options)

test('the Narrows need a long break in the weather and a free route for the Witness', () => {
  const sides = new Set()
  const visits = []
  for (let i = -1434; i <= 1467; i++) {
    const [e] = procession(i)
    if (!e.narrows) continue
    assert.equal(e.visitor, null)
    assert.ok(!e.grove && !e.cove && !e.watch)
    const { seed, at, stride, side } = e.narrows
    const end = at + 180 * stride
    const next = horizonTime(i + 1)
    const gap = next - e.at
    assert.ok(gap >= 207 && end <= next - 33.99)
    assert.ok(weatherAt(e.at + gap * 0.591).squall <= 0.784)
    if (visits.length) assert.ok(at - visits.at(-1) >= 986)
    visits.push(at)
    sides.add(side)
    const centre = diveTime(e.narrows) + 1.751
    for (const t of [at + 0.1, at + 41 * stride, centre, at + 130 * stride, end - 1]) {
      const s = view(t)
      assert.equal(s.reach.site.seed, seed)
      assert.ok(!s.ascent && !s.skimming && !s.visit)
      if (t === centre) {
        assert.deepEqual(s.passes, [])
        assert.ok(!s.gate && !s.hold)
        assert.deepEqual(s.reach, view(t, { natural: true }).reach)
        assert.equal(s.common.uFocus[1], 1)
        assert.deepEqual(s.common.uStrait, [...s.common.uTravel.slice(0, 3), side])
        for (const option of [{ locked: true }, { reduced: true }]) {
          const fixed = view(t, option)
          assert.equal(fixed.reach, null)
          assert.equal(fixed.common.uStrait[3], 0)
        }
      }
    }
    for (const p of [0, 23, 166, 180]) {
      const a = view(at + p * stride - 0.001).common,
        b = view(at + p * stride + 0.001).common
      assert.ok(a.uWorld.every((v, j) => Math.abs(v - b.uWorld[j]) < 0.0003))
      assert.ok(a.uTravel.every((v, j) => Math.abs(v - b.uTravel[j]) < 0.05))
    }
    assert.deepEqual(view(centre), view(centre))
  }
  assert.ok(visits.length > 24 && visits.length < 222)
  assert.equal(sides.size, 2)
})

test('a requested flight cannot start on an earlier ledge or in another wood', () => {
  for (const [i, delay] of [
    [-729, 135],
    [-673, 175],
    [76, 63],
    [106, 187],
    [140, 119],
    [29, 138],
  ]) {
    const at = horizonTime(i) + delay
    const selected = screening('narrows', at, i >>> 0)
    for (let n = 0; n < 180; n += 0.75) {
      const s = view(at + n * selected.narrows.stride, { cue: selected })
      assert.equal(s.reach.site.seed, selected.seed)
      assert.ok(!s.ascent && !s.skimming && !s.visit && !s.gate && !s.hold, String([i, n]))
      assert.deepEqual(s.passes, [])
    }
    assert.deepEqual(view(at + 577, { cue: selected }), view(at + 577))
  }
})

test('a fixed view stays among the rocks while gentle mode leaves out the close pass', () => {
  for (const options of [{ locked: true }, { reduced: true }]) {
    const base = view(t0, { cue, ...options })
    for (const p of [14.21, 48, 109, 116, 119, 138, 206, 317, 685, 3715]) {
      const s = view(t0 + p, { cue, ...options })
      assert.deepEqual(s.common.uWorld, base.common.uWorld)
      assert.deepEqual(s.common.uTravel, base.common.uTravel)
      assert.deepEqual(s.common.uStrait, base.common.uStrait)
      assert.equal(s.common.uReachMist[1], 1)
      if (options.reduced) assert.equal(s.reach, null)
      else assert.equal(s.reach.time, t0 + p)
    }
  }
})

test('the camera eases into the bank without losing time or running backwards', () => {
  for (let i = 0; i < 64; i++) {
    const trip = narrows(0, i),
      turn = diveTime(trip) + 1.751
    const a = turn - 26,
      b = turn + 26
    assert.equal(followTurn(trip, a), a)
    assert.equal(followTurn(trip, b), b)
    assert.equal(followTurn(trip, turn), turn)
    assert.equal(followTurn({ ...trip, fixed: true }, turn + 3), turn + 3)
    let previous = a,
      speed = 1
    for (let frame = 1; frame <= 52 * 60; frame++) {
      const next = followTurn(trip, a + frame / 60)
      const rate = 60 * (next - previous)
      assert.ok(rate > 0.08 && rate < 1.32)
      assert.ok(Math.abs(rate - speed) < 0.013)
      speed = rate
      previous = next
    }
  }
})

test('each bird has room to open both wings through the climb and low crossing', () => {
  const sizes = new Set()
  for (const seed of [33, 193, 650, ...Array.from({ length: 86 }, (_, i) => i * 1511)]) {
    const trip = narrows(0, seed)
    const peak = diveTime(trip)
    for (let step = 0; step <= 1240; step++) {
      const t = step < 510 ? step * 0.1 : peak - 25 + (step - 510) * 0.1
      const birds = upriver(trip, t)
      const points = []
      if (step === 760) {
        assert.equal(birds.filter((b) => b.witness).length, 1)
        sizes.add(birds.length)
      }
      for (const { path, q } of birds) {
        const [x, y, z] = path(q)
        assert.ok(z > 1.06)
        for (const [a, b, c] of points)
          assert.ok(Math.hypot(x - a, y - b, z - c) > 1.3, String([seed, t]))
        points.push([x, y, z])
      }
    }
  }
  assert.ok(sizes.size >= 4)
})

test('a split view shares the same cliff, fog, slow turn and chase', () => {
  for (const dt of [0, 17, 23, 51, 84, 113, 116.32, 119, 150, 163, 180, 330]) {
    const master = score(t0 + dt, 7680, 2160, { cue })
    for (const x of [0, 3840]) {
      const part = score(t0 + dt, 3840, 2160, { cue, wall: [x, 0, 3840, 2160, 7680, 2160] })
      for (const key of [
        'uTravel',
        'uStrait',
        'uReachMist',
        'uWorld',
        'uSkim',
        'uMirrorPixels',
        'uFocus',
      ]) {
        assert.deepEqual(part.common[key], master.common[key])
      }
      assert.deepEqual(part.reach, master.reach)
      assert.deepEqual(part.flocks, master.flocks)
    }
  }
})
