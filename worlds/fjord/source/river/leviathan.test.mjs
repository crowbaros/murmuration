import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFileSync } from 'node:fs'
import { score, screening, procession } from './currents.mjs'
import { cues } from './transport.mjs'
import { weatherAt } from './weather.mjs'
import { unpackField } from './unpack.mjs'

const start = 1096
const cue = screening('leviathan', start, 9801)
const lens = (q, options = {}) => score(cue.at + q, 1920, 1080, { cue, ...options })

test('the same flock has three volumes and two routes', () => {
  const bytes = readFileSync(new URL('../../drafts/river/school.bin', import.meta.url))
  assert.equal(bytes.byteLength, 38170 * 40)
  const packed = new Uint8Array(bytes.length)
  for (let i = 0; i < bytes.length; i++) packed[(i % 40) * 38170 + Math.floor(i / 40)] = bytes[i]
  const atlas = unpackField('school', packed.buffer)
  assert.deepEqual(Buffer.from(atlas.buffer), bytes)
  const parts = new Map()
  const tips = [0, 0]
  for (let i = 0; i < atlas.length; i += 20) {
    const span = atlas[i + 2] / 28000
    const index = span < 0 ? 0 : 1
    tips[index] = Math.max(tips[index], Math.abs(span))
    assert.ok(atlas[i + 3] / 28000 < 1.035)
    const x = atlas[i + 12] / 28672,
      side = Math.sign(atlas[i + 14]),
      tag = atlas[i + 15] / 28672
    let key = 'body'
    if (tag > 0.55) key = 'fin' + side
    else if (tag > 0.34) key = 'fluke' + side
    else if (tag > 0.2) key = 'dorsal'
    parts.set(key, (parts.get(key) ?? 0) + 1)
    if (key.startsWith('fluke')) assert.ok(x < -0.309)
    if (key === 'dorsal') assert.ok(atlas[i + 13] > 0)
  }
  for (const tip of tips) assert.ok(tip > 1.14 && tip < 1.15, tip)
  assert.ok(parts.get('dorsal') > 400)
  assert.ok(parts.get('body') > 20000)
  for (const key of ['fin', 'fluke']) {
    assert.ok(parts.get(key + '1') > 2000)
    assert.equal(parts.get(key + '-1'), parts.get(key + '1'))
  }
})

test('one bank rolls into the light, unravels, and leaves the sky to ordinary flight', () => {
  assert.equal(cues.k, 'leviathan')
  let prior
  for (let q = -42; q <= 42; q += 0.25) {
    const shot = lens(q)
    const whale = shot.flocks.filter((g) => g.uWind[1] === 7)
    assert.equal(whale.length, 1)
    assert.equal(whale[0].number, 38170)
    assert.equal(whale[0].uBand[0], q)
    if (prior) assert.deepEqual(whale[0].uSeed, prior)
    prior = whale[0].uSeed
    if (Math.abs(q) < 4) assert.equal(shot.common.uBreach[1], 1)
    if (Math.abs(q) > 37) assert.equal(shot.common.uBreach[1], 0)
    const fixed = lens(q, { locked: true })
    assert.deepEqual(fixed.common.uWorld, [0, 0.5, 16 / 9, 1])
    assert.deepEqual(fixed.flocks, shot.flocks)
    for (const mode of [{ natural: true }, { reduced: true }]) {
      const plain = lens(q, mode)
      assert.deepEqual(plain.common.uBreach, [0, 0, 0, 0])
      assert.ok(plain.flocks.every((g) => g.uWind[1] === 0))
    }
  }
  assert.deepEqual(lens(413), score(cue.at + 413, 1920, 1080))
})

test('breaches need daylight and cloud or haze and can be hours apart', () => {
  const list = Array.from({ length: 834 }, (_, i) => procession(i)[0]).filter(
    (e) => e.motif === 'leviathan'
  )
  assert.ok(list.length >= 7 && list.length <= 24)
  assert.deepEqual(new Set(list.map((e) => e.shore)), new Set([-1, 1]))
  let gap = 0
  for (const [i, e] of list.entries()) {
    if (i) {
      const d = e.at - list[i - 1].at
      assert.ok(d >= 3133)
      gap = Math.max(gap, d)
    }
    const sky = weatherAt(e.at)
    assert.ok(sky.night < 0.64 && sky.squall < 0.56)
    assert.ok(sky.seaFog > 0.12 || sky.clearing > 0.2 || sky.cover > 0.46)
    const mid = score(e.at, 1920, 1080)
    assert.equal(mid.common.uBreach[1], 1)
    assert.ok(mid.flocks.some((g) => g.uWind[1] === 7))
    assert.equal(mid.passes.length, 0)
  }
  assert.ok(gap > 9000)
})
