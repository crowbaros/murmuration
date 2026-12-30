import { createInterface } from 'node:readline'
import { optics } from './director.mjs'
import { exposure, screening } from './currents.mjs'
import { readFileSync } from 'node:fs'
import { flight } from './flight.mjs'
import { riverFlight } from './falls.mjs'
import { discover } from './vigil.mjs'
const data = readFileSync(new URL('../../drafts/river/tracks.bin', import.meta.url))
const tracks = new Float32Array(data.buffer, data.byteOffset, data.byteLength / 4)
const readout = createInterface({ input: process.stdin, terminal: false })
for await (const line of readout) {
  const { width, height, options = {}, moment, time, seed, view } = JSON.parse(line)
  if (view) options.cue = screening(view, moment, seed)
  const picture = exposure(moment + time, width, height, options)
  if (options.riverPaths) {
    const [x, y, z] = picture.common.uFalls
    const birds = riverFlight(picture.river, width / height)
    const paths = birds.filter((b) => b.opacity > 0.01).map((b) => [...b.path(b.q), b.span * 1.23])
    process.stdout.write(JSON.stringify([[x, y, z, 0], ...paths]) + '\n')
    continue
  }
  picture.cast = flight(tracks, picture)
  picture.vigil = discover(moment + time, picture, options)
  picture.lens = optics(picture.common, options.limit)
  process.stdout.write(JSON.stringify(picture) + '\n')
}
