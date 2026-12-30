// Sample the authored route independently of callback timing and GPU queries.
import assert from 'node:assert/strict'
import { score } from '../../../../worlds/fjord/source/river/currents.mjs'

for (const [width, height] of [
  [3840, 1080],
  [7680, 2160],
  [1280, 720],
]) {
  for (const natural of [false, true]) {
    const marks = {}
    for (let i = 0; i < 40 * 60; i++) {
      const t = 166040 + i / 60
      const { common } = score(t, width, height, { natural, limit: 8192 })
      const altitude = common.uThermal[2]
      const opacity = common.uSummit[3]
      if (altitude === 0) marks.coast ??= i
      if (opacity <= 0.11) marks.fade ??= i
      if (altitude <= 0.0001 && opacity <= 0.05) marks.clear ??= i
      if (opacity === 0) marks.end ??= i
      if (t >= 166050) {
        assert.equal(altitude, 0)
        assert.equal(common.uFalls[3], 0)
      }
      if (t === 166060) assert.equal(Math.round(10000 * opacity), 3528)
    }
    assert.deepEqual(marks, { coast: 252, fade: 1486, clear: 1602, end: 1932 })
    console.log(width, natural ? 'off' : 'scheduled', Object.values(marks).map((i) => 166040 + i / 60))
  }
}

// The locked film covers the same sky but has no mountain exit.
for (let i = 0; i < 240; i++) {
  const { common } = score(166064 + i / 60, 1280, 720, { natural: true, locked: true })
  assert.equal(common.uSummit[3], 0)
}
