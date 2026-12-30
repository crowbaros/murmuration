import assert from 'node:assert/strict'
import { test } from 'node:test'
import { flightKeys, pathCache } from './course.mjs'

const passage = [22.17339515686035, 67.1841049194336, 4.102638244628906, 1.0191363096237183]
const distant = [27.303619384765625, 60.740211486816406, 5.730677604675293, 0.9651113748550415]

test('individual birds in The Passage keep all three Vulkan flight variations', () => {
  const flight = flightKeys(31472, passage)
  assert.equal(flight.length, 31472 * 3)
  assert.ok(flight.every((v) => v >= 0 && v < 1))
  const samples = [
    [0, 0.5694580078125, 0.72723388671875, 0.6876220703125],
    [1, 0.40380859375, 0.96514892578125, 0.8204345703125],
    [2623, 0.9619140625, 0.22991943359375, 0.14892578125],
    [5246, 0.3115234375, 0.933349609375, 0.086669921875],
    [7869, 0.015625, 0.91265869140625, 0.908935546875],
    [10492, 0.8505859375, 0.94268798828125, 0.994140625],
    [13115, 0.0615234375, 0.33197021484375, 0.63720703125],
    [15738, 0.5654296875, 0.9305419921875, 0.843017578125],
    [18361, 0.5556640625, 0.73846435546875, 0.1484375],
    [20984, 0.72802734375, 0.3707275390625, 0.369140625],
    [23607, 0.2919921875, 0.1781005859375, 0.64697265625],
    [26230, 0.47705078125, 0.9989013671875, 0.2294921875],
    [28853, 0.7578125, 0.1907958984375, 0.3994140625],
    [31471, 0.0048828125, 0.34130859375, 0.2314453125],
  ]
  for (const [id, ...values] of samples)
    assert.deepEqual(Array.from(flight.subarray(3 * id, 3 * id + 3)), values)
  const other = flightKeys(1382, distant)
  assert.deepEqual(Array.from(other.slice(-3)), [0.007080078125, 0.041015625, 0.42529296875])
})

test('returning birds keep their course when a group grows or changes draw order', () => {
  const released = []
  const prepare = pathCache(
    (data) => data,
    (value) => released.push(value)
  )
  const first = { number: 30, uSeed: passage }
  const last = { number: 21, uSeed: distant }
  const a = prepare([first, last])
  const more = { number: 47, uSeed: [...passage] }
  const fewer = { number: 11, uSeed: [...distant] }
  const b = prepare([fewer, more])
  assert.equal(a.get(last), b.get(fewer))
  assert.deepEqual(b.get(more).subarray(0, 90), a.get(first))
  assert.deepEqual(released, [a.get(first)])
  const again = prepare([first])
  assert.equal(again.get(first), b.get(more))
  assert.deepEqual(released, [a.get(first), a.get(last)])
  prepare([])
  assert.deepEqual(released, [a.get(first), a.get(last), b.get(more)])
})

test('a shared draw uploads the longest prefix once and releases it at departure', () => {
  const uploads = []
  const released = []
  const prepare = pathCache(
    (values) => {
      uploads.push(values)
      return values
    },
    (value) => released.push(value)
  )
  const first = { number: 63, uSeed: passage }
  const second = { number: 31472, uSeed: [...passage.slice(0, 3), 0.9] }
  const third = { number: 7, uSeed: [passage[0] + 1e-8, ...passage.slice(1)] }
  for (const bands of [[first, second, third], [second, first], [third], [first, third, second]]) {
    const draw = prepare(bands)
    assert.equal(draw.size, bands.length)
    for (const band of bands) assert.equal(draw.get(band), uploads[0])
  }
  assert.equal(uploads.length, 1)
  assert.equal(uploads[0].length, second.number * 3)
  assert.deepEqual(released, [])
  assert.equal(prepare([]).size, 0)
  prepare([])
  assert.deepEqual(released, uploads)
})
