import assert from 'node:assert/strict'
import { test } from 'node:test'
import { illumination, weatherAt } from './weather.mjs'

function front(t, wind) {
  const sky = weatherAt(t)
  return illumination(t, false, false, { ...sky, wind }, 0, 0).uGustFront
}

test('a gust reaches the two shores in wind order and dies in calm air', () => {
  for (const direction of [-1, 1]) {
    const peaks = [[], []]
    const previous = [0, 0]
    for (let i = -1000; i < 2600; i++) {
      const t = i / 10
      const [nx, ny, d, strength] = front(t, 0.4 * direction)
      assert.ok([nx, ny, d, strength].every(Number.isFinite))
      assert.ok(strength >= 0 && strength <= 1)
      assert.equal(front(t, 0)[3], 0)
      for (const [j, x] of [-40, 40].entries()) {
        const offset = nx * x + ny * 120 + d
        if (strength > 0.1 && offset <= 0 && previous[j] > 0) peaks[j].push(t)
        previous[j] = offset
      }
    }
    assert.ok(peaks[0].length >= 4)
    assert.equal(peaks[0].length, peaks[1].length)
    const gaps = peaks[1].map((t, i) => direction * (t - peaks[0][i]))
    assert.ok(gaps.every((gap) => gap > 8 && gap < 17))
    assert.ok(Math.max(...gaps) - Math.min(...gaps) > 1)
  }
})

test('seeking, a change of wind and the next gust cannot leave a visible jump', () => {
  const pass = (t, wind, x) => {
    const [nx, ny, d, power] = front(t, wind)
    return power * Math.exp(-((nx * x + ny * 545 + d) ** 2))
  }
  for (const slot of [-125470500, -1, 0, 1, 2082, 125470500]) {
    const t = slot * 79.7
    const later = front(t + 35, 0.5)
    for (const x of [-250, 0, 250]) {
      assert.ok(Math.abs(pass(t - 0.01, 0.5, x) - pass(t + 0.01, 0.5, x)) < 1e-5)
      assert.ok(Math.abs(pass(t + 35, -0.001, x) - pass(t + 35, 0.001, x)) < 1e-5)
    }
    assert.deepEqual(later, front(t + 35, 0.5))
  }
})
