import assert from 'node:assert/strict'
import { score } from '../../../worlds/fjord/source/river/currents.mjs'

function index(keys, key) {
  if (!keys.has(key)) keys.set(key, keys.size)
  return keys.get(key)
}

function patterns(sequence, limit = 1) {
  const n = sequence.length
  assert.ok(n >= 120 && Number.isSafeInteger(n * n))
  let codes = sequence
  let length = 1
  while (length < 60) {
    const width = Math.min(length * 2, 60)
    const next = new Uint32Array(n - width + 1)
    const pairs = new Map()
    for (let i = 0; i < next.length; ++i) {
      const right = codes[i + width - length]
      next[i] = index(pairs, codes[i] * n + right)
    }
    length = width
    codes = next
  }
  const first = new Map()
  let repeated = 0
  const examples = []
  for (const [i, code] of codes.entries()) {
    if (!first.has(code)) first.set(code, i)
    const prior = first.get(code)
    if (i - prior < 60) continue
    repeated++
    if (examples.length < limit) examples.push([prior, i])
  }
  return { starts: codes.length, distinct: first.size, repeated, examples }
}

function motion(previous, current, height) {
  const [x, y, , h] = previous
  const [u, v, , size] = current
  const shifts = [(u - x) / h, (v - y) / h, Math.log(size / h)]
  assert.ok(shifts.every(Number.isFinite))
  return shifts.map((value) => Math.round(height * value)).join(',')
}

function survey(width, height, options, seconds) {
  const views = new Map()
  const flights = new Map()
  const camera = new Uint32Array(seconds)
  const flock = new Uint32Array(seconds)
  const together = new Uint32Array(seconds)
  const combined = new Map()
  let previous = score(0, width, height, options).common.uWorld
  for (let i = 0; i < seconds; i++) {
    const frame = score(i + 1, width, height, options)
    const world = frame.common.uWorld
    camera[i] = index(views, motion(previous, world, height))
    previous = world
    const paths = frame.flocks.reduce((sum, band) => sum + band.number, 0)
    assert.ok(Number.isSafeInteger(paths) && paths >= 0)
    flock[i] = index(flights, Math.round(paths / 100))
    together[i] = index(combined, camera[i] * seconds + flock[i])
  }
  return {
    width,
    height,
    options,
    camera: patterns(camera),
    flock: patterns(flock),
    together: patterns(together, 12),
  }
}

const constant = new Uint32Array(120)
assert.deepEqual(patterns(constant), { starts: 61, distinct: 1, repeated: 1, examples: [[0, 60]] })
assert.deepEqual(patterns(new Uint32Array(122), 2).examples, [
  [0, 60],
  [0, 61],
])
const shifted = Uint32Array.from({ length: 127 }, (_, i) => i % 67)
assert.deepEqual(patterns(shifted), { starts: 68, distinct: 67, repeated: 1, examples: [[0, 67]] })
shifted[126] = 1
assert.equal(patterns(shifted).repeated, 0)
assert.equal(patterns(Uint32Array.from({ length: 120 }, (_, i) => i % 40)).repeated, 0)
const seconds = Number(process.argv[2] ?? 604800)
assert.ok(Number.isInteger(seconds) && seconds >= 120 && seconds <= 604800)
const results = {
  moving: survey(3840, 2160, {}, seconds),
  ordinary: survey(3840, 2160, { natural: true }, seconds),
  triple: survey(11520, 2160, {}, seconds),
  portrait: survey(1440, 2560, {}, seconds),
  shore: survey(3840, 2160, { locked: true }, seconds),
}
assert.equal(results.shore.camera.distinct, 1)
console.log(JSON.stringify({ seconds, results }, null, 2))
