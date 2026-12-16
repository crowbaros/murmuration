import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { score, screening } from './currents.mjs'
import { flight } from './flight.mjs'

const data = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const tracks = new Float32Array(data.buffer, data.byteOffset, data.byteLength / 4)

function take(cue, size, options, seconds = 0) {
  const frame = score(cue.at + seconds, ...size, { cue, ...options })
  return {
    world: frame.common.uWorld,
    cast: flight(tracks, frame),
    flocks: frame.flocks,
    framed: frame.framed,
  }
}

test('the head of the flock gets room on either side without moving the shoreline', () => {
  for (const [seed, left] of [
    [9, 0],
    [4, 0.375],
  ]) {
    const cue = screening('great', 691, seed)
    const size = [3840, 1350]
    const portrait = [left, 0, 0.625, 1]
    const plain = take(cue, size, { locked: true })
    const joined = take(cue, size, { locked: true, portrait })
    assert.deepEqual(joined.world, plain.world)
    assert.notDeepEqual(joined.flocks, plain.flocks)
    assert.equal(joined.framed, true)
    assert.deepEqual(
      take(cue, size, { portrait, natural: true }),
      take(cue, size, { natural: true })
    )
  }
})

test('a bank through the suspended flock clears the horizontal join', () => {
  const cue = screening('still', 691, 9801)
  const size = [3840, 4320]
  for (const top of [0, 0.5]) {
    const portrait = [0, top, 1, 0.5]
    for (const locked of [false, true]) {
      const { cast, world, framed } = take(cue, size, { portrait, locked })
      const [bird] = cast.filter((b) => b.uPassing[0] === 0)
      const [, depth, z] = bird.uCentre
      const y = 0.5 + (0.786 - (2.85 * (z - 5.3)) / depth - world[1]) / world[3]
      assert.ok(y > top + 0.04 && y < top + 0.46, String(y))
      assert.equal(framed, true)
      const plain = take(cue, size, { locked })
      assert.deepEqual(world, plain.world)
      assert.deepEqual(bird.uJoints, plain.cast.find((b) => b.uPassing[0] === 0).uJoints)
    }
  }
})

test('a crop preserves the position of the bank, and balanced walls keep their composition', () => {
  for (const motif of ['great', 'still', 'awakening']) {
    const cue = screening(motif, 691, 9)
    for (const columns of [1, 2, 3]) {
      const size = [columns * 3840, 2160]
      const portrait = [columns === 3 ? 1 / 3 : 0, 0, 1 / columns, 1]
      for (const locked of [false, true]) {
        assert.deepEqual(take(cue, size, { portrait, locked }), take(cue, size, { locked }))
      }
    }
  }
  const cue = screening('still', 691, 9)
  const portrait = [0, 0, 0.625, 1]
  const full = take(cue, [3840, 1350], { portrait })
  const crop = take(cue, [2400, 1350], { portrait, wall: [0, 0, 2400, 1350, 3840, 1350] })
  assert.deepEqual(crop.world, full.world)
  const hero = (frame) => frame.cast.find((b) => b.uPassing[0] === 0)
  assert.deepEqual(hero(crop), hero(full))
  assert.notDeepEqual(hero(crop).uCentre, hero(take(cue, [3840, 1350], {})).uCentre)
})

test('a saved flight uses its panel only for the part that changes course', () => {
  const size = [5568, 3072]
  const portrait = [0, 0, 3840 / size[0], 2160 / size[1]]
  for (const motif of ['great', 'still', 'awakening']) {
    const cue = screening(motif, 691, 9)
    for (const t of motif === 'still' ? [-45, 45] : [-140, 140]) {
      const view = take(cue, size, { portrait }, t)
      assert.equal(view.framed, false)
      assert.deepEqual(view.world, take(cue, size, {}, t).world)
    }
    for (const options of [{ natural: true }, { reduced: true }]) {
      const view = take(cue, size, { portrait, ...options })
      assert.equal(view.framed, false)
      assert.deepEqual(view, take(cue, size, options))
    }
    if (motif !== 'still') {
      const kind = motif === 'great' ? 1 : 8
      const approach = [-45, -20, 0, 20, 45].map((t) => {
        const shot = take(cue, size, { portrait }, t)
        assert.equal(shot.framed, true)
        return shot.flocks.find((band) => band.uWind[1] === kind).uShape
      })
      for (const placement of approach) assert.deepEqual(placement, approach[0])
    }
    const whole = take(cue, size, { portrait })
    assert.equal(whole.framed, true)
    const right = take(cue, [1728, 3072], {
      wall: [3840, 0, 1728, 3072, ...size],
      portrait,
    })
    assert.deepEqual(whole.world, right.world)
    assert.deepEqual(whole.flocks, right.flocks)
    assert.equal(right.framed, true)
  }
})

test('an unprompted gaze clears the join without moving the shore or changing the flock', () => {
  const instant = 386543.55
  const size = [3840, 1350]
  for (const left of [0, 0.375]) {
    const portrait = [left, 0, 0.625, 1]
    for (const locked of [true, false]) {
      const plain = score(instant, ...size, { locked })
      const view = score(instant, ...size, { portrait, locked })
      assert.deepEqual(view.common, plain.common)
      const gaze = (shot) => shot.flocks.find((band) => band.uWind[1] === 8)
      assert.equal(gaze(view).number, 38170)
      assert.deepEqual(gaze(view).uBand, gaze(plain).uBand)
      assert.deepEqual(gaze(view).uSeed, gaze(plain).uSeed)
      assert.equal(view.framed, true)
      assert.notDeepEqual(gaze(view).uShape, gaze(plain).uShape)
      for (const options of [{ natural: true }, { reduced: true }]) {
        const quiet = score(instant, ...size, { ...options, locked, portrait })
        assert.equal(quiet.framed, false)
        assert.equal(gaze(quiet), undefined)
      }
    }
  }
})

test('the dusk turn stays in the high sky from either end of the rock', () => {
  const size = [3424, 2560]
  const at = 386543.55
  for (const view of ['lookout', 'profile']) {
    for (const reverse of [true, false]) {
      const portrait = [reverse ? 1504 / 3424 : 0, 1480 / 2560, 1920 / 3424, 1080 / 2560]
      const cue = screening(view, 0, 9801)
      const options = { cue, portrait, locked: true }
      const frame = score(at, ...size, options)
      const [x, y, width, height] = frame.common.uWorld
      const group = frame.flocks.find((g) => g.uWind[1] === 8)
      const centre = (group.uShape[2] - x) / width + 0.5
      const level = (0.786 - group.uWind[0] - y) / height + 0.5
      const left = reverse ? 0 : 1984 / 3424
      assert.ok(centre > left + 0.12 && centre < left + 1440 / 3424 - 0.12)
      assert.ok(level > 0.15 && level < 0.41)
      const wall = [reverse ? 0 : 1984, 0, 1440, 2560, ...size]
      const cropped = score(at, 1440, 2560, { ...options, wall })
      assert.deepEqual(cropped.flocks, frame.flocks)
      assert.deepEqual(cropped.common.uWorld, frame.common.uWorld)
      for (const seconds of [-14, -1, 1, 17]) {
        const held = score(at + seconds, ...size, options)
        assert.deepEqual(held.common.uWorld, frame.common.uWorld)
        assert.deepEqual(held.flocks.find((g) => g.uWind[1] === 8).uShape, group.uShape)
      }
    }
  }
})

test('the Witness banks inside the selected screen when stacked displays have a gap', () => {
  const cue = screening('still', 691, 9801)
  for (const gap of [32, 120, 216]) {
    const size = [3840, 4320 + gap]
    const h = 2160 / size[1]
    for (const top of [0, 1 - h]) {
      const portrait = [0, top, 1, h]
      for (const locked of [false, true]) {
        const shot = take(cue, size, { portrait, locked })
        const hero = shot.cast.find((b) => b.uPassing[0] === 0)
        const [, depth, z] = hero.uCentre
        const y = 0.5 + (0.786 - (2.85 * (z - 5.3)) / depth - shot.world[1]) / shot.world[3]
        assert.ok(Math.abs(y - top - h * 0.5) < 0.08, String(y))
        assert.equal(shot.framed, true)
      }
    }
  }
})

test('the flock uses the high sky when the wide screen begins below the ridgeline', () => {
  const size = [3424, 2560]
  for (const left of [0, 1504]) {
    const portrait = [left / size[0], 1480 / size[1], 1920 / size[0], 1080 / size[1]]
    for (const seed of [4, 9]) {
      const cue = screening('great', 691, seed)
      const shot = take(cue, size, { portrait, locked: true })
      const band = shot.flocks.find((group) => group.uWind[1] === 1)
      const [cx, cy, width, height] = shot.world
      const x = size[0] * (0.5 + (band.uShape[2] - cx) / width)
      const y = size[1] * (0.5 + (0.786 - band.uWind[0] - cy) / height)
      assert.ok(left ? x < 1440 : x > 1984, String(x))
      assert.ok(y > 0 && y < 1080, String(y))
      assert.equal(shot.framed, true)
    }
  }
})

test('the moving camera leaves the dusk flock on one course above a stack', () => {
  for (const [size, panel] of [
    [
      [3840, 6672],
      [0, 2256, 3840, 2160],
    ],
    [
      [3840, 4416],
      [0, 0, 3840, 2160],
    ],
    [
      [1080, 3840],
      [0, 0, 1080, 1920],
    ],
  ]) {
    const portrait = panel.map((n, i) => n / size[i % 2])
    const path = (seconds) => {
      const view = score(386543.55 + seconds, ...size, { portrait })
      const band = view.flocks.find((b) => b.uWind[1] === 8)
      return { world: view.common.uWorld, course: [band.uShape, band.uWind, band.uSeed] }
    }
    const contact = path(0)
    for (const t of [-25, -13, -7, 7, 10, 10.5, 11, 15, 24]) {
      const moving = path(t)
      assert.notDeepEqual(contact.world, moving.world)
      assert.deepEqual(moving.course, contact.course)
    }
  }
})
