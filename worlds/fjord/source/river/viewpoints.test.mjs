import assert from 'node:assert/strict'
import { optics } from './director.mjs'
import { test } from 'node:test'
import { score, screening, procession } from './currents.mjs'

const shapes = [
  [1080, 1920],
  [3840, 4320],
  [1920, 1080],
  [5120, 2160],
  [7680, 2160],
  [11520, 2160],
]
const exposure = (t, options = {}, [width, height] = [1920, 1080]) =>
  score(t, width, height, options).common

test('a scaled flock buffer does not displace the grain or the focus plane on the panels', () => {
  const cue = screening('alongside', 1150, 9801)
  const wall = [5377, 19, 5120, 2880, 19017, 2948]
  const panel = exposure(cue.visitor, { wall, cue }, [5120, 2880])
  assert.ok(panel.uBuffer[0] < wall[4])
  assert.deepEqual(panel.uFilm, [5377, 49, 19017, 2948])
  assert.deepEqual(panel.uGrain, [5377, 49])
  const lens = optics(panel)
  assert.ok(lens.uGrain.every((v) => v % 16 === 0))
  for (const [i, span] of panel.uPixels.entries()) {
    assert.equal(lens.uFilm[i] + lens.uBorder[i], panel.uFilm[i])
    assert.equal(lens.uFilm[i + 2], panel.uFilm[i + 2])
    assert.ok(lens.uPixels[i] >= span + 2)
    assert.ok(Math.abs(lens.uView[i + 2] / lens.uPixels[i] - panel.uView[i + 2] / span) < 1e-12)
  }
  assert.ok(optics(panel, 5120).uPixels.every((x) => x <= 5120))
  assert.equal(optics(exposure(cue.visitor, { cue, locked: true })), null)
})

test('the shore reveals other channels over a quiet twenty minutes', () => {
  for (const [width, height] of shapes) {
    const views = Array.from({ length: 401 }, (_, k) =>
      exposure(691 + k * 3, { natural: true }, [width, height])
    )
    const range = (values) => Math.max(...values) - Math.min(...values)
    assert.ok(range(views.map((a) => a.uTravel[0])) > 32)
    assert.ok(range(views.map((a) => a.uWorld[0])) > Math.min(0.246, (0.27 * width) / height))
    assert.ok(range(views.map((a) => a.uWorld[3])) > 0.189)
    for (const { uTravel, uWorld, uShallows, uSummit, uThermal } of views) {
      const [x, y, w, h] = uWorld
      assert.ok(5.3 + uTravel[2] > (uShallows[0] ? 0.445 : 1.4))
      assert.ok(Math.abs(x) + w / 2 < 2.837)
      if (uSummit[3] * uThermal[2] < 1) assert.ok(y - h / 2 > -0.067 && y + h / 2 < 1.067)
      else assert.ok(y - h / 2 > -0.234 && y + h / 2 < 1.438)
    }
  }
})

test('a pullback fits the cove across two 32∶9 screens without a sudden stop', () => {
  const size = [10240, 1440]
  const cue = screening('answer', 0, 9801)
  for (const mode of [{ cue }, { natural: true }]) {
    const options = { ...mode, portrait: [0, 0, 0.5, 1] }
    let previous, velocity
    for (let frame = 16200; frame <= 17520; frame++) {
      const view = exposure(1810528 + frame / 60, options, size).uWorld
      const [x, , width, height] = view
      assert.ok(Math.abs(x) + width / 2 <= 2.825, 'frame ' + frame)
      assert.ok(Math.abs(width / height - size[0] / size[1]) < 1e-12)
      if (previous) {
        const delta = view.map((v, i) => v - previous[i])
        if (velocity) assert.ok(Math.hypot(...delta.map((v, i) => v - velocity[i])) < 0.00002)
        velocity = delta
      }
      previous = view
    }
  }
})

test('the observation point and lens stop moving in both comfort modes', () => {
  for (const options of [{ locked: true }, { reduced: true }]) {
    for (const shape of shapes) {
      const first = exposure(83, options, shape)
      for (const k of [-22055, 0, 21.75, 788.5, 4166, 15567]) {
        const next = exposure(k, options, shape)
        assert.deepEqual(next.uTravel, [0, 0, 0, 0])
        assert.deepEqual(next.uWorld, first.uWorld)
      }
    }
  }
})

test('the Moon dims with the crossing and there are independent birds in front', () => {
  const cue = screening('eclipse', 7632, 71)
  for (const shape of shapes)
    for (const locked of [false, true]) {
      const sample = (t) => score(cue.at + t, ...shape, { cue, locked })
      const before = sample(-22),
        during = sample(0.721),
        after = sample(34)
      assert.equal(before.common.uOrbit[3], 0)
      assert.equal(after.common.uOrbit[3], 0)
      assert.equal(during.common.uOrbit[3], 1)
      assert.ok(during.flocks.some((b) => b.uFlow[3] === 4 && b.number >= 39))
      assert.ok(!before.flocks.some((b) => b.uFlow[3] === 4))
      assert.ok(!after.flocks.some((b) => b.uFlow[3] === 4))
      const [x, y, w, h] = during.common.uWorld
      const [mx, my, strength, r] = during.common.uMoon
      assert.equal(strength, 1)
      assert.ok(Math.abs(mx - x) + r * 1.24 < w * 0.5)
      assert.ok(Math.abs(my - y) + r * 1.24 < h * 0.5)
    }
})

test('the camera keeps its momentum where the influence of two encounters overlaps', () => {
  const step = 0.002
  for (const t of [33609.62, 29815.884, 16979.822, 16187.738]) {
    const a = exposure(t - step),
      b = exposure(t),
      c = exposure(t + step)
    for (const [key, limit] of [
      ['uTravel', 18],
      ['uWorld', 0.16],
    ]) {
      const acceleration = Math.hypot(
        ...b[key].map((v, i) => (a[key][i] + c[key][i] - 2 * v) / step ** 2)
      )
      assert.ok(acceleration < limit, key + ' at ' + t + ' changed by ' + acceleration)
    }
  }
})

test('weather and screen motion remain continuous on either side of a cue', () => {
  for (let k = 0; k < 90; k++) {
    const [event] = procession(k)
    for (const t of [
      event.at,
      event.at + 172,
      event.at - 172,
      event.at - 198,
      event.at + 198,
      event.at + 18,
      event.at - 37,
      event.visitor,
      event.watch?.at,
    ]) {
      if (t == null) continue
      const a = exposure(t - 0.001),
        b = exposure(t + 0.001)
      for (const [key, max] of [
        ['uWorld', 0.00047],
        ['uTravel', 0.024],
        ['uLight', 0.0001],
      ]) {
        assert.ok(
          a[key].every((v, i) => Math.abs(v - b[key][i]) < max),
          key + ' ' + t
        )
      }
    }
  }
})
