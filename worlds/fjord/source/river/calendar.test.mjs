import assert from 'node:assert/strict'
import { test } from 'node:test'
import { calendarSky, inletSky } from './calendar.mjs'
import { score, screening } from './currents.mjs'

const observer = [62, -6]
const weather = { wind: 0.22, heading: 0.67, cover: 0.18, rain: 0, fog: 0.09, wetness: 0.04 }
const utc = (date) => Date.parse(date + 'Z') / 1000 - 1767225600
const picture = (t, options = {}, width = 1920) =>
  score(t, width, 1080, { weather, observer, ...options })
const near = (a, b, tolerance = 1e-9) => assert.ok(Math.abs(a - b) < tolerance, a + ' ≠ ' + b)

test('solar and lunar directions follow the seasons and the date, including leap day', () => {
  // Geometric east/north/up, checked against PyEphem with refraction off.
  for (const [date, sun, moon, percent] of [
    ['2026-01-03T10:03', [0.5466, -0.8374, 0.0063], [-0.5344, 0.8438, 0.0496], 99.86],
    ['2026-01-18T19:52', [-0.8841, 0.1108, -0.454], [-0.8608, 0.0689, -0.5043], 0.087],
    ['2026-01-26T04:47', [0.8411, 0.2338, -0.4877], [-0.3428, 0.9248, -0.1652], 50.12],
    ['2026-06-21T12:00', [0.1031, -0.6182, 0.7792], [0.9995, 0.0175, -0.0248], 45.83],
    ['2026-12-21T12:00', [0.0882, -0.9931, 0.0775], [0.5161, 0.8563, -0.0194], 90.3],
    ['2028-02-29T18:00', [-0.9789, -0.2, -0.0427], [-0.6103, -0.5406, 0.579], 16.38],
  ]) {
    const sky = calendarSky(utc(date), observer)
    for (let axis = 0; axis < 3; axis++) {
      near(sky.solar[axis], sun[axis], 0.0005)
      near(sky.lunar[axis], moon[axis], 0.0016)
    }
    near(sky.fraction * 100, percent, 0.9)
    assert.ok(sky.radius > 0.004 && sky.radius < 0.0051)
  }
})

test('the light on the lunar map points towards the Sun even south of the equator', () => {
  for (const latitude of [-90, -62, 0, 62, 90]) {
    for (let day = -14; day <= 14; day++) {
      const sky = calendarSky(day * 86400, [latitude, 180])
      const other = calendarSky(day * 86400, [latitude, -180])
      const [x, y, z] = sky.light
      near(Math.hypot(x, y, z), 1)
      near((1 + z) / 2, sky.fraction)
      near(other.fraction, sky.fraction)
      const [east, north, up] = sky.lunar
      const length = Math.hypot(east, north)
      const [a, b, c] = sky.solar
      const right = (a * north - b * east) / length
      const down = ((a * east + b * north) * up) / length - c * length
      const angle = Math.atan2(y, x) - sky.angle - Math.atan2(down, right)
      near(Math.cos(angle), 1, 0.0001)
      assert.ok(sky.sidereal >= 0 && sky.sidereal < 1)
    }
  }
})

test('the inlet and every crop see the same Moon at its true position and apparent size', () => {
  for (const [date, x, y, fraction] of [
    ['2026-03-04T05:35', 0.255, 0.218, 0.993],
    ['2026-01-23T20:50', 0.294, 0.124, 0.248],
    ['2026-12-16T22:35', 0.204, 0.351, 0.465],
  ]) {
    const t = utc(date)
    const { uMoon, uLunarLight, uAnvil, uPole } = picture(t).common
    near(uMoon[0], x, 0.001)
    near(uMoon[1], y, 0.001)
    assert.ok(uMoon[2] > 0.5)
    assert.ok(uMoon[3] > 0.012 && uMoon[3] < 0.016)
    near((1 + uLunarLight[2]) * 0.5, fraction, 0.001)
    near(uAnvil[3], calendarSky(t, observer).sidereal)
    near(Math.hypot(...uPole.slice(0, 3)), 1)
    for (const width of [608, 1920, 3840, 5760]) {
      assert.deepEqual(picture(t, { locked: true }, width).common.uMoon, uMoon)
      const wall = [width, 0, width, 1080, 2 * width, 1080]
      assert.deepEqual(picture(t, { wall, reduced: true }, width).common.uMoon, uMoon)
    }
  }
})

test('polar day and night swap hemispheres and hidden lights never draw a disc', () => {
  for (const latitude of [90, -90]) {
    for (const [month, sign] of [
      ['06', 1],
      ['12', -1],
    ]) {
      const t = utc('2026-' + month + '-21T00:00')
      for (const hour of [0, 6, 12, 18]) {
        const { uLight, uPole } = picture(t + hour * 3600, { observer: [latitude, 0] }).common
        assert.equal(uLight[1], latitude * sign > 0 ? 0 : 1)
        assert.equal(uPole[3], 1 - uLight[1])
      }
    }
  }
  for (let t = 0; t < 86400; t += 900) {
    const sky = inletSky(t, observer)
    const { uMoon, uSun, uWorld, uLunarLight, uSolarDisc } = picture(t, { locked: true }).common
    for (const [source, light] of [
      [sky.lunar, uMoon],
      [sky.solar, uSun],
    ]) {
      if (source.altitude < -0.25 || source.ahead < 0) assert.equal(light[2], 0)
      assert.ok(light.every(Number.isFinite))
    }
    if (sky.lunar.altitude < -0.25 || sky.lunar.ahead < 0) assert.equal(uLunarLight[3], 0)
    if (sky.solar.altitude < -0.25 || sky.solar.ahead < 0) assert.equal(uSolarDisc[3], 0)
    assert.deepEqual(uWorld, [0, 0.5, 16 / 9, 1])
  }
})

test('a pale Moon by day casts no moonlight, with both discs hidden in driving rain', () => {
  const t = utc('2026-06-08T10:05')
  const clear = picture(t).common
  assert.equal(clear.uLight[1], 0)
  assert.equal(clear.uMoon[2], 0)
  assert.ok(clear.uLunarLight[3] > 0.9)
  near(0.5 * (1 + clear.uLunarLight[2]), 0.507, 0.001)
  for (const moment of [t, utc('2026-03-02T16:50')]) {
    const rain = picture(moment, { weather: { ...weather, cover: 0.9, rain: 0.72 } }).common
    assert.equal(rain.uLunarLight[3], 0)
    assert.equal(rain.uSolarDisc[3], 0)
  }
})

test('a solar transit changes daylight without summoning a flock or drawing a second Moon', () => {
  // Angular overlap checked independently at the inlet with PyEphem.
  for (const [date, obscured] of [
    ['2026-08-12T17:55', 0.9087],
    ['2080-09-13T16:38', 0.7238],
    ['2082-02-27T16:22', 0.3539],
    ['2090-09-23T17:05', 0.8678],
  ]) {
    const t = utc(date)
    const sky = inletSky(t, observer)
    near(sky.covered, obscured, 0.025)
    const { uSolarDisc, uSun, uMoon, uLunarLight, uLight, uOrbit } = picture(t).common
    assert.ok(uSolarDisc[0] > 0.012 && uSolarDisc[0] < 0.016)
    assert.deepEqual(uSolarDisc.slice(1, 3), sky.offset)
    assert.ok(uSolarDisc[3] > 0.9)
    assert.ok(uSun[2] > 0 && uSun[2] <= 1 - sky.covered)
    assert.equal(uMoon[2], 0)
    assert.equal(uLunarLight[3], 0)
    assert.equal(uOrbit[2], 0)
    assert.ok(uLight[1] < 0.5)
    assert.deepEqual(picture(t, { locked: true }, 608).common.uSolarDisc, uSolarDisc)
  }
  const behind = inletSky(utc('2017-02-09T16:03'), [50, 0])
  assert.ok(behind.solar.ahead > 0 && behind.lunar.ahead < 0)
  assert.equal(behind.covered, 0)
  const t = utc('2026-08-12T17:55')
  let previous = 0
  for (let s = -7200; s <= 7200; s += 5) {
    const sky = calendarSky(t + s, observer)
    assert.ok(sky.covered >= 0 && sky.covered <= 1)
    assert.ok(Math.abs(sky.covered - previous) < 0.004)
    previous = sky.covered
  }
  assert.equal(previous, 0)
})

test('a calendar Passage leaves the direct light to the Sun above the ridge', () => {
  const t = utc('2026-03-18T17:03:51')
  const { uShaft, uSun, uSolarDisc } = picture(t).common
  assert.ok(uSolarDisc[3] > 0.9 && uSun[0] > 0.2 && uSun[1] < 0.35)
  assert.ok(uShaft[1] > 0.2 && uShaft[1] < 0.6)
  const rain = picture(t, { weather: { ...weather, rain: 1 } }).common
  assert.ok(rain.uShaft[1] > 0 && rain.uShaft[1] < 0.5 * uShaft[1])
  assert.deepEqual(picture(t, { locked: true }, 608).common.uShaft, uShaft)
})

test('the calendar releases a scheduled Eclipse and keeps time through the Stillness', () => {
  const t = 3293.355
  const authored = score(t, 1920, 1080)
  assert.ok(authored.common.uOrbit[3] > 0.98)
  const live = picture(t)
  assert.equal(live.common.uOrbit[2], 0)
  assert.equal(live.common.uOrbit[3], 0)
  assert.ok(live.flocks.every((b) => b.uWind[1] !== 5))
  assert.equal(live.passes.length, 0)
  const cue = screening('eclipse', 7632, 9801)
  const directed = picture(7641.6, { cue })
  assert.equal(directed.common.uLunarLight, undefined)
  assert.deepEqual(directed, score(7641.6, 1920, 1080, { weather, cue }))
  for (const moment of [166356.896, 166357.396]) {
    const { uAnvil, uMoon } = picture(moment).common
    const sky = inletSky(moment, observer)
    near(uAnvil[3], sky.sidereal)
    near(uMoon[0], sky.lunar.x)
  }
})
