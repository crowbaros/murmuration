const { fround, floor } = Math
const bias = fround(33.33)

function fraction(x) {
  return x - floor(x)
}

function variation(x, y) {
  const a = fraction(fround(x * fround(0.1031)))
  const b = fraction(fround(y * fround(0.103)))
  const c = fraction(fround(x * fround(0.0973)))
  const first = fround(a * fround(b + bias))
  const second = fround(b * fround(c + bias) + first)
  const sum = fround(c * fround(a + bias) + second)
  const pair = fround(fround(a + sum) + fround(b + sum))
  return fraction(fround(pair * fround(c + sum)))
}

function flightKeys(count, seeds) {
  const [x, y, z] = seeds.map(fround)
  const values = new Float32Array(count * 3)
  for (let id = 0; id < count; id++) {
    values[3 * id] = variation(fround(id * fround(0.53)), y)
    values[3 * id + 1] = variation(x, fround(id * fround(0.77)))
    values[3 * id + 2] = variation(fround(id * fround(0.731)), z)
  }
  return values
}

function pathCache(upload, release) {
  const buffers = new Map()
  return (bands) => {
    const wanted = new Map()
    const paths = new Map()
    for (const band of bands) {
      const key = band.uSeed.slice(0, 3).map(fround).join(',')
      paths.set(band, key)
      if (!wanted.has(key) || wanted.get(key).number < band.number) wanted.set(key, band)
    }
    for (const [key, entry] of buffers) {
      if (!wanted.has(key) || entry.count < wanted.get(key).number) {
        release(entry.buffer)
        buffers.delete(key)
      }
    }
    for (const [key, { number, uSeed }] of wanted) {
      if (buffers.has(key)) continue
      buffers.set(key, { count: number, buffer: upload(flightKeys(number, uSeed)) })
    }
    for (const [band, key] of paths) paths.set(band, buffers.get(key).buffer)
    return paths
  }
}

export { flightKeys, pathCache }
