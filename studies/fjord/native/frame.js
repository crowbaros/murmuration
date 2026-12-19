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
  // Share the Stillness time curve with the simulated bank. Camera travel
  // can retime a shot independently and must never step the birds backwards.
  const air_time = frame.hold ? time + (suspended(frame.hold.time) - frame.hold.time) : time
  // The leaders go first on both sides of a formation. The Stillness
  // holds the birds in view. The Last Bird has its own inlet-wide uSilence.
  let bank_fade = 0
  let bank_returning = false
  for (const { uWind, uBand } of flocks) {
    if (uWind[1] === motifs.free || uWind[1] === motifs.still) continue
    const fade = clamp((18 - Math.abs(uBand[0])) / 14)
    if (fade > bank_fade) {
      bank_fade = fade
      bank_returning = uBand[0] > 0
    }
  }
  return JSON.stringify({
    common,
    flocks,
    trees,
    cast,
    vigil,
    lens,
    framed,
    air_time,
    bank_fade,
    bank_returning,
  })
}

function flockWind(t, strength, heading) {
  if (strength !== undefined) {
    // The same gust moves through the water, mist and wings. Keep the
    // front's heading and vary its speed by at most a quarter either way.
    const speed = strength * (1.5 + gustLine(t))
    return [speed * Math.cos(heading), speed * Math.sin(heading), 0]
  }
  const { wind, gust } = weatherAt(t)
  return [2 * wind, 1.5 * (gust - 0.5), 0]
}

function schedule() {
  return JSON.stringify({ cues, light })
}
