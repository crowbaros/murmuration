import assert from 'node:assert/strict'
import { test } from 'node:test'
import { score, screening } from './currents.mjs'
import { discover } from './vigil.mjs'
import { cues, epoch, transport } from './transport.mjs'

const base = 387108
const names = ['lookout', 'profile']

function picture(t, options, width = 3840, height = 1600) {
  const scene = score(t, width, height, options)
  const pose = discover(t, scene, options)
  return { scene, pose }
}

function visit(name, options = {}, seed = 9801) {
  const cue = screening(name, base, seed)
  return (time) => picture(base + time, { cue, ...options })
}

test('the portrait starts on the exposure clock and returns to the running world', () => {
  for (const name of names) {
    const at = visit(name)
    for (const t of [0, 3.165, 5.65, 8.59, 11.99]) {
      const { pose } = at(t)
      assert.equal(pose.uLookout[0], 1)
      assert.equal(pose.uLookout[1], 1)
      assert.equal(pose.uReach[0], 0)
      const closed = t === 3.165 || t === 8.59
      assert.ok(Math.abs(pose.uVigil[0] - Number(closed)) < 1e-10)
    }
    assert.ok(at(15).pose.uLookout[1] > 0 && at(15).pose.uLookout[1] < 1)
    assert.equal(at(18).pose.uLookout[1], 0)
    assert.equal(at(27).pose.uLookLens[2], 0)
    assert.equal(at(34).pose.uReach[0], 0)
    assert.equal(at(34.9).pose.uReach[0], 1)
    assert.equal(at(51).pose, null)
    for (const t of [600, 3600, 86400]) assert.deepEqual(at(t), picture(base + t, {}))
  }
})

test('the locked camera keeps the rock still and finds the distant bank when the bird leaves', () => {
  for (const name of names) {
    const at = visit(name, { locked: true })
    const first = at(0)
    for (const t of [5.65, 10.4, 14, 16, 25, 33, 34.75, 36, 39, 51, 267, 613]) {
      const { scene, pose } = at(t)
      assert.deepEqual(scene.common.uWorld, first.scene.common.uWorld)
      assert.deepEqual(pose.uCentre, first.pose.uCentre)
      assert.deepEqual(pose.uBody, first.pose.uBody)
      assert.deepEqual(pose.uLookLens, first.pose.uLookLens)
    }
    const focus = (t) => at(t).scene.common.uFocus[0]
    assert.ok(focus(34) > focus(36) && focus(36) > 0)
    assert.equal(focus(39), 0)
    assert.equal(at(51).pose.uDeparture[3], 1)
  }
})

test('a later landing keeps the ledge still and leaves the opening gesture behind', () => {
  for (const name of names) {
    const at = visit(name, { locked: true })
    const first = at(0).pose
    let returns = 0
    for (let t = 600; t < 5400; t += 4) {
      const { scene, pose } = at(t)
      if (scene.visit.site !== 9801 || !scene.visit.arrive) continue
      assert.deepEqual(pose.uCentre, first.uCentre)
      assert.deepEqual(pose.uBody, first.uBody)
      assert.deepEqual(pose.uLookLens, first.uLookLens)
      assert.equal(pose.uLookout[0], 1)
      assert.equal(pose.uLookout[1], 0)
      assert.equal(pose.uLookHead, undefined)
      if (pose.uDeparture[3] === 0) returns++
    }
    assert.ok(returns > 0)
  }
})

test('the visit can lead straight into a naturally scheduled formation', () => {
  const start = 387022
  const options = { cue: screening('lookout', start, 9801) }
  for (const locked of [false, true]) {
    const t = start + 110.433
    const { scene } = picture(t, { ...options, locked })
    const bank = scene.events.find((event) => event.motif === 'great')
    assert.ok(bank && !bank.cue)
    const same = picture(t, { locked }).scene.events.find((event) => event.seed === bank.seed)
    assert.deepEqual(bank, same)
    assert.ok(bank.visitor > t && bank.visitor < t + 30)
    assert.equal(
      picture(t, { ...options, locked, natural: true }).scene.events.some(
        (e) => e.motif === 'great'
      ),
      false
    )
  }
})

test('gentle viewing leaves a watchful bird at rest in both compositions', () => {
  for (const name of names) {
    const at = visit(name, { reduced: true })
    const first = at(0)
    const angles = new Set()
    for (let t = 0; t < 112; t += 0.61) {
      const { scene, pose } = at(t)
      assert.deepEqual(scene.common.uWorld, first.scene.common.uWorld)
      assert.deepEqual(pose.uCentre, first.pose.uCentre)
      assert.deepEqual(pose.uLookLens, first.pose.uLookLens)
      assert.equal(pose.uLookout[1], 0)
      assert.equal(pose.uReach[0], 0)
      assert.equal(pose.uDeparture[3], 0)
      angles.add(Math.round(pose.uHead[2] * 20))
    }
    assert.ok(angles.size > 5)
  }
})

test('both watch keys respect natural playback and preserve the seed, time and light in a bookmark', () => {
  for (const [key, name] of [
    ['z', 'lookout'],
    ['q', 'profile'],
  ]) {
    assert.equal(cues[key], name)
    const start = epoch + 333
    const live = transport(new URLSearchParams('natural&dim'), false, start)
    live.select(name, start, 19)
    assert.equal(live.current(start), base)
    assert.equal(live.options.natural, true)
    const saved = live.bookmark(start + 35.625)
    const replay = transport(new URLSearchParams(saved), false, start + 77)
    assert.deepEqual(replay.options, live.options)
    assert.equal(replay.current(start + 77), base + 5.625)
    assert.deepEqual(
      picture(replay.current(start + 77), replay.options),
      picture(live.current(start + 5.625), live.options)
    )
    live.select(null, start + 90)
    assert.equal(live.options.cue, null)
    assert.equal(live.current(start + 90), 423)
  }
})

test('the same pose, focus and optical centre span each view of a desk', () => {
  const layouts = [
    [
      [0, 0, 3840, 2160],
      [3904, 0, 3840, 2160],
    ],
    [
      [0, 0, 3840, 2160],
      [3840, 0, 3840, 2160],
      [7680, 0, 3840, 2160],
    ],
    [
      [0, 0, 3840, 2160],
      [0, 2160, 3840, 2160],
    ],
    [
      [0, 200, 3840, 2160],
      [3896, 0, 1440, 2560],
    ],
  ]
  for (const name of names) {
    const options = { cue: screening(name, base, 9801) }
    for (const layout of layouts) {
      const width = Math.max(...layout.map(([x, , w]) => x + w))
      const height = Math.max(...layout.map(([, y, , h]) => y + h))
      for (const t of [0, 3.165, 5.65, 10, 15, 19, 23, 26.3, 34.6, 35, 42, 51]) {
        const whole = picture(base + t, options, width, height)
        for (const panel of layout) {
          const crop = picture(
            base + t,
            { ...options, wall: [...panel, width, height] },
            panel[2],
            panel[3]
          )
          assert.deepEqual(crop.scene.common.uWorld, whole.scene.common.uWorld)
          assert.deepEqual(crop.pose, whole.pose)
          assert.deepEqual(crop.scene.common.uFocus, whole.scene.common.uFocus)
        }
      }
    }
  }
})

test('the portrait stays on the same panel as the desk is cropped and the bird returns', () => {
  const width = 3840,
    height = 2560
  const panels = [
    [0, 0, 1440, 2560],
    [1440, 100, 2400, 1350],
  ]
  const portrait = [1440 / width, 100 / height, 2400 / width, 1350 / height]
  for (const name of names) {
    const cue = screening(name, base, 9801)
    for (const mode of [{}, { locked: true }, { reduced: true }]) {
      const options = { cue, portrait, ...mode }
      const sample = (t) => picture(base + t, options, width, height)
      const start = sample(0)
      const [x, y, w, h] = start.scene.common.uWorld
      const [cx, cy] = start.pose.uLookLens
      assert.ok(Math.abs((cx - x) / w + 0.5 - portrait[0] - portrait[2] / 2) < 1e-10)
      assert.ok(Math.abs((cy - y) / h + 0.5 - portrait[1] - portrait[3] / 2) < 1e-10)
      for (const time of [0, 5.65, 17.37, 26.3, 34.6, 37, 51]) {
        const whole = sample(time)
        for (const panel of panels) {
          const crop = picture(
            base + time,
            { ...options, wall: [...panel, width, height] },
            panel[2],
            panel[3]
          )
          assert.deepEqual(crop.scene.common.uWorld, whole.scene.common.uWorld)
          assert.deepEqual(crop.pose, whole.pose)
          assert.deepEqual(crop.scene.common.uFocus, whole.scene.common.uFocus)
        }
      }
      if (mode.locked) {
        let returned = false
        for (let t = 600; t < 5400; t += 4) {
          const { scene, pose } = sample(t)
          if (scene.visit.site !== 9801 || !scene.visit.arrive || pose.uDeparture[3] !== 0) continue
          assert.deepEqual(pose.uCentre, start.pose.uCentre)
          assert.deepEqual(pose.uLookLens, start.pose.uLookLens)
          assert.deepEqual(pose.uLookout, [1, 0, start.pose.uLookout[2]])
          returned = true
          break
        }
        assert.ok(returned)
      }
      if (!mode.locked && !mode.reduced) {
        for (const t of [51, 110, 186]) {
          assert.deepEqual(sample(t), picture(base + t, { cue }, width, height))
        }
      }
    }
  }
})

test('a panel choice leaves ordinary visits and flight alone', () => {
  for (const cue of [
    undefined,
    ...['last', 'roost', 'landing', 'great'].map((name) => screening(name, base, 9801)),
  ]) {
    for (const locked of [false, true]) {
      const opts = { cue, locked }
      for (const t of [0, 5, 18, 28, 45]) {
        assert.deepEqual(
          picture(base + t, opts),
          picture(base + t, { ...opts, portrait: [0.5, 0, 0.5, 1] })
        )
      }
    }
  }
})

test('the roost, landing and Last Bird cues keep their own lens and materials', () => {
  for (const name of ['roost', 'landing', 'last']) {
    const { pose } = visit(name)(18)
    assert.equal(pose.uLookout[0], 0)
    assert.deepEqual(pose.uLookLens, [0, 0, 0])
    assert.equal(pose.uLookout[1], 0)
    assert.equal(pose.uLookHead, undefined)
  }
})
