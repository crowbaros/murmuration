import assert from 'node:assert/strict'
import { horizonTime, names, procession, score } from '../../../worlds/fjord/source/river/currents.mjs'

const day = 86400
const days = Array.from({ length: 7 }, () => Object.fromEntries(names.map((k) => [k, 0])))
const signature = ['great', 'passage', 'eclipse', 'leviathan', 'awakening']
const seeds = new Set()
const marks = []
const open = []
const start = 4880
const end = start + 1200

for (let i = -3; horizonTime(i) < days.length * day + 400; i++) {
  for (const event of procession(i)) {
    const { at, seed, motif, anchor } = event
    if (at < 0 || at >= days.length * day) continue
    assert.ok(!seeds.has(seed))
    seeds.add(seed)
    if (!anchor) continue
    const shot = score(at, 3840, 2160)
    const quiet = score(at, 3840, 2160, { natural: true })
    const matching = shot.events.filter((e) => e.seed === seed)
    assert.equal(matching.length, 1)
    assert.equal(matching[0].motif, motif)
    assert.ok(quiet.events.every((e) => e.motif === 'free'))
    assert.ok(quiet.flocks.every((f) => f.uWind[1] === 0))
    days[Math.floor(at / day)][motif]++
    if (signature.includes(motif)) marks.push(at)
    if (at >= start && at < end) open.push({ at, motif, seed })
  }
}

const gaps = marks.slice(1).map((at, i) => at - marks[i])
assert.ok(gaps.length && gaps.every((gap) => gap > 0))
gaps.sort((a, b) => a - b)
const middle = (gaps.length - 1) / 2
const median = 0.5 * (gaps[Math.floor(middle)] + gaps[Math.ceil(middle)])
const counts = Object.fromEntries(names.map((k) => [k, days.reduce((n, d) => n + d[k], 0)]))
assert.equal(
  marks.length,
  signature.reduce((n, k) => n + counts[k], 0),
)

for (const { at, motif, seed } of open) {
  const frame = score(at, 7680, 2160)
  assert.equal(frame.events.find((e) => e.seed === seed)?.motif, motif)
  const quiet = score(at, 7680, 2160, { natural: true })
  assert.ok(quiet.events.every((e) => e.motif === 'free'))
}

const result = {
  days,
  counts,
  distinctSeeds: seeds.size,
  signature,
  signatures: marks.length,
  gapSeconds: { shortest: gaps[0], median, longest: gaps.at(-1) },
  openFlight: { start, end, anchors: open },
}
console.log(JSON.stringify(result, null, 2))
