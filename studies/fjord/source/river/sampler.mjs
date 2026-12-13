import { createInterface } from 'node:readline'
import { optics } from './director.mjs'
import { score, screening } from './currents.mjs'
import { readFileSync } from 'node:fs'
import { flight } from './flight.mjs'
import { discover } from './vigil.mjs'
const data = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const tracks = new Float32Array(data.buffer, data.byteOffset, data.byteLength / 4)
const readout = createInterface({ input: process.stdin, terminal: false })
for await (const line of readout) {
  const { width, height, options = {}, moment, time, seed, view } = JSON.parse(line)
  if (view) options.cue = screening(view, moment, seed)
  const picture = score(moment + time, width, height, options)
  picture.cast = flight(tracks, picture)
  picture.vigil = discover(moment + time, picture, options)
  picture.lens = optics(picture.common, options.limit)
  process.stdout.write(JSON.stringify(picture) + '\n')
}
