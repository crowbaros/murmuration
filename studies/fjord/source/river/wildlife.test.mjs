import { test } from 'node:test'
import assert from 'node:assert/strict'
import { score, screening } from './currents.mjs'
import { flight } from './flight.mjs'
import { families, crossing } from './kin.mjs'
import { readFileSync } from 'node:fs'

const bytes = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const tracks = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4)
const blue = 691
const cameo = screening('encounter', blue, 9801)

test('a low flight crosses the bay after the close encounter with no second Witness', () => {
  const board = []
  for (let i = 0; i < 112; i++) {
    const t = blue + 46 + i
    const shot = score(t, 1920, 1080, { cue: cameo })
    const crows = flight(tracks, shot)
    assert.ok(crows.every((c) => c.uPassing[0] > 0))
    const low = crows.filter((c) => c.uPassing[0] === 3)
    if (low.length >= 2) board.push({ t, low, mirrors: crows.filter((c) => c.uPassing[0] === 4) })
  }
  assert.ok(board.length > 3, 'nothing to follow across the inlet')
  const crossing = board.find((item) => item.mirrors.length > 0)
  assert.ok(crossing, 'the water is empty under the group')
  assert.ok(new Set(crossing.low.map((c) => c.uJoints.join())).size > 1)
  for (const m of crossing.mirrors) {
    const bird = crossing.low.find(
      (c) => c.uCentre[1] === m.uCentre[1] && c.uCentre[0] === m.uCentre[0]
    )
    if (bird) assert.deepEqual(bird.uJoints, m.uJoints)
  }
})

test('a camera move changes the bearing to an approaching crow', () => {
  const cue = screening('witness', 691, 9801)
  const shot = score(cue.visitor, 1920, 1080, { cue })
  const hero = () => flight(tracks, shot).find((b) => b.uPassing[0] === 0)
  const a = hero()
  const offset = [0.12, -0.297, 0.053, 0]
  shot.common.uTravel = offset
  const b = hero()
  assert.deepEqual(b.uJoints, a.uJoints)
  assert.ok(a.uCentre.every((v, i) => Math.abs(v - offset[i] - b.uCentre[i]) < 1e-10))
})

test('a wing that enters at a steep angle is visible before the body', () => {
  const cue = screening('alongside', 1150, 9801)
  const shot = score(cue.visitor - 1.48, 11520, 2160, { cue })
  const hero = () => flight(tracks, shot).find((b) => b.uPassing[0] === 0)
  const b = hero()
  const [, depth] = b.uCentre
  const edge = 2.69
  const x = (edge * depth + 2.29) / 2.85
  shot.common.uTravel[0] += b.uCentre[0] - x
  shot.common.uView = [edge - 0.5, 0.5, 1, 1]
  assert.ok((2.85 * (x - 0.411)) / (depth + 0.458) < edge)
  assert.ok(hero())
})

test('a visitor cannot disappear at a panel edge between two instants', () => {
  const pairs = [
    [0, 0, 3840, 2160, 7680, 2160],
    [3840, 0, 3840, 2160, 7680, 2160],
  ]
  for (let i = 0; i < 151; i++) {
    const t = blue + 44 + i * 0.77
    const all = flight(tracks, score(t, 7680, 2160, { cue: cameo }))
    const parts = pairs.flatMap((wall) =>
      flight(tracks, score(t, 3840, 2160, { wall, cue: cameo }))
    )
    const ids = (birds) => new Set(birds.map((b) => JSON.stringify(b)))
    assert.deepEqual(ids(parts), ids(all))
  }
})

test('neighbours keep wing clearance through a turn, dive or climb', () => {
  const sampled = new Set()
  const plans = new Set()
  for (let i = -40; i <= 86400; i += 33) {
    for (const group of families(i, [], null, false)) {
      if (sampled.has(group.seed)) continue
      sampled.add(group.seed)
      plans.add(group.course)
      const paths = Array.from({ length: group.count }, (_, i) => crossing(group, i).path)
      for (let j = -48; j <= 48; j++) {
        const previous = []
        for (const f of paths) {
          const q = j * 0.61
          const [x, y, z] = f(q)
          assert.ok(z > 0.78 && y > 62, group.course + ' altitude ' + z + ' range ' + y)
          for (const [a, b, c] of previous)
            assert.ok(
              Math.hypot(x - a, y - b, z - c) > 1.23,
              group.course + ' on ' + group.seed + ' near ' + q
            )
          previous.push([x, y, z])
        }
      }
    }
  }
  assert.ok(sampled.size > 2100)
  assert.deepEqual(plans, new Set(['wheel', 'skim', 'climb', 'pair']))
})
