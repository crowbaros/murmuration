import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFileSync } from 'node:fs'
import { motifs, procession, score, screening } from './currents.mjs'
import { cues, epoch, transport } from './transport.mjs'
import { weatherAt } from './weather.mjs'

const cue = screening('awakening', 1083, 9801)
const look = (q, options) => score(cue.at + q, 1920, 1080, { cue, ...options })
const bank = (shot) => shot.flocks.filter((g) => g.uWind[1] === motifs.awakening)

test('both sides of the head have an eye, a brow and a trailing ruff', () => {
  const bytes = readFileSync(new URL('../../drafts/river/school.bin', import.meta.url))
  const sides = [
    { eye: 0, brow: 0, ruff: 0 },
    { eye: 0, brow: 0, ruff: 0 },
  ]
  let bill = 0
  for (let offset = 32; offset < bytes.length; offset += 40) {
    const x = bytes.readInt16LE(offset) / 120000
    const y = bytes.readInt16LE(offset + 2) / 120000
    const z = bytes.readInt16LE(offset + 4) / 120000
    const tag = bytes.readInt16LE(offset + 6) / 32000
    const side = sides[Number(y > 0)]
    if (tag > 0.54) {
      side.eye++
      assert.ok(Math.abs(y) > 0.05 && Math.hypot(x, z) < 0.016)
    } else if (tag > 0.25) {
      assert.ok(x > 0.035 && x < 0.22)
      if (x > 0.171) bill++
    } else if (tag > 0.17) side.ruff++
    else if (tag < -0.17) side.brow++
  }
  assert.deepEqual(sides[0], sides[1])
  assert.ok(sides[0].eye > 600 && sides[0].brow > 800 && sides[0].ruff > 3800)
  assert.ok(bill > 1000)
})

test('a single bank approaches, turns and leaves the inlet', () => {
  assert.equal(cues.o, 'awakening')
  assert.equal(cue.at, 1105.4)
  const [centre] = bank(look(0))
  for (let q = -32; q <= 32; q += 0.5) {
    const moving = look(q)
    const still = look(q, { locked: true })
    const groups = bank(moving)
    assert.equal(groups.length, 1)
    assert.equal(groups[0].number, 38170)
    assert.equal(groups[0].uBand[0], q)
    assert.deepEqual(groups[0].uSeed, centre.uSeed)
    assert.deepEqual(still.flocks, moving.flocks)
    assert.deepEqual(still.common.uWorld, [0, 0.5, 16 / 9, 1])
    for (const mode of [{ natural: true }, { reduced: true }]) {
      assert.ok(look(q, mode).flocks.every((g) => g.uWind[1] === 0))
    }
  }
  for (const q of [420, 7800]) assert.deepEqual(look(q), score(cue.at + q, 1920, 1080))
})

test('the two halves of the turn share one clock, route and bookmark', () => {
  const play = (params, at) => transport(new URLSearchParams(params), false, at)
  const start = epoch + 14053
  const link = 'awakening&seed=221&sync=' + start
  const left = play('left&' + link, start)
  const right = play('right&' + link, start + 17)
  const frame = (player, t) => score(player.current(t), 3840, 2160, player.options)
  for (const elapsed of [18, 21, 22.78, 24.18, 26, 35]) {
    const a = frame(left, start + elapsed)
    const b = frame(right, start + elapsed)
    assert.deepEqual(a.common.uWorld, b.common.uWorld)
    assert.deepEqual(a.flocks, b.flocks)
    assert.equal(bank(a).length, 1)
    assert.ok(a.common.uView[0] < b.common.uView[0])
  }
  const replay = play(left.bookmark(start + 45), start + 290)
  assert.deepEqual(frame(replay, start + 298), frame(left, start + 23))
})

test('an unprompted gaze needs sunlight, time and space to itself', () => {
  const list = []
  for (let i = 0; i < 3320; i++) {
    const event = procession(i)[0]
    if (event.motif !== 'awakening') continue
    const { at, visitor, shore } = event
    if (list.length) assert.ok(at - list.at(-1).at >= 5250)
    list.push(event)
    assert.equal(visitor, null)
    const sky = weatherAt(at)
    assert.ok(sky.sun >= 0.21 && sky.night <= 0.42 && sky.cover < 0.77)
    assert.ok(sky.squall <= 0.29 && sky.seaFog <= 0.43)
    for (const q of [-7, 0, 7]) {
      const shot = score(at + q, 1920, 1080)
      const groups = bank(shot)
      assert.equal(groups.length, 1)
      assert.equal(groups[0].uBand[3], shore)
      assert.equal(shot.passes.length, 0)
      for (const k of [
        'visit',
        'ascent',
        'crossing',
        'coast',
        'gate',
        'hold',
        'pursuit',
        'reach',
        'river',
        'skimming',
      ])
        assert.ok(!shot[k], k)
    }
    for (const mode of [{ natural: true }, { reduced: true }])
      assert.equal(bank(score(at, 1920, 1080, mode)).length, 0)
  }
  assert.ok(list.length >= 10 && list.length < 64)
  assert.deepEqual(new Set(list.map((e) => e.shore)), new Set([-1, 1]))
  for (const t of [39017, 68679]) assert.equal(bank(score(t + 22.4, 1920, 1080)).length, 1)
})
