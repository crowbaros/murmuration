import assert from 'node:assert/strict'
import { test } from 'node:test'
import { discover } from './vigil.mjs'
import { score, screening, procession } from './currents.mjs'
import { transport, epoch, cues } from './transport.mjs'

function observe(t, options, width = 1920, height = 1080) {
  const shot = score(t, width, height, options)
  const pose = discover(t, shot, options)
  return { shot, pose }
}

test('a gentle observer can stay for a long watch without a frozen gaze or takeoff', () => {
  const options = { reduced: true, cue: screening('roost', 691, 9801) }
  const count = new Set()
  const blinks = new Set()
  for (let k = 0; k < 900; k++) {
    const { shot, pose } = observe(1267 + k * 0.11, options)
    assert.deepEqual(shot.passes, [])
    assert.equal(pose.uReach[0], 0)
    count.add(Math.round(pose.uHead[2] * 10))
    if (pose.uVigil[0] > 0.6) blinks.add(Math.floor(k * 0.11))
  }
  assert.ok(count.size > 3)
  assert.ok(blinks.size > 5)
})

test('a scheduled landing goes from flight to a planted interval to a launch', () => {
  const options = { cue: screening('landing', 691, 9801) }
  const { at, wait } = options.cue.watch
  const perch = at - wait
  const atTime = (t) => observe(t, options).pose
  assert.equal(atTime(perch - 3).uReach[0], 1)
  assert.ok(atTime(perch - 3).uReach[2] > 0.9)
  assert.ok(atTime(perch - 0.08).uReach[0] > 0.93)
  assert.equal(atTime(perch - 0.08).uReach[2], 0)
  assert.equal(atTime(perch).uReach[3], 0)
  assert.equal(atTime(perch + 2).uReach[0], 0)
  assert.ok(atTime(at + 0.26).uReach[0] > 0.93)
  assert.equal(atTime(at + 23), null)
  assert.deepEqual(observe(at + 600, options), observe(at + 600, {}))
})
test('the landing cue preserves the clocks and comfort settings of both viewers', () => {
  assert.equal(cues.l, 'landing')
  const start = epoch + 500
  const open = (panel, when) =>
    transport(
      new URLSearchParams(panel + '&landing&sync=' + start + '&seed=584&natural'),
      false,
      when
    )
  const left = open('left', start),
    right = open('right', start + 8)
  assert.equal(left.options.cue.watch.seed, 584)
  assert.equal(left.options.natural, true)
  for (const t of [2, 5.21, 6.56, 7.32, 8.76, 9.87, 10.6, 12.1, 25.71, 27.02, 28.33, 33, 347]) {
    const a = observe(left.current(start + t), left.options, 3840, 2160)
    const b = observe(right.current(start + t), right.options, 3840, 2160)
    assert.deepEqual(a.pose, b.pose)
    assert.deepEqual(a.shot.common.uFocus, b.shot.common.uFocus)
  }
  left.select('landing', start + 70)
  assert.equal(left.options.natural, true)
  assert.equal(left.current(start + 70), 1275)
})
test('the fixed ledge stays where it is and the Witness can return to it', () => {
  const options = { locked: true, cue: screening('roost', 691, 9801) }
  const site = observe(693, options).pose
  let sightings = 0
  for (let i = 7; i < 420; i++) {
    const watch = procession(i)[0].watch
    if (!watch) continue
    const { at, wait } = watch
    for (const t of [at - wait - 20, at - wait - 1, at - wait + 4, at + 17, at + 45]) {
      const { shot, pose } = observe(t, options)
      assert.deepEqual(pose.uCentre, site.uCentre)
      assert.deepEqual(pose.uBody, site.uBody)
      if (t === at - wait + 4 && pose.uDeparture[3] === 0) {
        assert.equal(shot.passes.filter((p) => !p.role).length, 0)
        sightings++
      }
      if (t === at + 45) assert.equal(pose.uDeparture[3], 1)
    }
  }
  assert.ok(sightings >= 5)
})
test('both a discovery and an arrival can be met along the way', () => {
  const arrivals = []
  const waiting = []
  for (let i = 0; i < 850; i++) {
    const here = procession(i)[0].watch
    if (!here) continue
    const { at, wait } = here
    if (here.arrive) arrivals.push(here)
    else waiting.push(here)
    for (const t of [at - wait - 3, at - wait - 0.61, at - wait + 2.5, at - 0.42]) {
      const { pose, shot } = observe(t, {})
      assert.ok(pose)
      assert.equal(shot.passes.filter((p) => !p.role).length, 0)
      if (t === at - wait - 0.61) assert.equal(pose.uReach[0] > 0.98, !!here.arrive)
      for (const value of Object.values(pose)) assert.ok(value.every(Number.isFinite))
    }
  }
  assert.ok(arrivals.length > 7 && waiting.length > 7)
})
