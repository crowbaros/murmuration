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
  for (const motif of ['great', 'still']) {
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
  for (const motif of ['great', 'still']) {
    const cue = screening(motif, 691, 9)
    for (const t of motif === 'great' ? [-140, 140] : [-45, 45]) {
      const view = take(cue, size, { portrait }, t)
      assert.equal(view.framed, false)
      assert.deepEqual(view.world, take(cue, size, {}, t).world)
    }
    for (const options of [{ natural: true }, { reduced: true }]) {
      const view = take(cue, size, { portrait, ...options })
      assert.equal(view.framed, false)
      assert.deepEqual(view, take(cue, size, options))
    }
    if (motif === 'great') {
      const approach = [-45, -20, 0, 20, 45].map((t) => {
        const shot = take(cue, size, { portrait }, t)
        assert.equal(shot.framed, true)
        return shot.flocks.find((band) => band.uWind[1] === 1).uShape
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
