import assert from 'node:assert/strict'
import {
  horizonTime,
  motifs,
  names,
  procession,
  score,
  screening,
} from '../../../../worlds/fjord/source/river/currents.mjs'
import { rotate } from '../../../../worlds/fjord/source/river/flight.mjs'
import { linger } from '../../../../worlds/fjord/source/river/lookout.mjs'
import { epoch } from '../../../../worlds/fjord/source/river/transport.mjs'

const rate = 60
const day = 86400
const end = 365 * day
const cue = screening('answer', 0, 9801)

function towardsUs(attention) {
  if (attention?.weight !== 1) return false
  const [x, y, z] = rotate(attention.head, [1, 0, 0])
  return Math.abs(x) < 0.18 && y < -0.87 && z < -0.2
}

function directLook(watch) {
  if (!watch?.arrive || watch.last || watch.wait < 16.5) return
  const touchdown = watch.at - watch.wait
  const frames = []
  for (let n = Math.ceil(touchdown * rate); n <= watch.at * rate; n++) {
    if (towardsUs(linger(n / rate, watch)?.attention)) frames.push(n)
  }
  if (!frames.length) return
  const first = frames[0]
  const last = frames.at(-1)
  assert.equal(last - first + 1, frames.length)
  const look = frames[Math.floor(frames.length / 2)]
  const shot = score(look / rate, 3840, 1600, { cue })
  if (shot.visit?.at !== watch.at || !towardsUs(shot.rest?.attention)) return
  return { start: Math.floor(touchdown - 10), first, look, last }
}

function answer(index, visit, watch) {
  const next = procession(index + 1)[0]
  if (next.motif !== 'awakening' || next.at >= end) return
  const middle = Math.round(((watch.at + next.at) / 2) * rate)
  const frame = Math.round((next.at + 0.43) * rate)
  const flight = score(frame / rate, 3840, 1600, { cue })
  const flock = flight.flocks.find((band) => band.uWind[1] === motifs.awakening)
  if (!flock) return
  assert.equal(flock.number, flock.uFlockView[0])
  const ordinary = score(frame / rate, 3840, 1600, { cue, natural: true })
  assert.ok(ordinary.flocks.every((band) => band.uWind[1] === motifs.free))
  return { index, ...visit, middle, answer: frame, birds: flock.number }
}

const counts = Object.fromEntries(names.map((key) => [key, 0]))
const pairs = []
const lengths = []
const motifsOnly = new Set()
const programmes = new Set()
const recent = []
let anchors = 0
for (let i = -1; horizonTime(i) < end; i++) {
  const events = procession(i)
  const { at, watch, motif, shore, habit } = events[0]
  if (at >= 0) {
    counts[motif]++
    anchors++
    recent.push([motif, shore, habit, events.length])
    if (recent.length > 6) recent.shift()
    if (recent.length === 6) {
      motifsOnly.add(recent.map(([kind]) => kind).join('/'))
      programmes.add(recent.map((row) => row.join(',')).join('/'))
    }
  }
  if (!watch || watch.at < 0 || watch.at >= end) continue
  const visit = directLook(watch)
  if (!visit) continue
  lengths.push(visit.last - visit.first + 1)
  const pair = answer(i, visit, watch)
  if (pair) pairs.push(pair)
}
lengths.sort((a, b) => a - b)
const median = (lengths.length - 1) / 2
const duration = {
  shortest: lengths[0],
  middle: (lengths[Math.floor(median)] + lengths[Math.ceil(median)]) / 2,
  longest: lengths.at(-1),
}
const book = {
  epoch,
  rate,
  seconds: end,
  anchors,
  motifs: counts,
  windows: anchors - 5,
  patterns: motifsOnly.size,
  distinct: programmes.size,
  visits: lengths.length,
  duration,
  pairs,
}
console.log(JSON.stringify(book, null, 2))
