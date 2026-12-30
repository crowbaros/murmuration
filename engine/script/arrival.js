// Called just once for an idle visit. Use the same bearing for every
// aspect ratio, even when screens are rearranged during the crossing.
((request) => {
  const { moment, seed, natural, exclude } = JSON.parse(request)
  const draw = random(seed, 1627 + Math.floor(moment / 60))
  const at = moment + draw(7.8, 9.6)
  const view = (t) => score(t, 1920, 1080, { natural, exclude })
  const frame = view(at)
  const coast = frame.coast
  if (!coast || !['horn', 'sound', 'snow', 'cape'].includes(coast.name)) return 'null'
  const {
    uWorld: [x, y, , height],
    uTravel: [east, north, up],
  } = frame.common
  if (Math.abs(x) < 0.55) return 'null'

  // Leave a bird or a turn already in view undisturbed. Estimate the
  // width of ordinary schools before the per-bird wind and wing motion.
  function occupied(shot) {
    if (shot.visit || shot.gate || shot.hold || shot.crossing || shot.pursuit) return true
    const {
      uWorld: [cx, cy, w, h],
      uTravel: [e, n, z],
    } = shot.common
    return shot.flocks.some(({ number, uBand, uWind, uShape }) => {
      if (number < 1500) return false
      const [age, depth, speed, side] = uBand
      const motion = Math.max(0, 1 - depth / 2890)
      const range = depth - n * motion
      const across = (2.85 * (age * speed * side - e * motion)) / range
      const down = 0.786 - (uWind[0] * depth - 2.85 * z * motion) / range
      const reach = (2.85 * uShape[2]) / range
      return Math.abs(across - cx) < 0.5 * w + reach && Math.abs(down - cy) < 0.35 * h
    })
  }
  if (occupied(frame) || occupied(view(moment))) return 'null'

  // Fly out along the headland. Invert project() at one point in the
  // pan, then let the birds and the camera go their separate ways.
  const side = Math.sign(x)
  const depth = draw(414, 548)
  const speed = draw(15.2, 18.9)
  const motion = 1 - depth / 2890
  const range = depth - north * motion
  const crossing = east * motion + (x * range) / 2.85
  // Keep the cape flight low against the lighter sky below the cloud bank.
  const rise = coast.name === 'cape' ? 0.08 : 0.16
  const level = ((0.786 - y + height * rise) * range + 2.85 * up * motion) / depth
  const origin = at - (side * crossing) / speed
  const sky = weatherAt(at)
  return JSON.stringify({
    origin,
    // Match the outer limit of ordinary schools in currents.mjs.
    max_age: (1.07 * depth + 525) / speed,
    birds: {
      number: Math.round(draw(762, 1352)),
      uBand: [0, depth, speed, side],
      uShape: [Math.floor(draw(0, 4)), draw(0, sun), draw(41, 64), draw(0.46, 0.72)],
      uWind: [level, motifs.free, draw(), 1],
      uSeed: [draw(1, 100), draw(3, 86), draw(0, sun), draw(0.85, 1.13)],
      uFlow: [0, sky.wind, sky.gust, 0],
    },
  })
})
