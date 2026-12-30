import { weatherAt } from './weather.mjs'
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { score, screening, procession, horizonTime } from './currents.mjs'

const day = 86400
const live = (t, options = {}) => score(t, 1920, 1080, options)
const events = []
for (let i = -1; horizonTime(i) < day + 300; i++) {
  for (const event of procession(i)) {
    if (event.at >= 0 && event.at < day) events.push(event)
  }
}
const anchors = events.filter((e) => e.anchor)
const legends = anchors.filter((e) =>
  ['great', 'passage', 'eclipse', 'leviathan', 'awakening'].includes(e.motif)
)
const visits = anchors.filter((e) => e.visitor != null)
const delta = (entries) => entries.slice(1).map((e, k) => e.at - entries[k].at)

test('a day of flight has quiet intervals, independent reveals and distinct entrances', () => {
  assert.ok(legends.length >= 42 && legends.length < 120)
  assert.ok(delta(legends).every((d) => d > 515))
  assert.ok(delta(anchors).every((d) => d > 95))
  const quarters = new Set(legends.map((e) => Math.floor((e.at % 900) / 60)))
  assert.ok(quarters.size >= 13, 'the big reveals keep arriving near the quarter hour')
  const visitors = new Set(
    visits
      .filter((e) => e.motif !== 'still')
      .map((e) =>
        live(e.visitor)
          .passes.filter((v) => v.role !== 0)
          .map((v) => v.role)
          .sort()
          .join()
      )
  )
  assert.ok(visitors.size >= 4, 'the same two birds always give away the approach')
  assert.ok(delta(visits.map((e) => ({ at: e.visitor }))).every((d) => d > 110))
  assert.ok(visits.length > 30 && visits.length < 185)
  assert.ok(new Set(events.map((e) => e.seed)).size === events.length)
})

test('calm water, rain and moonlight influence what is possible', () => {
  const reflected = anchors.filter((e) => e.motif === 'inversion')
  assert.ok(reflected.length >= 4)
  for (const event of anchors) {
    const weather = weatherAt(event.at)
    if (event.motif === 'eclipse') assert.ok(weather.moon > 0.53)
    if (event.motif === 'inversion') assert.ok(weather.gust < 0.68 && weather.squall < 0.4)
    if (weather.squall > 0.84) assert.equal(event.motif, 'free')
  }
  const easing = Array.from({ length: 1440 }, (_, i) => weatherAt(i * 60))
  assert.ok(easing.some((w) => w.squall < 0.23 && w.runoff > 0.35))
  assert.ok(easing.some((w) => w.squall < 0.23 && w.runoff < 0.08))
})

test('clock changes, sleep and random seeks do not replay or lose an event', () => {
  const checkpoints = [0, 34.3, 38.4, 899.9, 12345.6, -502.19, 365 * day, 30 * 365 * day]
  const first = checkpoints.map((t) => live(t))
  for (let i = -100; i < 150; i++) live(17.7 + i * 591.9)
  for (const [i, t] of checkpoints.entries()) assert.deepEqual(live(t), first[i])
  for (const event of anchors) {
    const matches = live(event.at).events.filter((e) => e.seed === event.seed)
    assert.equal(matches.length, 1)
    assert.equal(matches[0].motif, event.motif)
  }
  const cue = screening('encounter', 691, 9801)
  for (const t of [0, 18.8, 34.3, 38.4, 56, 78, 121, 145]) {
    const a = live(691 + t - 0.001, { cue })
    const b = live(691 + t + 0.001, { cue })
    assert.ok(a.common.uWorld.every((v, i) => Math.abs(v - b.common.uWorld[i]) < 0.001))
  }
  for (const t of [1037, 1099, 2461, 123456]) assert.deepEqual(live(t, { cue }), live(t))
})

test('reduced motion and ordinary flight exclude choreography', () => {
  for (const e of anchors) {
    const plain = live(e.at, { natural: true })
    assert.ok(plain.events.every((e) => e.motif === 'free'))
    assert.ok(plain.flocks.every((f) => f.uWind[1] === 0))
    const gentle = live(e.visitor ?? e.at, { reduced: true })
    assert.deepEqual(gentle.passes, [])
    assert.ok(gentle.flocks.every((f) => f.uWind[1] === 0))
    assert.deepEqual(gentle.common.uWorld, [0, 0.5, 16 / 9, 1])
    assert.deepEqual(live(e.at, { locked: true }).common.uWorld, [0, 0.5, 16 / 9, 1])
  }
})

const figures = [
  'great',
  'plume',
  'passage',
  'still',
  'eclipse',
  'inversion',
  'leviathan',
  'awakening',
]
const all = [...figures, 'last']

test('skipping one formation leaves an ordinary bank and does not reschedule the others', () => {
  for (const [index, name] of figures.entries()) {
    const { at } = anchors.find((e) => e.motif === name && !e.watch?.last)
    const full = live(at)
    assert.ok(
      full.flocks.some((band) => band.uWind[1] === index + 1),
      name
    )
    for (const locked of [false, true]) {
      const chosen = live(at, { locked, exclude: [name] })
      const ordinary = live(at, { locked, natural: true })
      for (const key of ['common', 'flocks', 'passes', 'gate', 'hold'])
        assert.deepEqual(chosen[key], ordinary[key], name + ' left ' + key)
      assert.ok(chosen.events.every((e) => e.motif !== name))
      for (const e of live(at, { locked }).events) {
        if (e.motif !== name)
          assert.deepEqual(
            chosen.events.find((other) => other.seed === e.seed),
            e
          )
      }
    }
    // A private setting must never change the cached schedule.
    assert.deepEqual(live(at), full)
  }
})

test('the Last Bird and a nearby Leviathan can each leave the other intact', () => {
  const { at, watch } = anchors.find((e) => e.motif === 'leviathan' && e.watch?.last)
  assert.equal(live(watch.at).common.uSilence, 1)
  const withoutExit = live(watch.at, { exclude: ['last'] })
  assert.equal(withoutExit.common.uSilence, 0)
  assert.equal(withoutExit.visit, null)
  assert.ok(withoutExit.flocks.length > 0)
  assert.equal(live(watch.at, { exclude: ['leviathan'] }).common.uSilence, 1)
  assert.deepEqual(live(at, { exclude: ['last'] }).common, live(at).common)
})

test('an excluded cue leaves no lens, clock, follow-up pass or reservation behind', () => {
  for (const name of [...all, 'encounter', 'gaze', 'answer', 'catchlight']) {
    const start = name === 'answer' ? 1810528 : 386529.55
    const cue = screening(name, start, 9801)
    const exclude = [cue.observe ? 'awakening' : name === 'encounter' ? 'great' : name]
    for (const time of [0, 9.6, 21, 30.8, 34.3, 77.71, 140]) {
      for (const mode of [{}, { locked: true }, { reduced: true }]) {
        const options = { ...mode, exclude }
        assert.deepEqual(live(start + time, { ...options, cue }), live(start + time, options))
      }
    }
  }
  for (let s = 0; s < 1200; s += 4.75)
    assert.deepEqual(live(165900 + s, { exclude: all }), live(165900 + s, { natural: true }))
})

test('the Passage keeps the Moon and low flight in view as the corridor closes', () => {
  for (const width of [608, 1080, 1440, 1920, 3840, 5760]) {
    let previous
    for (let s = 42; s <= 75; s += 0.25) {
      const { uWorld, uMoon } = score(165900 + s, width, 1080).common
      const [x, y, w, h] = uWorld
      const [mx, my, light, radius] = uMoon
      assert.ok(light > 0.8)
      assert.ok(my - radius > y - h / 2 + 0.02, `Moon touches the top at ${s}s, width ${width}`)
      assert.ok(Math.abs(mx - x) + radius < w / 2)
      assert.ok(y + h / 2 > 0.93, 'lost low birds below the opening')
      if (s === 60) assert.ok(h < 0.91, 'the camera never enters the corridor')
      if (previous) {
        assert.ok(Math.abs(y - previous[1]) < 0.006)
        assert.ok(Math.abs(h - previous[3]) < 0.01)
      }
      previous = uWorld
    }
  }
})

test('the Passage borrows its night light from the Moon and lets the rain shade it', () => {
  for (const locked of [false, true]) {
    const light = (start) => live(start + 57, { locked }).common.uShaft[1]
    const day = light(1132)
    const dusk = light(20731)
    const night = light(165900)
    const rain = light(117563)
    assert.ok(day > 0.9)
    assert.ok(night > 0.1 && night < 0.3, 'a second bright source appears over the water')
    assert.ok(night < dusk && dusk < day)
    assert.ok(rain > 0 && rain < night)

    const cue = screening('passage', 7632, 9801)
    let prior = 0
    for (let s = -12; s <= 17; s += 0.125) {
      const scene = live(cue.at + s, { locked, cue })
      const shaft = scene.common.uShaft[1]
      assert.ok(shaft < 0.3 && Math.abs(shaft - prior) < 0.012)
      prior = shaft
    }
    assert.equal(prior, 0)
  }
})

test('the moonlit pans leave sky above the disc and room for a low pass', () => {
  const evening = 165900
  for (const width of [608, 1920, 3840, 5760]) {
    // Follow the circling groups, the pair leading into the long
    // Moon view, the flight after the Great Crow and the return at dawn.
    for (const [from, to, natural] of [
      [172, 230, false],
      [172, 210, true],
      [480, 545, false],
      [480, 545, true],
      [685, 765, false],
      [685, 780, true],
      [810, 924, true],
      [875, 924, false],
    ]) {
      let previous
      for (let s = from; s <= to; s += 0.5) {
        const { uWorld, uMoon } = score(evening + s, width, 1080, { natural }).common
        const [x, y, w, h] = uWorld
        const [mx, my, , radius] = uMoon
        assert.ok(my - radius > y - h / 2 + 0.02, `Moon touches the top at ${s}s, width ${width}`)
        assert.ok(Math.abs(mx - x) + radius < w / 2)
        if (s >= 480 && s <= 500) assert.ok(y + h / 2 > 0.93, 'lost water below the pair')
        if (natural && s >= 764 && s <= 780) assert.ok(y + h / 2 > 0.83)
        if (s >= 810) assert.ok(y + h / 2 > 0.7, 'lost the valley at dawn')
        if (previous) {
          assert.ok(Math.abs(y - previous[1]) < 0.01)
          assert.ok(Math.abs(h - previous[3]) < 0.01)
        }
        previous = uWorld
      }
    }
    const fixed = (s) => score(evening + s, width, 1080, { locked: true }).common.uWorld
    assert.deepEqual(fixed(685), fixed(720))
    assert.deepEqual(fixed(720), fixed(780))
  }
})

test('a narrow Moon approach keeps the whole disc inside the side of the frame', () => {
  for (const coast of [62434.64, 305415.27, 397639.07, 432917.4, 456583.02]) {
    for (const width of [608, 1080, 1920]) {
      let previous
      for (let s = -24; s <= 6; s += 0.25) {
        const { uWorld, uMoon } = score(coast + s, width, 1080, { natural: true }).common
        const [x, , w] = uWorld
        assert.ok(Math.abs(uMoon[0] - x) + uMoon[3] < 0.48 * w, `Moon clipped at ${coast + s}`)
        if (previous != null) assert.ok(Math.abs(x - previous) < 0.021 * w)
        previous = x
      }
    }
  }
})

test('without a spectacle the low turn can start well before the Moon shot', () => {
  // These approaches dip below the Moon as the birds turn across the ridge.
  for (const [coast, figure] of [
    [165107, 'still'],
    [15624, 'still'],
    [-41132, 'plume'],
  ]) {
    for (const width of [608, 1920, 5760, 7680]) {
      for (let s = -24; s <= 0; s += 0.5) {
        const { uWorld, uMoon } = score(coast + s, width, 1080, { natural: true }).common
        const view = (exclude) => score(coast + s, width, 1080, { exclude }).common.uWorld
        assert.deepEqual(view([figure]), uWorld, 'late Moon approach after skipping ' + figure)
        assert.deepEqual(view(['eclipse']), view([]), 'an unrelated exclusion changed the shot')
        const [x, y, w, h] = uWorld
        const [mx, my, , radius] = uMoon
        assert.ok(my - radius > y - 0.48 * h, `Moon clipped at ${coast + s}, width ${width}`)
        assert.ok(Math.abs(mx - x) + radius < w / 2)
        assert.ok(y + h / 2 > 0.77, 'lost the low birds above the falls')
      }
    }
  }
})

test('the same instant gives adjacent panels the same world, with a gap if requested', () => {
  for (const [width, height, layout] of [
    [
      7680,
      2160,
      [
        [0, 0, 3840, 2160],
        [3840, 0, 3840, 2160],
      ],
    ],
    [11520, 2160, [0, 3840, 7680].map((x) => [x, 0, 3840, 2160])],
    [
      5344,
      2560,
      [
        [0, 200, 3840, 2160],
        [3904, 0, 1440, 2560],
      ],
    ],
    [
      3840,
      4320,
      [
        [0, 0, 3840, 2160],
        [0, 2160, 3840, 2160],
      ],
    ],
  ]) {
    for (const t of [38.4, 1717, ...legends.slice(0, 5).map((e) => e.at)]) {
      const reference = score(t, width, height)
      const [x, y, w, h] = reference.common.uWorld
      for (const [a, b, m, n] of layout) {
        const panel = score(t, m, n, { wall: [a, b, m, n, width, height] })
        assert.deepEqual(panel.flocks, reference.flocks)
        assert.deepEqual(panel.passes, reference.passes)
        for (const key of ['uWorld', 'uBuffer', 'uLight', 'uAir', 'uMoon']) {
          assert.deepEqual(panel.common[key], reference.common[key])
        }
        const [cx, cy, cw, ch] = panel.common.uView
        assert.ok(Math.abs(((cx - cw / 2 - (x - w / 2)) * width) / w - a) < 1e-7)
        assert.ok(Math.abs(((cy - ch / 2 - (y - h / 2)) * height) / h - b) < 1e-7)
      }
    }
  }
})

test('the Moon and crossing stay together in a tall, stationary view', () => {
  for (const locked of [false, true]) {
    for (const start of [0, 691, 7652, 10525]) {
      const cue = screening('eclipse', start, 791)
      const mid = score(cue.at, 1080, 1920, { cue, locked })
      const [x, y, w, h] = mid.common.uWorld,
        [mx, my, , r] = mid.common.uMoon
      assert.ok(Math.abs(mx - x) + r * 1.24 < w / 2)
      assert.ok(Math.abs(my - y) + r * 1.24 < h / 2)
      assert.ok(mid.flocks.some((b) => b.uWind[1] === 5))
    }
  }
})

test('one front feeds the air, reflected sky, wet ground and steering on every panel', () => {
  const cue = screening('great', 691, 9801)
  const weather = { cover: 0.9, rain: 0.72, fog: 0.44, wind: 0.77, heading: Math.PI, wetness: 0.71 }
  const baseline = live(cue.at, { cue })
  const shot = live(cue.at, { cue, weather })
  assert.equal(shot.common.uLight[2], weather.rain)
  assert.equal(shot.common.uSun[3], weather.cover)
  assert.equal(shot.common.uCoast[0], weather.wetness)
  assert.equal(shot.common.uCoast[2], -weather.wind)
  assert.ok(shot.flocks.length > 0)
  for (const band of shot.flocks) {
    assert.equal(band.uFlow[1], -weather.wind)
    assert.equal(band.uFlow[2], shot.common.uAir[3])
  }
  const tile = score(cue.at, 960, 1080, { cue, weather, wall: [960, 0, 960, 1080, 1920, 1080] })
  assert.deepEqual(tile.flocks, shot.flocks)
  assert.deepEqual(tile.common.uLight, shot.common.uLight)
  assert.deepEqual(live(cue.at, { cue }), baseline)
  const dry = live(cue.at, { cue, weather: { ...weather, rain: 0, fog: 0, wind: 0, cover: 0 } })
  assert.equal(dry.common.uLight[2], 0)
  assert.equal(dry.common.uSun[3], 0)
  assert.ok(dry.common.uLight[3] < shot.common.uLight[3])
  assert.ok(dry.common.uCoast[1] > shot.common.uCoast[1])
})
