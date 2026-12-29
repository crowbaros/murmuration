// Read the existing choreography without asking for a directed cue. Each
// sample of the score sees the events within 238 seconds on either side.
((request) => {
  const { moment, seconds, fps, locked, exclude, observer } = JSON.parse(request)
  const candidates = new Map()
  for (let dt = 0; dt <= seconds; dt += 180) {
    for (const event of score(moment + dt, 1920, 1080).events) {
      if (event.motif !== 'free') candidates.set(event.at, event.motif)
      if (event.watch?.last) candidates.set(event.watch.at, 'last')
    }
  }

  const result = []
  for (const [at, name] of candidates) {
    const offset = at - moment
    if (offset < 0 || offset > seconds) continue
    const frame = Math.round(offset * fps)
    // Check the actual camera at the frame we will offer. A calendar
    // Eclipse, a visit to the rock from shore or a filtered figure can
    // be missing even when the underlying event is on the schedule.
    const view = score(moment + frame / fps, 1920, 1080, { locked, exclude, observer })
    const present =
      name === 'last'
        ? view.visit?.last && view.visit.at === at && view.common.uSilence === 1
        : view.flocks.some(
            (band) =>
              band.uWind[1] === motifs[name] && Math.abs(band.uBand[0]) <= 0.5 / fps + 0.00001
          )
    if (present) result.push([name, frame])
  }
  return JSON.stringify(result.sort((a, b) => a[1] - b[1]))
})
