import { test } from 'node:test'
import assert from 'node:assert/strict'
import { score, screening } from './currents.mjs'
import { flight, rotate } from './flight.mjs'
import { families, crossing } from './kin.mjs'
import { readFileSync } from 'node:fs'

const bytes = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const tracks = new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4)
const blue = 691
const cameo = screening('encounter', blue, 9801)

test('the low bank leaves sky above the returning birds', () => {
  for (let t = 24; t <= 40; t += 0.25) {
    const shot = score(383600 + t, 1920, 1080, { natural: true })
    const [, y, , h] = shot.common.uWorld
    assert.ok(y - h / 2 < 0.275, `lost the sky above the return at ${t}`)
    assert.ok(y + h / 2 > 0.855, `lost the water under the low bank at ${t}`)
  }
})

test('a climbing group leaves room for the far bank to turn past the waterfall', () => {
  let previous
  for (let t = 62; t <= 106; t += 0.25) {
    const shot = score(383600 + t, 1920, 1080, { natural: true })
    const [x, y, w, h] = shot.common.uWorld
    if (t >= 78 && t <= 94) {
      assert.ok(x + w / 2 > 0.75, `lost the turn east of the spray at ${t}`)
      assert.ok(y + h / 2 > 0.9, `lost the water below the climb at ${t}`)
    }
    if (t === 80) {
      const across = (view) => flight(tracks, view).filter((c) => c.uPassing[0] === 3)
      assert.ok(across(shot).length >= 6)
      assert.equal(across(score(383600 + t, 3840, 1080, { natural: true })).length, 7)
    }
    if (previous) {
      const [a, b, , height] = previous
      assert.ok(Math.hypot(x - a, y - b) + Math.abs(h - height) / 2 < 0.009)
    }
    previous = shot.common.uWorld
  }
})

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

test('a close crow turns and lowers its bill through the opening in either camera', () => {
  for (const locked of [false, true]) {
    for (const [instant, cue, side] of [
      [91280 + 788 + 11947 / 60, undefined, 1],
      [691 + 8.85, screening('passage', 691, 9801), -1],
    ]) {
      const views = (dt) => flight(tracks, score(instant + dt, 3840, 2160, { cue, locked }))
      const approaching = views(0).filter(
        (b) => b.uPassing[0] === 1 && b.uCentre[1] < 10 && Math.abs(b.uPassing[3]) < 1 / 60
      )
      assert.equal(approaching.length, 1)
      const span = approaching[0].uCentre[3]
      const arrival = approaching[0].uPassing[3]
      let last
      for (let i = -120; i <= 0; i++) {
        const dt = i / 60
        const crow = views(dt).find(
          (b) => b.uCentre[3] === span && Math.abs(b.uPassing[3] - arrival - dt) < 1e-7
        )
        assert.ok(crow && !crow.quality && crow.uPassing[0] === 1)
        const bill = rotate(crow.uJoints.slice(8, 12), [1, 0, 0])
        if (last) assert.ok(Math.hypot(...bill.map((v, k) => v - last[k])) < 0.024)
        if (i === -120) assert.ok(Math.abs(bill[1]) < 0.12)
        if (!i) {
          assert.ok(bill[1] * side > 0.28 && bill[1] * side < 0.5)
          assert.ok(bill[2] < -0.08 && bill[2] > -0.2)
        }
        last = bill
      }
    }
  }
})
