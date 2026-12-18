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
  // Give each formation clear air. In the Stillness the bank remains
  // visible with the other suspended birds.
  let bank_fade = common.uSilence
  for (const { uWind, uBand } of flocks) {
    if (uWind[1] !== motifs.free && uWind[1] !== motifs.still)
      bank_fade = Math.max(bank_fade, hill(uBand[0], -18, -4, 4, 18))
  }
  return JSON.stringify({ common, flocks, trees, cast, vigil, lens, framed, air_time, bank_fade })
}

function flockWind(t) {
  const { wind, gust } = weatherAt(t)
  return [2 * wind, 1.5 * (gust - 0.5), 0]
}

function schedule() {
  return JSON.stringify({ cues, light })
}
