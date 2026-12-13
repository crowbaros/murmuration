import { strict as assert } from 'node:assert'
import { test } from 'node:test'
import { epoch, cues, rectangle, transport } from './transport.mjs'
import { score } from './currents.mjs'
import { discover } from './vigil.mjs'

const start = epoch + 24020475.205
const launch = (query = '', preference = false, time = start) =>
  transport(new URLSearchParams(query), preference, time)
const near = (a, b) => assert.ok(Math.abs(a - b) < 0.000001, a + ' vs ' + b)
test('one world clock survives separate starts, hidden tabs and days of sleep', () => {
  for (const preference of [false, true]) {
    const a = launch('left', preference)
    const b = launch('right', preference, start + 5401.143)
    const c = launch('third=3', preference, start + 3 * 86400)
    for (const delay of [0, 0.83, 34, 67.385, 3903.86, 7 * 86400]) {
      const now = start + 3 * 86400 + delay
      near(a.current(now), b.current(now))
      near(b.current(now), c.current(now))
      near(c.current(now), (now - epoch) * (preference ? 0.48 : 1))
    }
  }
})

test('a directed encounter keeps going, with no clock reset at the end of a take', () => {
  const a = launch('encounter')
  near(a.current(start), 691)
  for (const time of [34.3, 38.4, 71, 144, 889, 1440, 6000, 90000]) {
    const clock = a.current(start + time)
    near(clock, time + 691)
    if (time > 300) assert.deepEqual(score(clock, 1920, 1080, a.options), score(clock, 1920, 1080))
  }
})

test('the live clock, pause and a change of pace preserve position', () => {
  const a = launch()
  const at = start + 13.25
  const before = a.current(at)
  a.freeze(at)
  assert.ok(a.paused)
  near(a.current(at + 400), before)
  a.gentle(true, at + 400)
  a.freeze(at + 430)
  near(a.current(at + 470), before + 0.48 * 40)
  a.gentle(false, at + 470)
  near(a.current(at + 510), before + 0.48 * 40 + 40)
  a.select(null, at + 511)
  near(a.current(at + 550), at + 550 - epoch)
})

test('links and shortcuts cannot silently clear gentler movement', () => {
  for (const name of Object.values(cues)) {
    for (const link of [false, true]) {
      const s = launch(link ? name : '', true)
      if (!link) s.select(name, start)
      assert.ok(s.options.reduced)
      const v = s.current(start + 15)
      near(s.current(start + 17) - v, 0.96)
      const shot = score(v, 1920, 1080, s.options)
      const close = discover(v, shot, s.options)
      assert.deepEqual(shot.passes, [])
      assert.ok(shot.flocks.every((f) => f.uWind[1] === 0))
      assert.deepEqual(shot.common.uWorld, [0, 0.5, 16 / 9, 1])
      if (close) assert.equal(close.uReach[0], 0)
    }
  }
})

test('one directed wall scene has the same seed and time on every panel', () => {
  for (const name of Object.values(cues)) {
    const a = launch('left&' + name + '&sync=' + start + '&seed=610')
    const b = launch('right&' + name + '&sync=' + start + '&seed=610', false, start + 4.63)
    near(a.current(start + 58), b.current(start + 58))
    assert.deepEqual(a.options.cue, b.options.cue)
    assert.equal(b.options.cue.seed, 610)
  }
})

test('wall layout rejects invalid rectangles', () => {
  const read = (query) => rectangle(new URLSearchParams(query))
  assert.deepEqual(read('left'), [0, 0, 3840, 2160, 7680, 2160])
  assert.deepEqual(read('third=2'), [3840, 0, 3840, 2160, 11520, 2160])
  assert.deepEqual(read('wall=3904,0,1440,2560,5344,2560'), [3904, 0, 1440, 2560, 5344, 2560])
  for (const query of [
    'wall=1,2,-1,0,123,56',
    'wall=3,0,2,2,3,3',
    'third=4',
    'wall=0,0,1,2,999999,1',
    'wall=0,0,1,1,2.3,3',
  ]) {
    assert.equal(read(query), undefined)
  }
})
