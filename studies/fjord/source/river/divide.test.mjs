import assert from 'node:assert/strict'
import { test } from 'node:test'
import { horizonTime, procession, score, screening } from './currents.mjs'
import { crossingAt, divide, highFlight, overRidge } from './divide.mjs'
import { weatherAt } from './weather.mjs'
import { transport } from './transport.mjs'

const cue = screening('divide', 990, 9801)
const shot = (t, options) => score(t, 1920, 1080, options)
const route = (i) => crossingAt(i, procession, horizonTime)

function alone(picture) {
  assert.ok(!picture.visit && !picture.reach && !picture.skimming && !picture.ascent)
  assert.equal(picture.hold, null)
  assert.deepEqual(picture.passes, [])
  assert.equal(picture.common.uInversion[1], 0)
  assert.equal(picture.common.uBreach[1], 0)
}

test('an ascent can span several flocks and leaves the inlet free for other encounters', () => {
  let count = 0
  const branches = new Set()
  let previous = -Infinity
  for (let i = -1245; i < 1562; i++) {
    const course = route(i)
    if (!course) continue
    count++
    const { at, duration: d, seed, catchUp, wheel } = course
    assert.ok(d >= 257 && d < 764)
    assert.ok(horizonTime(i) - previous > 1298)
    previous = horizonTime(i)
    assert.ok(weatherAt(horizonTime(i + 1)).squall <= 0.816)
    branches.add(catchUp == null ? 'alone' : catchUp > d / 2 ? 'down' : 'up')
    for (let j = i + 1; horizonTime(j) < at + d; j++) {
      const [event] = procession(j)
      if (event.motif === 'free') continue
      assert.ok(['eclipse', 'plume', 'great', 'passage'].includes(event.motif))
      if (catchUp != null) assert.ok(Math.abs(event.at - at - catchUp) >= 56)
      if (wheel != null) assert.ok(Math.abs(event.at - at - wheel) >= 61)
    }
    for (const dt of [0, 11, 45, 67, d * 0.37, d * 0.53, d * 0.68, d - 63, d - 30, d - 0.1]) {
      const s = shot(at + dt)
      alone(s)
      assert.equal(s.crossing.seed, seed)
      assert.deepEqual(s.crossing, shot(at + dt, { natural: true }).crossing)
      if (dt === 45) {
        assert.equal(shot(at + dt, { locked: true }).crossing, null)
        assert.equal(shot(at + dt, { reduced: true }).common.uSummit[3], 0)
      }
    }
    assert.equal(shot(at - 0.1).crossing, null)
    assert.equal(shot(at + d).crossing, null)
  }
  assert.ok(count > 52 && count < 241)
  assert.equal(branches.size, 3)
})

test('a directed ascent replaces conflicting routes and releases the clock', () => {
  for (const i of [-729, -673, 4, 27, 29, 76, 103, 106, 140, 238, 814]) {
    const at = horizonTime(i) + 87
    const local = screening('divide', at, i >>> 0)
    const { duration: d } = local.divide
    const sample = (dt) => shot(at + dt, { cue: local })
    const start = sample(37)
    for (let dt = 0; dt < d; dt += 1.49) {
      const scene = sample(dt)
      assert.equal(scene.crossing.seed, local.seed)
      assert.equal(scene.gate, null)
      alone(scene)
    }
    assert.deepEqual(sample(d + 864), shot(at + d + 864))
    assert.deepEqual(sample(37), start)
    for (const view of ['alongside', 'great', 'narrows', 'cove', 'last', 'treeline', 'landing']) {
      const other = screening(view, at, 44)
      for (const dt of [0, 16, 23, 36]) assert.equal(shot(at + dt, { cue: other }).crossing, null)
    }
  }
})

test('a stationary lookout above the cloud has its own flight and a gentle alternative', () => {
  const first = shot(990, { cue, locked: true }).common
  for (const dt of [0, 26, 92.3, cue.divide.wheel, cue.divide.catchUp, 317, 415, 1259, 18466]) {
    const fixed = shot(990 + dt, { cue, locked: true })
    const still = shot(990 + dt, { cue, reduced: true })
    for (const { common } of [fixed, still]) {
      assert.deepEqual(common.uSummit, first.uSummit)
      assert.deepEqual(common.uWorld, [0, 0.5, 16 / 9, 1])
      assert.deepEqual(common.uTravel, [0, 0, 0, 0])
      assert.equal(common.uThermal[2], 1)
    }
    assert.equal(still.crossing, null)
    assert.deepEqual(still.passes, [])
    assert.ok(still.events.every((e) => e.motif === 'free'))
    const birds = highFlight(fixed.crossing, 16 / 9)
    if (dt === cue.divide.wheel) assert.ok(birds.length >= 5)
    assert.equal(birds.filter((b) => b.witness).length, dt === cue.divide.catchUp ? 1 : 0)
  }
})

test('the evening crossing leaves room for the upper flight and the ridge below it', () => {
  // The leading flock reaches y = 0.12 as it crosses from the right.
  // The lower bank turns back over the ridge on the way down.
  for (const [start, end, ceiling] of [
    [52, 63, 0.1],
    [114, 120, 0.34],
  ]) {
    for (let t = start; t <= end; t++) {
      const { uWorld } = shot(165900 + t, { natural: true }).common
      const [, y, , h] = uWorld
      assert.ok(y - 0.5 * h < ceiling, String([t, y - 0.5 * h]))
      assert.ok(y + 0.5 * h > 0.87, String([t, y + 0.5 * h]))
    }
  }
  for (let t = 0; t <= 76; t += 2) {
    const { uWorld, uMoon } = shot(165900 + t, { natural: true }).common
    const top = uWorld[1] - 0.5 * uWorld[3]
    assert.ok(uMoon[1] - uMoon[3] - top > 0.02, String([t, top]))
  }
})

test('the climb clears the Moon before looking down into the pass', () => {
  // On a long climb the top of the frame used to graze the disc for over a minute.
  for (const width of [1920, 3840]) {
    for (let t = 40; t <= 172; t += 2) {
      const { uWorld, uMoon } = score(165540 + t, width, 1080, { natural: true }).common
      const [x, y, w, h] = uWorld
      const [east, centre, , r] = uMoon
      assert.ok(centre - r - (y - h * 0.5) > 0.032 * h, String([width, t]))
      assert.ok(Math.abs(east - x) + r < 0.48 * w)
      if (t >= 93) assert.ok(y + h * 0.5 > 0.87, 'lost the ridge on the way up')
    }
  }
  const { uWorld, uMoon } = shot(165780, { natural: true }).common
  assert.ok(uWorld[1] - 0.5 * uWorld[3] > uMoon[1] + uMoon[3])
})

test('the thermal keeps the Moon and lower ridge together as the rain clears', () => {
  // The distant flock reached the Moon while the upper edge of the
  // frame was still cutting through it. Keep the valley below the birds.
  for (const width of [608, 1920, 3840, 5760]) {
    for (let t = 101; t <= 138; t++) {
      const { uWorld, uMoon } = score(91280 + t, width, 1080, { natural: true }).common
      const [x, y, w, h] = uWorld
      const [east, centre, , r] = uMoon
      assert.ok(centre - r - (y - h / 2) > 0.09 * h, String([width, t]))
      assert.ok(Math.abs(east - x) + r < 0.46 * w)
      assert.ok(y + h / 2 > 0.91)
    }
  }
})

test('opening the lens over the ridge eases into the widest view', () => {
  // On a wide wall the pan and zoom both slowed abruptly at full width.
  for (const width of [1920, 5760]) {
    let previous, speed
    for (let i = 1150; i <= 2180; i++) {
      const t = 165540 + i / 10
      const { uWorld } = score(t, width, 1080, { natural: true }).common
      if (previous) {
        const [, , w, h] = uWorld
        const scale = [w, h, w, h]
        const velocity = uWorld.map((v, j) => (v - previous[j]) / scale[j])
        if (speed) {
          const change = Math.max(...speed.map((v, j) => Math.abs(v - velocity[j])))
          assert.ok(change < 0.0003, String([width, t, change]))
        }
        speed = velocity
      }
      previous = uWorld
    }
  }
})

test('the crows returning from the ridge take turns beating their wings', () => {
  // Follow the five nearby birds over the moonlit inlet. Pairs used to
  // start and finish nearly every burst together, then hang in the same
  // glide for more than six seconds. Keep most of the descent unpowered.
  const route = shot(166004, { natural: true }).crossing
  const effort = []
  let resting = 0
  let longest = 0
  for (let i = 0; i < 650; i++) {
    const site = { ...route, time: route.duration - 81 + i / 10 }
    const group = highFlight(site, 16 / 9).filter((bird) => !bird.witness)
    assert.equal(group.length, 5)
    resting = group.every((bird) => bird.power < 0.23) ? resting + 1 : 0
    longest = Math.max(longest, resting)
    group.forEach(({ power }, j) => (effort[j] ??= []).push(power))
  }
  assert.ok(longest < 40, `Whole group coasting for ${longest / 10}s`)
  for (const [index, strokes] of effort.entries()) {
    const beats = strokes.map((p) => p > 0.38)
    const active = beats.filter(Boolean).length / beats.length
    assert.ok(active > 0.1 && active < 0.42)
    for (const other of effort.slice(0, index)) {
      const separate = beats.filter((flap, i) => flap !== (other[i] > 0.38))
      assert.ok(separate.length > 0.12 * strokes.length, 'repeated matching bursts')
    }
  }
})

test('the camera can start on either side of a turn without snapping to the bird', () => {
  const samples = [route(27), route(264), route(273), route(389), cue.divide]
  for (const site of samples) {
    const { at, catchUp, seed, duration } = site
    const options = site === cue.divide ? { cue } : {}
    assert.ok(catchUp != null)
    for (const aspect of [0.5, 16 / 9, 32 / 9, 48 / 9]) {
      let before = null
      for (let dt = 0; dt <= duration; dt += 0.36) {
        const { uWorld: w, uSummit, uThermal } = score(at + dt, aspect * 1080, 1080, options).common
        const [x, y, width, height] = w
        if (uSummit[3] * uThermal[2] < 1)
          assert.ok(
            y - height * 0.5 > -0.061 && y + height * 0.5 < 1.061,
            String([dt, seed, aspect, y, height, uThermal[2]])
          )
        assert.ok(Math.abs(x) + width * 0.5 < 2.826)
        if (before) {
          const change =
            Math.abs(x - before[0]) + Math.abs(y - before[1]) + 0.5 * Math.abs(height - before[3])
          assert.ok(
            change / (0.36 * height) < 0.185,
            String([seed, aspect, dt, change / (0.36 * height)])
          )
        }
        before = w
      }
    }
  }
})

test('the circling and climbing groups stay separated as they ride the thermal', () => {
  for (let seed = 0; seed < 72; seed++) {
    const route = divide(0, seed)
    for (const fixed of [false, true]) {
      for (let q = 0; q < route.duration; q += 0.381) {
        const site = { ...route, fixed, time: q }
        const birds = highFlight(site, 16 / 9)
        const camera = overRidge(site, q)
        const points = []
        for (const bird of birds) {
          const p = bird.path(q)
          const [x, y, z] = p
          if (bird.opacity < 0.1) continue
          if (!fixed && y < camera[1] + 2.7) continue
          assert.ok(z > 2)
          for (const [a, b, c] of points)
            assert.ok(Math.hypot(x - a, y - b, z - c) > 1.31, String([seed, fixed, q]))
          points.push(p)
        }
      }
    }
  }
})

test('a saved moment resumes the same bank and every panel has the same mountains and flock', () => {
  const file = transport(new URLSearchParams('divide&seed=9801&natural'), false, 1000)
  const t = 1000 + cue.divide.catchUp
  const link = file.bookmark(t)
  const replay = transport(new URLSearchParams(link), false, 4058)
  assert.deepEqual(replay.options.cue, cue)
  assert.ok(replay.options.natural)
  assert.ok(Math.abs(replay.current(4088) - file.current(t)) < 0.000001)
  for (const dt of [22, 41, 77, cue.divide.wheel, 213, cue.divide.catchUp, 301, 329, 372]) {
    const full = score(990 + dt, 11520, 2160, file.options)
    for (const x of [0, 3840, 7680]) {
      const panel = score(990 + dt, 3840, 2160, {
        ...replay.options,
        wall: [x, 0, 3840, 2160, 11520, 2160],
      })
      assert.deepEqual(panel.flocks, full.flocks)
      assert.deepEqual(panel.crossing, full.crossing)
      for (const key of [
        'uSummit',
        'uWorld',
        'uThermal',
        'uMountain',
        'uFocus',
        'uSun',
        'uTravel',
        'uBuffer',
      ]) {
        assert.deepEqual(panel.common[key], full.common[key])
      }
    }
  }
})

test('the fixed Divide releases visitors when it suppresses an Inversion', () => {
  const [event] = procession(48)
  assert.equal(event.motif, 'inversion')
  assert.ok(event.visitor)
  const scheduled = shot(event.visitor, { locked: true })
  assert.ok(scheduled.passes.length > 0)
  const fixed = shot(event.visitor, { cue, locked: true })
  assert.equal(fixed.events.find((e) => e.at === event.at).motif, 'free')
  assert.deepEqual(fixed.passes, [])
  assert.deepEqual(shot(event.visitor, { locked: true }).passes, scheduled.passes)
})
