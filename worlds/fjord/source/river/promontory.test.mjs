import { test } from 'node:test'
import assert from 'node:assert/strict'
import { score, procession, horizonTime, screening } from './currents.mjs'
import { coastline, overPoint, shoreWindow } from './promontory.mjs'
import { viewfinder } from './framing.mjs'
import { flight } from './flight.mjs'
import { weatherAt } from './weather.mjs'

const visit = (i) => shoreWindow(i, procession, horizonTime)
const frame = (t, options = {}, aspect = 16 / 9) => score(t, 1080 * aspect, 1080, options)

test('the coast stays open for the next group and gives each landmark time out of view', () => {
  const history = new Map()
  const sites = []
  for (let i = -590; i < 640; i++) {
    const site = visit(i)
    if (!site) continue
    const { at, duration, name, seed } = site
    const last = history.get(name)
    if (last) assert.ok(at - last >= 806)
    history.set(name, at)
    sites.push([i, site])
    assert.ok(duration >= 98 && duration < 280)
    if (name === 'moon') assert.ok(weatherAt(at + duration / 2).moon > 0.46)
    for (const q of [
      0,
      1,
      11,
      duration * 0.327,
      duration * 0.5,
      duration * 0.64,
      duration - 3,
      duration - 0.001,
    ]) {
      const p = frame(at + q)
      assert.equal(p.coast.seed, seed)
      for (const k of [
        'river',
        'skimming',
        'crossing',
        'ascent',
        'pursuit',
        'reach',
        'visit',
        'gate',
        'hold',
      ])
        assert.ok(!p[k], k)
      assert.deepEqual(p.passes, [])
      assert.equal(p.common.uInversion[1], 0)
      assert.equal(p.common.uBreach[1], 0)
    }
    assert.equal(frame(at - 0.01).coast, null)
    assert.equal(frame(at + duration).coast, null)
    const t = at + duration * 0.5
    assert.equal(frame(t, { locked: true }).coast, null)
    assert.equal(frame(t, { reduced: true }).coast, null)
    assert.deepEqual(frame(t, { natural: true }).coast, frame(t).coast)
  }
  assert.equal(history.size, 6)
  assert.ok(sites.length > 209 && sites.length < 510)
  for (const [i, site] of sites.reverse()) assert.deepEqual(visit(i), site)
})

test('the long lens can turn past both sides of the headland and cross panel joins', () => {
  let east = -Infinity,
    west = Infinity
  for (const i of [3, 8, 12, 15, 18, 22, 23, 29, 33, 36]) {
    const site = visit(i)
    const { at, duration } = site
    for (const ratio of [0.5, 16 / 9, 32 / 9, 48 / 9]) {
      let prev
      for (let j = -1; j <= Math.ceil(duration * 3) + 1; j++) {
        const t = at + j / 3
        const scene = frame(t, {}, ratio)
        const { uWorld: w, uTravel: v } = scene.common
        const [x, y, width, h] = w
        if (ratio === 16 / 9) {
          east = Math.max(east, x)
          west = Math.min(west, x)
        }
        assert.ok(Math.abs(x) + width * 0.5 < 2.827 && y - h * 0.5 > -0.061 && y + h * 0.5 < 1.061)
        if (prev) {
          const [a, b, , height] = prev.w
          const pan = ((Math.hypot(x - a, y - b) + 0.5 * Math.abs(h - height)) * 3) / h
          assert.ok(pan < 0.136, String([site.seed, ratio, j, pan]))
          assert.ok(3 * Math.hypot(...v.map((z, k) => z - prev.v[k])) < 8)
        }
        prev = { w, v }
      }
    }
    for (const dt of [duration * 0.231, duration * site.pass, duration * 0.711]) {
      const whole = frame(at + dt, {}, 48 / 9)
      for (const x of [0, 3840, 7680]) {
        const piece = frame(at + dt, { wall: [x, 0, 3840, 2160, 11520, 2160] })
        assert.deepEqual(piece.coast, whole.coast)
        assert.deepEqual(piece.common.uWorld, whole.common.uWorld)
        assert.deepEqual(piece.common.uTravel, whole.common.uTravel)
      }
    }
  }
  assert.ok(west < -1.69 && east > 1.61)
})

test('the long lens and the near birds use the same sight line on a tall panel', () => {
  for (const i of [3, 8, 12, 15, 18, 22, 23, 29]) {
    const site = visit(i)
    const time = site.duration * site.pass
    const t = site.at + time
    for (const ratio of [9 / 16, 3 / 4, 1, 16 / 9, 32 / 9, 48 / 9]) {
      const { common } = frame(t, {}, ratio)
      const start = { x: 0, y: 0.5, zoom: 1, travel: [0, 0, 0, 0] }
      const [moonX, moonY] = common.uMoon
      const lens = coastline({ ...site, time }, start, ratio, { x: moonX, y: moonY })
      const mid = viewfinder(lens, ratio)
      const [x, y, w, h] = common.uWorld
      assert.ok(mid.every((v, j) => Math.abs(v - common.uWorld[j]) < 1e-9))
      if (site.name === 'moon') {
        assert.ok(Math.abs(x - moonX) + 0.04 < w * 0.5)
        assert.ok(Math.abs(y - moonY) + 0.04 < h * 0.5)
      }
    }
  }
})

test('the Moon stays clear of panel edges as the camera turns under it', () => {
  let count = 0
  for (let i = 0; i < 486; i++) {
    const site = visit(i)
    if (site?.name !== 'moon') continue
    count++
    for (const n of [1, 2, 3]) {
      for (let j = 0; j <= 22; j++) {
        const t = site.at + site.duration * (0.36 + (0.28 * j) / 22)
        const { uMoon, uWorld } = frame(t, {}, (16 * n) / 9).common
        const [x, y, w, h] = uWorld
        const [mx, my, , radius] = uMoon
        const panel = ((mx - x) / w + 0.5) * n
        const edge = (Math.abs(panel - Math.round(panel)) * w) / n
        assert.ok(edge > radius + 0.047)
        assert.ok(Math.abs(my - y) + radius + 0.014 < h * 0.5)
      }
    }
  }
  assert.ok(count > 9)
})

test('a selected flight takes priority over a turn along the coast', () => {
  for (const i of [3, 8, 12, 15, 18, 22, 29]) {
    const site = visit(i)
    const t = site.at + 0.45 * site.duration
    for (const view of [
      'falls',
      'crosswind',
      'divide',
      'narrows',
      'landing',
      'alongside',
      'treeline',
      'gathering',
      'great',
      'inversion',
    ]) {
      const cue = screening(view, t, 9801)
      for (const q of [0, 17, 37, 61]) assert.equal(frame(t + q, { cue }).coast, null)
      assert.deepEqual(frame(t + 776, { cue }), frame(t + 776))
    }
  }
})

test('the small flights hold speed and separation on the way past each ridge', () => {
  const diff = (a, b) => Math.hypot(...a.map((v, k) => v - b[k]))
  let groups = 0
  for (let i = -115; i < 211; i++) {
    const site = visit(i)
    if (!site) continue
    const time = site.duration * site.pass
    const birds = overPoint({ ...site, time }, 16 / 9)
    if (!birds.length) continue
    groups++
    const shot = frame(site.at + time)
    const cast = flight(null, { ...shot, groups: [] })
    assert.ok(cast.every((b) => b.uPassing[0] !== 0))
    for (let dt = -35; dt <= 35; dt += 0.312) {
      const others = []
      for (const bird of birds) {
        const { path, q } = bird
        const p = path(q + dt)
        const a = path(q + dt - 0.04),
          b = path(q + dt + 0.04)
        const speed = diff(b, a) / 0.08
        assert.ok(speed > 4 && speed < 17)
        assert.ok(p[2] > 3)
        for (const v of others) assert.ok(diff(v, p) > 2)
        others.push(p)
      }
    }
  }
  assert.ok(groups > 42)
})
