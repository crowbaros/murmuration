import assert from 'node:assert/strict'
import { test } from 'node:test'
import { exposure, score, screening } from './currents.mjs'

const size = [1920, 1080]
const zero = [0, 0, 0, 0]

test('the reflected wing keeps its pixel pitch as the lens changes', () => {
  const cue = screening('crosswind', 383600, 9801)
  for (const [width, height] of [[816, 459], size, [3840, 2160], [1080, 1920], [3840, 1080]]) {
    for (const locked of [false, true]) {
      const changes = new Set()
      for (let i = 0; i <= 96; i++) {
        const c = score(383652 + i / 8, width, height, { cue, locked }).common
        const [x, y, w, h] = c.uSkim
        assert.equal(x, c.uWorld[0])
        assert.equal(y, 0.927)
        assert.ok(w >= c.uWorld[2] + 0.084 - 1e-12 && h >= 0.326 - 1e-12)
        for (const axis of [0, 1]) {
          const pixels = c.uMirrorPixels[axis]
          const pitch = c.uWorld[axis + 2] / c.uBuffer[axis]
          assert.ok(Math.abs(c.uSkim[axis + 2] / pitch - pixels) < 1e-8)
          // The centre stays on a texel boundary through four halvings.
          assert.equal((pixels / 2) % 16, 0)
        }
        changes.add(c.uMirrorPixels.join())
      }
      if (!locked && width === 1920) assert.ok(changes.size > 1)
    }
  }
})

// Project the same place in the frame directly onto the mean water plane.
function water(c, u, v) {
  const [x, y, w, h] = c.uWorld
  const [east, north, rise] = c.uTravel
  const [shoal, , , tide] = c.uShallows
  const local = c.uReachMist[1]
  const depth = (Math.max(0.31, 5.3 + rise) - shoal * tide) / (y + h * v - 0.786)
  return [
    (x + w * u) * depth + east * (0.243 + 0.757 * shoal) * (1 - local) + c.uStrait[0] * local,
    2.85 * depth + north * (0.196 + 0.804 * shoal) * (1 - local) + c.uStrait[1] * local,
  ]
}

test('water follows the lens, tide and near-shore parallax through a camera move', () => {
  const at = 383600
  const channel = screening('narrows', at, 9801)
  const { at: enter, stride } = channel.narrows
  for (const [t, options] of [
    [at + 67, { natural: true }],
    [at + 53.25, { cue: screening('crosswind', at, 9801) }],
    [28963, { cue: screening('cove', 28940, 9801) }],
    [enter + 40 * stride, { cue: channel }],
    [enter + 90 * stride, { cue: channel }],
    [386543.13, { cue: screening('answer', 386529.55, 9801) }],
    [1000000000.25, { natural: true }],
  ]) {
    const picture = exposure(t, ...size, options)
    const c = picture.common
    const { uWaveView, uWaveTravel, ...original } = c
    assert.deepEqual({ ...picture, common: original }, score(t, ...size, options))
    if (c.uWorld[1] + c.uWorld[3] / 2 <= 0.786) {
      assert.deepEqual(uWaveView, zero)
      assert.deepEqual(uWaveTravel, zero)
      continue
    }
    const end = score(t + 1 / 20, ...size, options).common
    const [x, y, w, h] = c.uWorld
    const [dx, dy, dw, dh] = uWaveView
    const [east, north, rise, gain] = uWaveTravel
    const [shoal, , , tide] = c.uShallows
    const near = shoal + (1 - shoal) * c.uReachMist[1] + gain
    const height = Math.max(0.31, 5.3 + c.uTravel[2]) - shoal * tide + rise
    for (const u of [-0.47, 0, 0.41]) {
      const v = 0.493
      const range = height / (y + dy + h * (1 + dh) * v - 0.786)
      const px =
        range * (x + dx + w * (1 + dw) * u) + (c.uTravel[0] + east) * (0.243 + 0.757 * near)
      const py = range * 2.85 + (c.uTravel[1] + north) * (0.196 + 0.804 * near)
      const [a, b] = water(end, u, v)
      assert.ok(Math.hypot(px - a, py - b) < 1e-7)
    }
  }
})

test('a seek and both sides of a panorama get the same water footprint', () => {
  const t = 383667
  const whole = exposure(t, ...size)
  exposure(t + 800, ...size)
  exposure(t - 74, ...size)
  assert.deepEqual(exposure(t, ...size), whole)
  for (const [left, width] of [[0, 817], [817, 1103]]) {
    const wall = [left, 0, width, 1080, ...size]
    const { common } = exposure(t, width, 1080, { wall })
    assert.deepEqual(common.uWaveView, whole.common.uWaveView)
    assert.deepEqual(common.uWaveTravel, whole.common.uWaveTravel)
  }
  for (const options of [{ locked: true }, { reduced: true }]) {
    const { common } = exposure(t, ...size, options)
    assert.deepEqual(common.uWaveView, zero)
    assert.deepEqual(common.uWaveTravel, zero)
  }
})
