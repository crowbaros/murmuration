import assert from 'node:assert/strict'
import { test } from 'node:test'
import { motifs, procession, score, screening } from './currents.mjs'
import { eyesAt } from './inspection.mjs'
import { cues, epoch, transport } from './transport.mjs'

const turn = 386543.1333717696
const lenses = ['gaze', 'catchlight']
const begin = 386529.55
const sunset = 1810528
const observation = [...lenses, 'answer']
const observe = (view) => screening(view, begin, 9801)
const host = (shot) => shot.flocks.find((b) => b.uWind[1] === motifs.awakening)
const see = (time, options = {}) => score(time, 3840, 1600, options)

test('a study changes only the lens and flock detail during an ordinary turn', () => {
  for (const view of observation) {
    const cue = observe(view)
    for (const q of [-770, -34, -12.23, -12, 12, 12.12, 120, 297, 2015]) {
      assert.deepEqual(see(turn + q, { cue }), see(turn + q))
    }
    for (const q of [-11.9, -8, -4, 0.42, 1.78, 2.5, 8, 11.9]) {
      const at = turn + q
      const original = see(at)
      const close = see(at, { cue })
      assert.deepEqual(close.events, original.events)
      assert.deepEqual(close.passes, original.passes)
      assert.deepEqual(close.common.uTravel, original.common.uTravel)
      assert.deepEqual(close.common.uLight, original.common.uLight)
      const band = host(close)
      assert.equal(band.number, 38170)
      const [count, ...framing] = band.uFlockView
      assert.ok(Number.isInteger(count) && count >= 0 && count <= band.number)
      if (Math.abs(q) <= 4) assert.equal(count, band.number)
      const [east, , width, height] = original.common.uWorld
      assert.deepEqual(framing, [east, width, height])
      band.uFlockView = [0, 0, 0, 0]
      assert.deepEqual(close.flocks, original.flocks)
      for (const policy of [{ locked: true }, { natural: true }, { reduced: true }])
        assert.deepEqual(see(at, { ...policy, cue }), see(at, policy))
    }
  }
})

test('the lenses keep the clock, the blink and a bookmark across two screens', () => {
  const open = (args, stamp) => transport(new URLSearchParams(args), false, stamp)
  const base = epoch + 153
  assert.deepEqual([cues[4], cues[5], cues[6]], observation)
  for (const name of observation) {
    const start = name === 'answer' ? sunset : begin
    const options = '&sync=' + base + '&portrait=0,0,3840,2160&' + name
    const left = open('left' + options, base)
    const right = open('right' + options, base + 4)
    assert.ok(Math.abs(left.current(base) - start) < 1e-7)
    for (const when of [2.19, 14, 15.3, 16.81, 28]) {
      const at = base + when + (name === 'answer' ? 119 : 0)
      const a = score(left.current(at), 3840, 2160, left.options)
      const b = score(right.current(at), 3840, 2160, right.options)
      assert.deepEqual(a.flocks, b.flocks)
      assert.deepEqual(a.common.uWorld, b.common.uWorld)
      assert.ok(a.common.uView[0] < b.common.uView[0])
      const replay = open(left.bookmark(at + 30), base + 200)
      assert.deepEqual(a, score(replay.current(base + 200), 3840, 2160, replay.options))
    }
    const quiet = open('natural', base)
    quiet.select(name, base)
    assert.equal(quiet.options.natural, true)
  }
})

test('individual birds take the place of silhouettes gradually in either direction', () => {
  for (const name of observation) {
    const cue = observe(name)
    let previous
    for (let i = -780; i <= 780; i++) {
      const picture = see(turn + i / 60, { cue })
      const [count] = host(picture).uFlockView
      const [x, y, w, h] = picture.common.uWorld
      assert.ok(x - 0.5 * w >= -2.825 && x + 0.5 * w <= 2.825)
      assert.ok(y - 0.5 * h >= -0.06 && y + 0.5 * h <= 1.06)
      if (previous) {
        assert.ok(Math.abs(count - previous.count) <= 227)
        assert.ok(i > 0 ? count <= previous.count : count >= previous.count)
        assert.ok(Math.hypot(x - previous.x, y - previous.y) < 0.012 * h)
        assert.ok(Math.abs(Math.log(h / previous.h)) < 0.009)
      }
      previous = { x, y, h, count }
    }
  }
})

test('both eyes stay together on the tall side, the shore and the middle panel', () => {
  const layouts = [
    [3840, 1600, null, [0, 0, 3840, 1600]],
    [1440, 2560, null, [0, 0, 1440, 2560]],
    [7680, 2160, [0, 0, 3841, 2160], [3841, 0, 3839, 2160]],
    [11520, 2160, [3840, 0, 3840, 2160], [3840, 0, 3840, 2160]],
    [3424, 2560, [0, 1480, 1920, 1080], [1984, 0, 1440, 2560]],
    [6400, 3200, [2560, 1040, 3840, 2160], [0, 0, 2400, 3200]],
    [3840, 4320, [0, 0, 3840, 2160], [0, 0, 3840, 2160]],
    [10240, 1440, [0, 0, 5120, 1440], [0, 0, 5120, 1440]],
  ]
  const directions = new Set()
  for (let n = 0; n < 2911; n++) {
    const { motif, at, shore } = procession(n)[0]
    if (motif !== 'awakening') continue
    directions.add(shore)
    for (const [w, h, rect, [left, top, width, height]] of layouts) {
      const portrait = rect?.map((r, i) => r / (i % 2 ? h : w))
      for (const name of lenses) {
        const cue = observe(name)
        for (const offset of [-0.51, 0.416, 1.78, 2.5]) {
          const frame = score(at + offset, w, h, { portrait, cue })
          const band = host(frame)
          const [x, y, widthAt, heightAt] = frame.common.uWorld
          const { near, far } = eyesAt(band, w / h, band.uFlockView[1])
          const both = name === 'gaze' || offset === 1.78
          const targets = both ? [near, far] : [offset < 1 ? near : far]
          for (const [a, b] of targets) {
            const px = (w * (0.5 + (a - x) / widthAt) - left) / width
            const py = (h * (0.5 + (b - y) / heightAt) - top) / height
            assert.ok(Math.min(px, 1 - px, py, 1 - py) > 0.105, [n, name, offset, px, py].join(' '))
          }
        }
      }
    }
  }
  assert.deepEqual(directions, new Set([-1, 1]))
})

test('one continuous screen centres the gaze even at the aspect of a pair or stack', () => {
  for (const [w, h] of [
    [5120, 1440],
    [7680, 2160],
    [11520, 2160],
    [1280, 1440],
  ]) {
    for (const name of lenses) {
      const cue = observe(name)
      const at = turn + (name === 'gaze' ? 0.4 : -1.83)
      const visit = score(at, w, h, { cue })
      const band = host(visit)
      const [x, y, d, b] = visit.common.uWorld
      const { near, far } = eyesAt(band, w / h, band.uFlockView[1])
      const aim = name === 'gaze' ? near.map((p, i) => 0.5 * (p + far[i])) : near
      assert.ok(Math.abs((aim[0] - x) / d) < 0.01, [w, h, name, aim, x].join(' '))
      assert.ok(Math.abs((aim[1] - y) / b) < 0.04, [w, h, name, aim, y].join(' '))
    }
  }
})

test('the crow lands and leaves before the flock answers on the same evening', () => {
  const cue = screening('answer', sunset, 9801)
  const response = procession(8717)[0]
  assert.equal(response.motif, 'awakening')
  assert.ok(Math.abs(response.at - sunset - 132.723) < 0.001)
  const evening = (offset) => see(sunset + offset, { cue })
  const { visit, rest } = evening(18)
  assert.ok(rest.attention.weight > 0.95)
  assert.ok(Math.abs(visit.at - visit.wait - sunset - 10.168) < 0.001)
  assert.ok(Math.abs(visit.at - sunset - 27.442) < 0.001)
  for (const q of [0, 10, 18, 28, 60, 120, 145, 160, 300, 900])
    assert.deepEqual(evening(q), see(sunset + q))
  assert.equal(evening(60).visit, null)
  const face = evening(133.15)
  assert.equal(host(face).uFlockView[0], 38170)
  assert.ok(Math.abs(face.common.uWorld[3] - 0.655) < 0.001)
})

test('the camera gives the head room to turn without braking at the edge of the coast', () => {
  const cue = screening('answer', sunset, 9801)
  const turn = procession(8717)[0].at
  for (const [w, h, portrait] of [
    [3840, 1600],
    [1440, 2560],
    [5120, 1440],
    [7680, 2160, [0, 0, 0.5, 1]],
    [11520, 2160, [1 / 3, 0, 1 / 3, 1]],
    [10240, 1440, [0, 0, 0.5, 1]],
    [3840, 4320, [0, 0, 1, 0.5]],
  ]) {
    let prior, speed
    for (let i = -732; i <= 732; i++) {
      const t = turn + i / 60
      const { uWorld } = score(t, w, h, { cue, portrait }).common
      const [x, y, width, height] = uWorld
      assert.ok(Math.abs(x) + width / 2 <= 2.825)
      assert.ok(Math.abs(y - 0.5) + height / 2 <= 0.56)
      if (prior) {
        const step = [(x - prior[0]) / height, (y - prior[1]) / height, Math.log(height / prior[3])]
        assert.ok(Math.hypot(...step) < 0.004)
        if (speed) assert.ok(Math.hypot(...step.map((s, j) => s - speed[j])) < 0.00004)
        speed = step
      }
      prior = uWorld
    }
  }
})
