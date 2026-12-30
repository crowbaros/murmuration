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
    exclude,
    reduced,
    dim,
    wall,
    limit,
    portrait_area,
    weather,
    observer,
  } = JSON.parse(request)
  const options = { locked, natural, exclude, reduced, dim, wall, limit, weather, observer }
  if (portrait_area) {
    const [x, y, w, h] = portrait_area
    options.portrait = [x / width, y / height, w / width, h / height]
  }
  if (cue) options.cue = screening(cue, moment, seed)
  const frame = exposure(time, width, height, options)
  const { common, flocks, trees, framed } = frame
  const cast = flight(tracks, frame)
  const vigil = discover(time, frame, options)
  const lens = optics(common, limit)
  // Share the Stillness time curve with the simulated bank. Camera travel
  // can retime a shot independently and must never step the birds backwards.
  const air_time = frame.hold ? time + (suspended(frame.hold.time) - frame.hold.time) : time
  // Wait for the Great Crow to reach the inlet before giving way.
  // The Stillness holds the birds in view. The Last Bird has its own
  // inlet-wide uSilence.
  const bank = { fade: 0, returning: false, approach: 0 }
  for (const { uWind, uBand } of flocks) {
    if (uWind[1] === motifs.free || uWind[1] === motifs.still) continue
    const approach = uWind[1] === motifs.great && uBand[0] < 0
    const span = approach ? 6 : 14
    const fade = clamp((4 + span - Math.abs(uBand[0])) / span)
    if (fade > bank.fade) {
      bank.fade = fade
      bank.returning = uBand[0] > 0
      bank.approach = approach ? uBand[3] : 0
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
    bank,
  })
}

function flockWind(t, strength, heading) {
  if (strength !== undefined) {
    // Keep the prevailing heading and vary its speed by up to a quarter.
    // The narrow band of lift travels across that flow.
    const speed = strength * (1.5 + gustLine(t))
    const wind = strength * Math.cos(heading)
    return [speed * Math.cos(heading), speed * Math.sin(heading), 0, ...gustFront(t, wind)]
  }
  const { wind, gust } = weatherAt(t)
  return [2 * wind, 1.5 * (gust - 0.5), 0, ...gustFront(t, wind)]
}

function schedule() {
  return JSON.stringify({ cues, light })
}
