import { test } from 'node:test'
import assert from 'node:assert/strict'
import { horizonTime, procession, screening, score } from './currents.mjs'
import { falls, fallsAt, liftTime, riverEye, riverFlight } from './falls.mjs'
import { flight } from './flight.mjs'
import { transport } from './transport.mjs'
import { weatherAt } from './weather.mjs'

const directed = screening('falls', 1080, 9801)
const shot = (t, options) => score(t, 1920, 1080, options)
const route = (i) => fallsAt(i, procession, horizonTime)

function clearAir(frame, seed) {
  assert.equal(frame.river.seed, seed)
  for (const name of [
    'visit',
    'gate',
    'hold',
    'crossing',
    'reach',
    'skimming',
    'ascent',
    'pursuit',
  ])
    assert.ok(!frame[name], name)
  assert.deepEqual(frame.passes, [])
  assert.equal(frame.common.uInversion[1], 0)
  assert.equal(frame.common.uBreach[1], 0)
}

test('the last birds from the breach leave before the climb to the falls', () => {
  const site = route(1347)
  assert.ok(site)
  const { at, seed } = site
  assert.equal(procession(1347)[0].motif, 'leviathan')
  clearAir(shot(at), seed)
})

test('river visits fit between other flights with varied lengths, heights and approaches', () => {
  let count = 0,
    previous = -Infinity
  const options = new Set()
  for (let i = -1500; i < 1800; i++) {
    const site = route(i)
    if (!site) continue
    const { at, duration, seed, side, reverse, low, witness } = site
    count++
    assert.ok(duration >= 164 && duration <= 309)
    assert.ok(at - previous >= 1473)
    previous = at
    assert.ok(weatherAt(at + duration * 0.5).squall <= 0.81)
    options.add([side, reverse, low, witness].join('/'))
    assert.equal(shot(at - 0.01).river, null)
    assert.equal(shot(at + duration).river, null)
    for (const q of [
      0,
      0.93,
      8,
      duration * 0.24,
      site.turn,
      duration * 0.617,
      duration * 0.86,
      duration - 16,
      duration - 0.01,
    ]) {
      const p = shot(at + q)
      clearAir(p, seed)
      assert.deepEqual(shot(at + q, { natural: true }).river, p.river)
      if (q === site.turn) {
        assert.equal(shot(at + q, { locked: true }).river, null)
        assert.equal(shot(at + q, { reduced: true }).common.uFalls[3], 0)
      }
    }
  }
  assert.ok(count > 61 && count < 231)
  assert.equal(options.size, 16)
})

test('inlet traffic stays behind when the camera reaches the cliff', () => {
  const cue = directed
  for (const locked of [false, true]) {
    const frame = score(1080 + cue.falls.turn, 11520, 2160, { cue, locked })
    const actors = flight(null, frame)
    assert.equal(actors.length, 1)
    assert.equal(actors[0].uPassing[0], 0)
  }
  for (const t of [69, 149, 151, 190, 193]) {
    const frame = score(1080 + t, 11520, 2160, { cue })
    assert.equal(frame.common.uFalls[3], 1)
    assert.deepEqual(flight(null, frame), flight(null, { ...frame, groups: [] }))
  }
})

test('a selected river flight borrows the sky and releases it without changing the next visit', () => {
  for (const i of [-907, -387, -151, 7, 19, 53, 84, 85, 141, 175, 183, 193, 1347]) {
    const at = horizonTime(i) + 77
    const cue = screening('falls', at, i >>> 0)
    const { duration } = cue.falls
    const sample = (dt) => shot(at + dt, { cue })
    const first = sample(37.1)
    for (let dt = 0; dt < duration; dt += 1.18) clearAir(sample(dt), cue.seed)
    assert.deepEqual(sample(duration + 844), shot(at + duration + 844))
    assert.deepEqual(sample(37.1), first)
    for (const view of [
      'landing',
      'witness',
      'leviathan',
      'gathering',
      'crosswind',
      'narrows',
      'cove',
      'treeline',
      'divide',
      'great',
      'still',
    ]) {
      const other = screening(view, at, 44)
      for (const dt of [0, 17, 32, 48]) assert.equal(shot(at + dt, { cue: other }).river, null)
    }
  }
})

test('a locked visit stays at the lookout and the gentle choice leaves out the pass', () => {
  const cue = directed
  const initial = shot(1080, { cue, locked: true }).common
  for (const t of [0, 76, cue.falls.turn, 180, 243, 370, 1701, 29280]) {
    const fixed = shot(1080 + t, { cue, locked: true })
    const soft = shot(1080 + t, { cue, reduced: true })
    for (const f of [fixed, soft]) {
      assert.deepEqual(f.common.uFalls, initial.uFalls)
      assert.deepEqual(f.common.uTravel, [0, 0, 0, 0])
      assert.deepEqual(f.common.uWorld, [0, 0.5, 16 / 9, 1])
      assert.ok(f.events.every((e) => e.motif === 'free'))
      assert.deepEqual(f.passes, [])
    }
    assert.equal(fixed.river.fixed, true)
    assert.equal(soft.river, null)
    assert.equal(soft.common.uFocus[0], 0)
    const birds = riverFlight(fixed.river, 16 / 9)
    if (t === 76) assert.ok(birds.length >= 3)
    assert.equal(birds.filter((b) => b.witness).length, t === cue.falls.turn ? 1 : 0)
  }
})

test('water, wings and mist share a clock through the bank and catch up without reversing', () => {
  for (const site of [directed.falls, route(7), route(19), route(53), route(85)]) {
    let previous
    for (let i = -1980; i <= 1980; i++) {
      const q = i / 60
      const time = site.turn + q
      const elapsed = liftTime({ ...site, time }, site.at + time)
      if (previous != null) {
        const rate = (elapsed - previous) * 60
        assert.ok(rate > 0.077 && rate < 1.23)
        if (site.witness && q === 0) assert.ok(Math.abs(rate - site.rate) < 1e-5)
      }
      if (!site.witness || Math.abs(q) >= 31 || i === 0) assert.equal(elapsed, site.at + time)
      previous = elapsed
    }
  }
})

test('every panel and saved moment sees the same line of flight above the same rapids', () => {
  const live = transport(new URLSearchParams('falls&seed=9801&natural'), false, 1000)
  const start = 1000 + directed.falls.turn
  const replay = transport(new URLSearchParams(live.bookmark(start)), false, 4058)
  assert.deepEqual(replay.options.cue, directed)
  assert.ok(replay.options.natural)
  assert.ok(Math.abs(replay.current(4088) - live.current(start)) < 1e-6)
  for (const u of [14, 49, 78, 104, directed.falls.turn, 144, 197, 218]) {
    const full = score(1080 + u, 11520, 2160, live.options)
    for (const x of [0, 3840, 7680]) {
      const panel = score(1080 + u, 3840, 2160, {
        ...replay.options,
        wall: [x, 0, 3840, 2160, 11520, 2160],
      })
      assert.deepEqual(panel.river, full.river)
      assert.deepEqual(panel.flocks, full.flocks)
      for (const name of [
        'uWorld',
        'uFalls',
        'uFocus',
        'uSun',
        'uCoast',
        'uTorrent',
        'uTravel',
        'uBuffer',
        'uAir',
      ])
        assert.deepEqual(panel.common[name], full.common[name])
    }
  }
})

test('the camera glides between the inlet and both heights without a jump at either end', () => {
  for (const site of [
    route(-469),
    route(7),
    route(19),
    route(53),
    route(85),
    route(193),
    directed.falls,
  ]) {
    const opts = site === directed.falls ? { cue: directed } : {}
    for (const ratio of [0.5, 16 / 9, 32 / 9, 48 / 9]) {
      let last
      for (let i = -1; i <= Math.ceil(site.duration * 4) + 1; i++) {
        const { uWorld: w, uFalls: eye } = score(site.at + i / 4, 1080 * ratio, 1080, opts).common
        const [x, y, width, h] = w
        assert.ok(y - h / 2 >= -0.061 && y + h / 2 <= 1.061 && Math.abs(x) + width / 2 <= 2.826)
        if (i < 0 || i / 4 >= site.duration) assert.equal(eye[3], 0)
        if (last) {
          const [u, v, , height] = last
          const change = (Math.abs(x - u) + Math.abs(y - v) + 0.5 * Math.abs(h - height)) / h
          assert.ok(change * 4 < 0.204, String([site.seed, ratio, i / 4, change * 4]))
        }
        last = w
      }
    }
  }
})

test('neighbours turn on rising air, travel apart and keep flying speed as they leave', () => {
  for (let i = 0; i < 88; i++) {
    const site = i < 3 ? [route(7), route(85), directed.falls][i] : falls(0, i)
    for (const fixed of [true, false]) {
      for (let time = site.turn - 79; time < site.turn + 78; time += 0.311) {
        const visit = { ...site, fixed, time }
        const camera = riverEye(visit, time)
        const here = []
        for (const bird of riverFlight(visit, 16 / 9)) {
          const { q, path, opacity } = bird
          if (opacity < 0.05) continue
          const pos = path(q)
          const diff = (p, r) => Math.hypot(...p.map((x, j) => x - r[j]))
          assert.ok(pos[2] > 4)
          if (!bird.witness) {
            const a = path(q - 0.04),
              b = path(q + 0.04)
            const speed = diff(a, b) / 0.08
            const acceleration = Math.hypot(...pos.map((v, k) => (a[k] + b[k] - 2 * v) / 0.0016))
            assert.ok(speed > 4.25 && speed < 17)
            assert.ok(acceleration < 7.6)
            assert.ok(diff(pos, camera) > 3)
          }
          for (const p of here) assert.ok(diff(pos, p) > 1.45, String([i, time, p, pos]))
          here.push(pos)
        }
      }
    }
  }
})
