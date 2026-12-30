import assert from 'node:assert/strict'
import { test } from 'node:test'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { procession, horizonTime, score, screening } from './currents.mjs'
import { crosswindAt, chase, prewarmCrosswind } from './crosswind.mjs'
import { weatherAt } from './weather.mjs'
import { transport } from './transport.mjs'

const scene = (t, options) => score(t, 1920, 1080, options)
const origin = 1200
const cue = screening('crosswind', origin, 9801)

function alone(shot) {
  for (const name of ['visit', 'skimming', 'reach', 'ascent', 'crossing', 'hold', 'gate'])
    assert.equal(shot[name], null, name)
  assert.deepEqual(shot.passes, [])
  assert.equal(shot.common.uInversion[1], 0)
  assert.equal(shot.common.uBreach[1], 0)
}

test('ordinary crossings leave room for other flights and many pass high or without the Witness', () => {
  let count = 0
  let touches = 0
  let previous = -Infinity
  const flights = new Set()
  for (let i = -1451; i < 1450; i++) {
    const route = crosswindAt(i, procession, horizonTime)
    if (!route) continue
    const { at, seed, clearance, witness } = route
    assert.ok(at - previous >= 697)
    previous = at
    count++
    const weather = weatherAt(at)
    assert.ok(weather.squall <= 0.74)
    if (!clearance) {
      assert.ok(weather.squall < 0.31 && weather.gust < 0.76)
      touches++
    }
    flights.add(
      [clearance === 0 ? 'wet' : clearance > 6 ? 'high' : 'dry', witness, route.side].join()
    )
    for (const dt of [-57.96, -44, -25, -10, 0, 3, 18, 37, 57.96]) {
      const shot = scene(at + dt)
      alone(shot)
      assert.equal(shot.pursuit.seed, seed)
      assert.equal(shot.pursuit.witness, witness)
      if (!dt) {
        assert.equal(shot.common.uBrush[1], clearance ? 0 : route.side)
        assert.deepEqual(scene(at, { natural: true }).pursuit, shot.pursuit)
        assert.equal(scene(at, { locked: true }).pursuit, null)
        assert.equal(scene(at, { reduced: true }).pursuit, null)
      }
    }
    assert.equal(scene(at - 58.01).pursuit, null)
    assert.equal(scene(at + 58.01).pursuit, null)
  }
  assert.ok(count > 152 && count < 481)
  assert.equal(flights.size, 12)
  assert.ok(touches > 0.071 * count && touches < 0.38 * count)
})

test('the camera and flight return to ordinary playback after a directed encounter', () => {
  for (const i of [-516, -103, 2, 4, 7, 13, 17, 24, 27, 61, 342, 519, 982]) {
    const time = horizonTime(i) + 64
    const event = screening('crosswind', time, i)
    for (let dt = 0.01; dt < 116; dt += 0.383) {
      const shot = scene(time + dt, { cue: event })
      assert.equal(shot.pursuit.seed, i >>> 0)
      alone(shot)
    }
    assert.deepEqual(scene(time + 718, { cue: event }), scene(time + 718))
  }
  const query = transport(new URLSearchParams('crosswind&natural&seed=9801'), false, 300)
  assert.equal(query.current(358), 1258)
  assert.equal(query.options.natural, true)
  assert.deepEqual(query.options.cue, cue)
})

test('the low turn shares a clock with the ripples, sky and following birds', () => {
  for (const seed of [0, 1, 7, 9, 33, 89, 131, 704, 9801, 64972]) {
    const selected = screening('crosswind', origin, seed)
    const at = selected.crosswind.at
    const capture = (t) => scene(at + t, { cue: selected })
    let q = -60
    for (let t = -57.9; t <= 57.9; t += 0.141) {
      const shot = capture(t)
      const site = shot.pursuit
      assert.ok(site.time > q)
      if (t > -57.85) assert.ok(site.time - q < 0.169)
      if (Math.abs(t) < 0.6) assert.ok(site.time - q < 0.034)
      if (Math.abs(t) > 34) assert.ok(Math.abs(site.time - t) < 1e-8)
      q = site.time
      if (Math.abs(t) < 0.2) {
        assert.equal(shot.common.uBrush[0], q)
        assert.equal(shot.common.uBrush[1], site.side)
      }
      assert.equal(shot.common.uLight[2], weatherAt(at + q).squall)
      const flock = chase(site)
      if (Math.abs(q) > 50) continue
      assert.equal(flock.length, site.count)
      assert.equal(flock.filter((b) => b.witness).length, 1)
      const points = []
      for (const bird of flock) {
        const p = bird.path(q)
        const before = bird.path(q - 0.021)
        const after = bird.path(q + 0.021)
        const speed = Math.hypot(...before.map((v, j) => (after[j] - v) / 0.042))
        const acceleration = Math.hypot(
          ...before.map((v, j) => (after[j] + v - 2 * p[j]) / 0.021 ** 2)
        )
        assert.ok(p[2] > (bird.witness ? 0.39 : 1.38))
        assert.ok(speed > 6 && speed < 17)
        assert.ok(acceleration < 14.1)
        for (const other of points) assert.ok(Math.hypot(...p.map((v, j) => v - other[j])) > 4.1)
        points.push(p)
      }
    }
    const reference = capture(-3.8)
    const second = scene(at - 3.8 + 19731, { cue: screening('crosswind', origin + 19731, seed) })
    assert.notEqual(reference.pursuit.wind, second.pursuit.wind)
    assert.deepEqual(capture(-3.8), reference)
  }
})

test('a still shore keeps its frame while gentle playback stays at the main inlet', () => {
  const locked = { cue, locked: true }
  const shore = scene(origin, locked).common
  for (const dt of [0, 28, 57.26, 58, 58.41, 64, 113, 159, 317, 682, 1048]) {
    const { common } = scene(origin + dt, locked)
    assert.deepEqual(common.uWorld, shore.uWorld)
    assert.deepEqual(common.uTravel, shore.uTravel)
    if (Math.abs(dt - 58) < 1)
      assert.deepEqual(common.uBrush, scene(origin + dt, { cue }).common.uBrush)
    const gentle = scene(origin + dt, { cue, reduced: true })
    assert.equal(gentle.pursuit, null)
    assert.deepEqual(gentle.common.uWorld, [0, 0.5, 16 / 9, 1])
    assert.deepEqual(gentle.common.uBrush, [0, 0, 0, 0])
  }
})

test('crosswind paths can be prewarmed before the first visible frame without changing the scene', () => {
  const script = `
    import { procession, horizonTime, score, screening } from './currents.mjs'
    import { prewarmCrosswind } from './crosswind.mjs'
    const cue = screening('crosswind', 1200, 9801)
    const site = cue.crosswind
    const warm = Number(process.argv[1])
    let ready = false
    if (warm) {
      for (let n = 0; n < 6 * warm; n++) {
        const t = site.at - 64 + n / warm
        ready = prewarmCrosswind(t, cue, Math.floor(t / 207.71), procession, horizonTime) || ready
      }
    }
    const shot = score(site.at - 57.9, 1920, 1080, { cue })
    const flock = shot.flocks.map((bird) => ({
      ...bird,
      path: bird.path ? [bird.path(-1), bird.path(0), bird.path(1)] : null,
    }))
    console.log(JSON.stringify({ ready, common: shot.common, pursuit: shot.pursuit, flocks: flock }))
  `
  const run = (mode) => {
    const result = spawnSync(process.execPath, ['--input-type=module', '-e', script, mode], {
      cwd: fileURLToPath(new URL('.', import.meta.url)),
      encoding: 'utf8',
    })
    assert.equal(result.status, 0, result.stderr)
    return JSON.parse(result.stdout)
  }
  const cold = run('0')
  const warm = run('60')
  assert.deepEqual(run('30'), warm)
  assert.equal(warm.ready, true)
  assert.deepEqual(warm.common, cold.common)
  assert.deepEqual(warm.pursuit, cold.pursuit)
  assert.deepEqual(warm.flocks, cold.flocks)
})

test('a directed opening prepares the next ordinary crossing after releasing the camera', () => {
  const k = 1863
  const site = crosswindAt(k, procession, horizonTime)
  const cue = screening('falls', site.at - 900, 9801)
  // A cue still in progress must reserve its own view.
  const overlap = screening('falls', site.at - 20, 9801)
  for (let n = 0; n < 6 * 30; n++) {
    const t = site.at - 64 + n / 30
    assert.equal(prewarmCrosswind(t, overlap, k, procession, horizonTime), false)
    assert.equal(scene(t, { cue }).pursuit, null)
  }
  assert.equal(prewarmCrosswind(site.at - 58, cue, k, procession, horizonTime), true)
  assert.equal(scene(site.at - 57.99, { cue }).pursuit.seed, site.seed)
})
