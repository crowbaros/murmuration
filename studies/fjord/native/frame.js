const tracks = new Float32Array(trackBytes.buffer)

function sample(request) {
  const {
    width,
    height,
    moment,
    time,
    cue,
    seed,
    locked,
    natural,
    reduced,
    dim,
    wall,
    limit,
    portrait_area,
    weather,
  } = JSON.parse(request)
  const options = { locked, natural, reduced, dim, wall, limit, weather }
  if (portrait_area) {
    const [x, y, w, h] = portrait_area
    options.portrait = [x / width, y / height, w / width, h / height]
  }
  if (cue) options.cue = screening(cue, moment, seed)
  const frame = score(time, width, height, options)
  const { common, flocks, trees, framed } = frame
  const cast = flight(tracks, frame)
  const vigil = discover(time, frame, options)
  const lens = optics(common, limit)
  return JSON.stringify({ common, flocks, trees, cast, vigil, lens, framed })
}

function schedule() {
  return JSON.stringify({ cues, light })
}
