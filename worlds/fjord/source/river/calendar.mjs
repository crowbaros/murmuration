// Seconds from 2026-01-01 00:00 UTC. Sea-level east/north/up coordinates
// without refraction. Short series for the Sun, nutation and lunar orbit
// after Meeus, Astronomical Algorithms, 2nd ed., chapters 12, 22, 25 and 47.
const rad = Math.PI / 180
const tau = 2 * Math.PI
const { sin, cos, asin, atan2, hypot } = Math
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
const unit = (v) => {
  const length = hypot(...v)
  return v.map((x) => x / length)
}

// Retain the largest periodic terms in lunar longitude, latitude and
// distance. Small parallax errors are most visible near a rising Moon.
function lunarOrbit(t, anomaly) {
  const longitude = rad * (218.3164477 + t * (481267.88123421 - 0.0015786 * t))
  const d = rad * (297.8501921 + t * (445267.1114034 - 0.0018819 * t))
  const m = rad * (134.9633964 + t * (477198.8675055 + 0.0087414 * t))
  const f = rad * (93.272095 + t * (483202.0175233 - 0.0036539 * t))
  const e = 1 - t * (0.002516 + 0.0000074 * t)
  const a = rad * (119.75 + 131.849 * t)
  const delta =
    6.288774 * sin(m) +
    1.274027 * sin(2 * d - m) +
    0.658314 * sin(2 * d) +
    0.213618 * sin(2 * m) -
    0.185116 * e * sin(anomaly) -
    0.114332 * sin(2 * f) +
    0.058793 * sin(2 * d - 2 * m) +
    0.057066 * e * sin(2 * d - anomaly - m) +
    0.053322 * sin(2 * d + m) +
    0.045758 * e * sin(2 * d - anomaly) -
    0.040923 * e * sin(anomaly - m) -
    0.03472 * sin(d) -
    0.030383 * e * sin(anomaly + m) +
    0.015327 * sin(2 * d - 2 * f) -
    0.012528 * sin(m + 2 * f) +
    0.01098 * sin(m - 2 * f) +
    0.010675 * sin(4 * d - m) +
    0.010034 * sin(3 * m) +
    0.008548 * sin(4 * d - 2 * m) -
    0.007888 * sin(2 * d + anomaly - m) -
    0.006766 * sin(2 * d + anomaly) -
    0.005163 * sin(d - m) +
    0.004987 * sin(d + anomaly) +
    0.004036 * sin(2 * d - anomaly + m) +
    0.003994 * sin(2 * d + 2 * m) +
    0.003861 * sin(4 * d) +
    0.003665 * sin(2 * d - 3 * m) -
    0.002689 * sin(anomaly - 2 * m) -
    0.002602 * sin(2 * d - m + 2 * f) +
    0.00239 * sin(2 * d - anomaly - 2 * m) -
    0.002348 * sin(d + m) +
    0.002236 * sin(2 * d - 2 * anomaly) -
    0.00212 * sin(anomaly + 2 * m) -
    0.002069 * sin(2 * anomaly) +
    0.002048 * sin(2 * d - 2 * anomaly - m) +
    0.003958 * sin(a) +
    0.001962 * sin(longitude - f) +
    0.000318 * sin(rad * (53.09 + 479264.29 * t))
  const latitude =
    5.128122 * sin(f) +
    0.280602 * sin(m + f) +
    0.277693 * sin(m - f) +
    0.173237 * sin(2 * d - f) +
    0.055413 * sin(2 * d - m + f) +
    0.046271 * sin(2 * d - m - f) +
    0.032573 * sin(2 * d + f) +
    0.017198 * sin(2 * m + f) +
    0.009266 * sin(2 * d + m - f) +
    0.008822 * sin(2 * m - f) +
    0.008216 * sin(2 * d - anomaly - f) +
    0.004324 * sin(2 * d - 2 * m - f) +
    0.0042 * sin(2 * d + m + f) -
    0.003359 * sin(2 * d + anomaly - f) +
    0.002463 * sin(2 * d - anomaly - m + f) +
    0.002211 * sin(2 * d - anomaly + f) +
    0.002065 * sin(2 * d - anomaly - m - f) -
    0.00187 * sin(anomaly - m - f) +
    0.001828 * sin(4 * d - m - f) -
    0.001794 * sin(anomaly + f) -
    0.001749 * sin(3 * f) -
    0.001565 * sin(anomaly - m + f) -
    0.001491 * sin(d + f) -
    0.001475 * sin(anomaly + m + f) -
    0.00141 * sin(anomaly + m - f) -
    0.001344 * sin(anomaly - f) -
    0.001335 * sin(d - f) +
    0.001107 * sin(3 * m + f) +
    0.001021 * sin(4 * d - f) -
    0.002235 * sin(longitude) +
    0.000382 * sin(rad * (313.45 + 481266.484 * t)) +
    0.000175 * (sin(a - f) + sin(a + f))
  const km =
    385000.56 -
    20905.36 * cos(m) -
    3699.11 * cos(2 * d - m) -
    2955.97 * cos(2 * d) -
    569.93 * cos(2 * m) +
    246.16 * cos(2 * m - 2 * d) -
    204.59 * cos(anomaly - 2 * d) -
    170.73 * cos(m + 2 * d) -
    152.138 * cos(2 * d - anomaly - m) -
    129.62 * cos(anomaly - m) +
    108.743 * cos(d) +
    104.755 * cos(anomaly + m) +
    79.661 * cos(m - 2 * f) +
    48.888 * cos(4 * d - m)
  return [longitude + rad * delta, rad * latitude, km]
}

function tangent([east, north, up]) {
  const azimuth = atan2(east, north)
  return [
    [cos(azimuth), -sin(azimuth), 0],
    [up * sin(azimuth), up * cos(azimuth), -hypot(east, north)],
  ]
}

// Area shared by the two apparent discs, measured in units of the Sun's
// area. Only use true angular offsets here. A projection onto the inlet
// can put two unrelated off-screen lights at the same clamped position.
function obscuration(d, r) {
  if (d >= 1 + r) return 0
  if (d <= Math.abs(1 - r)) return Math.min(1, r * r)
  const x = (d * d + 1 - r * r) / (2 * d)
  const arc = (v) => Math.acos(Math.min(1, Math.max(-1, v)))
  const segment = arc(x) + r * r * arc((d - x) / r) - d * Math.sqrt(Math.max(0, 1 - x * x))
  return Math.min(1, Math.max(0, segment / Math.PI))
}

// Approximate TT minus UT in seconds. Interpolate recent values, then
// join the Espenak/Meeus projections at 2050. The rate of Earth's rotation
// decades from now is unknown, especially important for a conjunction.
function deltaT(yearsSince2000) {
  const y = yearsSince2000
  if (y < 20) return 63.83 + 0.268 * y
  if (y < 26) return 69.19
  if (y < 50) {
    const estimate = (v) => 62.92 + 0.32217 * v + 0.005589 * v * v
    return estimate(y) + (69.19 - estimate(26)) * ((50 - y) / 24)
  }
  return -20 + 32 * ((y + 180) / 100) ** 2 - 0.5628 * (150 - y)
}

function calendarSky(seconds, [latitude, longitude]) {
  const days = 9496.5 + seconds / 86400
  // Earth rotation follows UT. The orbital arguments use an approximate
  // terrestrial time suitable for the contemporary calendar.
  const t = (days + deltaT(days / 365.25) / 86400) / 36525
  const node = rad * (125.04 - 1934.136 * t)
  const nutation = -rad * 0.00478 * sin(node)
  const tilt = rad * (23.439291 - 0.0130042 * t + 0.00256 * cos(node))
  const local = rad * (280.46061837 + 360.98564736629 * days + longitude) + nutation * cos(tilt)
  const phi = latitude * rad
  const north = [0, cos(phi), sin(phi)]

  function horizontal(lon, lat) {
    const x = cos(lat) * cos(lon)
    const y = cos(tilt) * cos(lat) * sin(lon) - sin(tilt) * sin(lat)
    const z = sin(tilt) * cos(lat) * sin(lon) + cos(tilt) * sin(lat)
    const meridian = x * cos(local) + y * sin(local)
    return [
      y * cos(local) - x * sin(local),
      z * cos(phi) - meridian * sin(phi),
      z * sin(phi) + meridian * cos(phi),
    ]
  }

  const anomaly = rad * (357.52911 + 35999.05029 * t - 0.0001537 * t * t)
  const sunLon =
    rad *
    (280.46646 +
      36000.76983 * t +
      0.0003032 * t * t +
      (1.914602 - 0.004817 * t) * sin(anomaly) +
      0.019993 * sin(2 * anomaly) +
      0.000289 * sin(3 * anomaly))
  // WGS84 ellipsoid at sea level. The local vertical differs slightly
  // from the direction to the centre of the Earth.
  const eccentricity2 = 0.00669438
  const n = 6378.137 / Math.sqrt(1 - eccentricity2 * sin(phi) ** 2)
  const site = [
    0,
    -n * eccentricity2 * sin(phi) * cos(phi),
    n * (1 - eccentricity2 * sin(phi) ** 2),
  ]
  const fromHere = (position) => position.map((v, i) => v - site[i])
  const distance = 149597871 * (1.00014 - 0.01671 * cos(anomaly) - 0.00014 * cos(2 * anomaly))
  const sun = horizontal(sunLon + nutation - 0.00569 * rad, 0).map((v) => v * distance)
  const solar = unit(fromHere(sun))
  const [lon, lat, km] = lunarOrbit(t, anomaly)
  const centre = horizontal(lon + nutation, lat).map((x) => x * km)
  const topocentric = fromHere(centre)
  const lunar = unit(topocentric)
  const sunlight = unit(sun.map((v, i) => v - centre[i]))

  // The map is north-up. Rotate the local image into that frame and
  // express the direction to the Sun in the same axes as the normals.
  const [right, down] = tangent(lunar)
  const angle = -atan2(dot(right, north), -dot(down, north))
  const x = dot(right, sunlight)
  const y = dot(down, sunlight)
  const z = Math.min(1, Math.max(-1, -dot(lunar, sunlight)))
  const solarRadius = asin(695700 / distance)
  const radius = asin(1737.4 / hypot(...topocentric))
  const offset =
    dot(solar, lunar) > 0.999
      ? tangent(solar).map((axis) => dot(axis, lunar) / solarRadius)
      : [4, 4]
  return {
    solar,
    lunar,
    north,
    sidereal: local / tau - Math.floor(local / tau),
    solarRadius,
    radius,
    offset,
    covered: obscuration(hypot(...offset), radius / solarRadius),
    angle,
    fraction: (1 + z) / 2,
    light: [x * cos(angle) - y * sin(angle), y * cos(angle) + x * sin(angle), z],
  }
}

// The inlet opens to the west-southwest. The same pinhole view is used
// by the sky, glints, cloud shadows and the reflected picture.
const bearing = 245 * rad
function cameraVector([east, north, up]) {
  return [
    east * cos(bearing) - north * sin(bearing),
    north * cos(bearing) + east * sin(bearing),
    up,
  ]
}

function inletSky(seconds, observer) {
  const sky = calendarSky(seconds, observer)
  function project(position) {
    const [side, ahead, up] = cameraVector(position)
    const lens = 2.85 / Math.max(0.32, ahead)
    // Keep off-screen light directions finite as the source passes behind
    // the observer. Only a forward-facing source can light a visible disc.
    return {
      x: Math.min(3.6, Math.max(-3.6, side * lens)),
      y: Math.min(1.4, Math.max(-1.4, 0.786 - up * lens)),
      altitude: asin(Math.min(1, Math.max(-1, up))) / rad,
      ahead,
      lens,
    }
  }
  const solar = project(sky.solar)
  const lunar = project(sky.lunar)
  return {
    ...sky,
    solar,
    lunar,
    pole: cameraVector(sky.north),
    solarRadius: sky.solarRadius * solar.lens,
    radius: sky.radius * lunar.lens,
  }
}

export { calendarSky, inletSky }
