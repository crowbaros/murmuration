import assert from 'node:assert/strict'
import { test } from 'node:test'
import { gatheringAt } from './gathering.mjs'
import { score, screening, procession, horizonTime } from './currents.mjs'
import { transport, cues } from './transport.mjs'
import { weatherAt } from './weather.mjs'

const at = (t, options = {}) => score(t, 1920, 1080, options)
const front = (s) => s.flocks.filter((f) => f.uShape[0] === 8)
const count = (s) => front(s).reduce((sum, g) => sum + g.number, 0)
const cue = screening('gathering', 590, 9801)

test('a passing front has three independent streams and an edge of nearer birds', () => {
  for (const seed of [0, 1, 2, 4, 598, 8092, 9801, 31871]) {
    const view = screening('gathering', 590, seed)
    const frame = at(630, { cue: view })
    const main = front(frame)
    assert.equal(main.length, 3)
    assert.equal(count(frame), 100000)
    assert.equal(new Set(main.map((g) => g.uSeed.join())).size, 3)
    for (const group of main) {
      assert.ok(group.number <= 38170)
      assert.equal(group.uWind[1], 0)
      assert.deepEqual(group.uBand, [0, view.gathering.depth, view.gathering.speed, view.shore])
    }
    const near = frame.flocks.filter((g) => g.uBand[1] < 310)
    assert.equal(near.length, 4)
    assert.ok(near.every((g) => g.number < 24 && g.uBand[3] === view.shore))
    for (const q of [-36, -12, 0, 8, 21, 47]) {
      const t = 630 + q
      assert.deepEqual(front(at(t, { cue: view, locked: true })), front(at(t, { cue: view })))
      assert.deepEqual(front(at(t, { cue: view, natural: true })), front(at(t, { cue: view })))
      const still = at(t, { cue: view, reduced: true })
      assert.equal(count(still), 23000)
      assert.ok(!still.flocks.some((g) => g.uBand[1] < 310))
      assert.deepEqual(still.common.uWorld, [0, 0.5, 16 / 9, 1])
    }
  }
})

test('large natural flocks take an unoccupied sky in both directions', () => {
  let n = 0,
    recent = -Infinity
  const turns = new Set()
  for (let i = -1451; i < 1450; i++) {
    const site = gatheringAt(i, procession, horizonTime)
    if (!site) continue
    const { at: t, turn, side } = site
    assert.ok(t - recent >= 1086)
    recent = t
    n++
    turns.add([turn, side].join())
    const sky = weatherAt(t)
    assert.ok(sky.squall <= 0.54 && sky.night <= 0.889)
    for (const u of [-25, -11, 0, 12, 24]) {
      const shot = at(t + u)
      assert.equal(count(shot), 100000)
      assert.ok(shot.events.some((e) => e.gathering?.seed === site.seed))
      for (const layer of [
        'gate',
        'hold',
        'visit',
        'crossing',
        'pursuit',
        'reach',
        'skimming',
        'ascent',
      ])
        assert.equal(shot[layer], null, [i, layer, u].join())
      assert.deepEqual(shot.passes, [])
      assert.equal(shot.common.uBreach[1], 0)
      assert.equal(shot.common.uInversion[1], 0)
    }
    assert.equal(count(at(t, { natural: true })), 100000)
  }
  assert.equal(turns.size, 8)
  assert.ok(n > 85 && n < 290)
})

test('a replay returns to the ordinary sky without repeating the turn', () => {
  const play = transport(new URLSearchParams('natural'), false, 100)
  play.select(cues[2], 100)
  assert.ok(play.options.natural)
  assert.deepEqual(play.options.cue, cue)
  assert.equal(play.current(140), 630)
  const again = transport(new URLSearchParams(play.bookmark(151)), false, 800)
  assert.equal(again.current(830), play.current(151))
  assert.deepEqual(at(again.current(830), again.options), at(641, play.options))
  for (const t of [1190, 1340, 6350, 70007]) {
    assert.deepEqual(at(t, { cue }), at(t))
  }
})

test('camera travel eases into the flock and releases it on the far side', () => {
  for (const seed of [0, 1, 2, 4, 9801]) {
    const event = screening('gathering', 590, seed)
    for (const [w, h] of [
      [960, 1920],
      [1920, 1080],
      [11520, 2160],
    ]) {
      let before
      for (let q = -49; q < 50; q += 0.096) {
        const c = score(630 + q, w, h, { cue: event }).common
        if (before) {
          assert.ok(c.uWorld.every((v, j) => Math.abs(v - before.uWorld[j]) < 0.014))
          assert.ok(c.uTravel.every((v, j) => Math.abs(v - before.uTravel[j]) < 0.91))
        }
        before = c
      }
    }
  }
})
