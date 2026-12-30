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

test('a custom wall keeps the same portrait on every panel and in every bookmark', () => {
  const left = 'wall=0,100,2400,1350,3840,2560'
  const right = 'wall=2400,0,1440,2560,3840,2560'
  const area = 'portrait=0,100,2400,1350'
  const portrait = [0, 100 / 2560, 2400 / 3840, 1350 / 2560]
  for (const query of ['from=292.25', 'lookout&from=387113.65', 'profile&locked']) {
    const source = launch([left, area, query].join('&'))
    const other = launch([right, area, query].join('&'))
    const t = source.current(start)
    const full = { ...source.options, portrait, wall: undefined }
    const reference = score(t, 3840, 2560, full)
    const head = discover(t, reference, full)
    assert.equal(head.uLookout[0], 1)
    for (const clock of [source, other]) {
      assert.deepEqual(clock.options.portrait, portrait)
      const replay = launch(clock.bookmark(start + 30))
      near(replay.current(start), t)
      for (const options of [clock.options, replay.options]) {
        const [, , w, h] = options.wall
        assert.deepEqual(options.portrait, portrait)
        const shot = score(t, w, h, options)
        assert.deepEqual(shot.common.uWorld, reference.common.uWorld)
        assert.deepEqual(discover(t, shot, options), head)
      }
    }
  }
})

test('a portrait must fit the common canvas and can lie outside the current crop', () => {
  const area = 'portrait=0,0,3840,2160'
  assert.deepEqual(launch('right&' + area).options.portrait, [0, 0, 0.5, 1])
  assert.deepEqual(launch('third=1&portrait=3840,0,3840,2160').options.portrait, [
    1 / 3, 0, 1 / 3, 1,
  ])
  for (const invalid of [
    area,
    'wall=0,0,0,0,7680,2160&' + area,
    'left&portrait=1,0,7680,2160',
    'right&portrait=0,0,3840,2161',
    'left&portrait=0,0,3840,0',
    'left&portrait=,0,3840,2160',
    'left&portrait=-1,0,3840,2160',
    'left&portrait=0,0,3840.5,2160',
    'left&portrait=0,0,3840,2160,1',
  ]) {
    const clock = launch(invalid)
    assert.equal(clock.options.portrait, undefined, invalid)
    assert.ok(!clock.bookmark(start).includes('portrait'))
  }
})

test('a moment in the unscripted flight replays on any panel even after a late start', () => {
  for (const [from, reduced] of [
    [372, false],
    [11291.625, false],
    [-431.2105, true],
    [0, false],
  ]) {
    const a = launch('from=' + from, reduced)
    near(a.current(start), from)
    assert.ok(!a.options.cue)
    const query = 'from=' + from + '&sync=' + start + '&'
    const b = launch(query + 'left', reduced, start + 133.4)
    const c = launch(query + 'right', reduced, start + 147.3)
    for (const t of [148.2, 306.82, 4385, 86400.5]) {
      const target = from + t * (reduced ? 0.48 : 1)
      near(b.current(start + t), target)
      near(c.current(start + t), target)
      const view = score(target, 3840, 2160, b.options)
      assert.deepEqual(view.common.uWorld, score(target, 7680, 2160, { reduced }).common.uWorld)
    }
    a.select(null, start + 120)
    near(a.current(start + 300), (start + 300 - epoch) * (reduced ? 0.48 : 1))
  }
})

test('bookmarks preserve spontaneous flight, directed visits and comfort settings', () => {
  for (const name of ['', ...Object.values(cues)]) {
    for (const params of ['natural&locked&left&native', 'gentle&dim&third=3', '']) {
      const source = launch([params, name, 'seed=318909', 'unrelated=discard'].join('&'))
      if (!name) source.select(null, start)
      const at = start + 76.375
      source.freeze(at)
      const bookmark = source.bookmark(at + 26)
      assert.ok(!bookmark.includes('unrelated'))
      const loaded = launch(bookmark, false, start + 554)
      const now = loaded.current(start + 584)
      near(now, source.current(at))
      assert.deepEqual(loaded.options.cue ?? null, source.options.cue ?? null)
      assert.deepEqual(loaded.options.wall, source.options.wall)
      for (const key of ['dim', 'natural', 'locked', 'reduced'])
        assert.equal(loaded.options[key], source.options[key])
      assert.equal(new URLSearchParams(bookmark).has('native'), params.includes('native'))
      const early = launch(name)
      const again = launch(early.bookmark(start + 9))
      near(again.current(start), early.current(name ? start : start - 21))
    }
  }
})

test('a Great Crow replay preserves the approach before the cue', () => {
  for (const reduced of [false, true]) {
    const source = launch(
      'great&moment=691&from=681&locked&seed=9801&sync=' + start,
      reduced,
      start + 2
    )
    for (const t of [2, 8.5, 19.6, 29.9, 38.4, 71]) {
      const query = source.bookmark(start + t)
      const replay = launch(query, false, start + 80)
      const elapsed = Math.min(t, 30)
      near(replay.current(start + 80), source.current(start + t - elapsed))
      near(replay.current(start + 80 + elapsed), source.current(start + t))
      assert.deepEqual(replay.options.cue, source.options.cue)
      assert.equal(replay.options.locked, true)
    }
    source.select('awakening', start + 85, 981)
    const next = launch(source.bookmark(start + 92))
    near(next.current(start), source.current(start + 85))
  }
})

test('nonsensical time fragments leave the live clock running', () => {
  for (const text of [
    '',
    'Infinity',
    'NaN',
    '10000000000000',
    '-1e76',
    '0x1000',
    '3.8.9',
    '+',
    '%20',
  ])
    near(launch('from=' + text).current(start), start - epoch)
})
