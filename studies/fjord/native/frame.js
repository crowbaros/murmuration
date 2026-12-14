const tracks = new Float32Array(trackBytes.buffer)

function sample(request) {
  const { width, height, moment, time, cue, seed, locked, natural, reduced, dim, wall, limit } =
    JSON.parse(request)
  const options = { locked, natural, reduced, dim, wall, limit }
  if (cue) options.cue = screening(cue, moment, seed)
  const frame = score(time, width, height, options)
  const { common, flocks, trees } = frame
  const cast = flight(tracks, frame)
  const vigil = discover(time, frame, options)
  const lens = optics(common, limit)
  return JSON.stringify({ common, flocks, trees, cast, vigil, lens })
}

function schedule() {
  return JSON.stringify({ cues, light })
}
