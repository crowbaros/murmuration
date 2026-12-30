function unweave(source, stride, delta = false) {
  if (source.byteLength % stride !== 0) throw Error('Incomplete column')
  const count = source.byteLength / stride
  const result = new Uint8Array(source.byteLength)
  for (let channel = 0; channel < stride; channel++) {
    let total = 0
    for (let column = count * channel, i = channel; i < result.length; column++, i += stride) {
      total = source[column] + (delta ? total : 0)
      result[i] = total
    }
  }
  return result
}

function decodeMesh(data, stride = 24) {
  const [vertices, count] = new Uint32Array(data, 0, 2)
  const split = 8 + vertices * stride
  if (!vertices || !count || split + count * 4 !== data.byteLength) throw Error('Incomplete mesh')
  const sequence = new Uint32Array(data, split, count)
  for (let i = 1; i < count; i++) sequence[i] += sequence[i - 1]
  const target = unweave(new Uint8Array(data, 8, vertices * stride), stride, true)
  return { target, sequence }
}

function decodeStands(source) {
  const groups = []
  let offset = 0
  while (offset < source.byteLength) {
    const [v, n, k] = new Uint32Array(source, offset, 3)
    if (!v || !n || !k || k % 6 !== 0) throw Error('Incomplete stand')
    offset += 12
    const target = new Int16Array(source, offset, v * 8)
    offset += v * 16
    const trees = new Int16Array(source, offset, n * 8)
    offset += n * 16
    const sequence = new Uint16Array(source, offset, k)
    offset += k * 2
    groups.push({ target, trees, sequence })
  }
  return groups
}

function decodeCrowns(source) {
  const trees = []
  let offset = 0
  while (offset < source.byteLength) {
    const sizes = new Uint32Array(source, offset, 2)
    offset += 8
    trees.push(
      Array.from(sizes, (count) => {
        const vertices = new Int16Array(source, offset, 8 * count)
        offset += 16 * count
        return vertices
      })
    )
  }
  return trees
}

function unpackField(name, data) {
  const source = new Uint8Array(data)
  if (name === 'clouds') return unweave(source, 2, true)
  if (name === 'unfold') return unweave(source, 10, true)
  if (name === 'school') return new Int16Array(unweave(source, 40).buffer)
  if (name.endsWith('-ao')) return unweave(source, 2)
  if (name === 'tracks') return new Float32Array(data)
  if (name === 'spruce') return decodeCrowns(data)
  if (name === 'narrows' || name === 'divide' || name === 'cliff') return decodeMesh(data, 16)
  if (name === 'stands' || name === 'groves') return decodeStands(data)
  if (name === 'tide') {
    const indices = new Uint32Array(data)
    for (let i = 1; i < indices.length; i++) indices[i] += indices[i - 1]
    return indices
  }
  if (name === 'scouts') return data
  return decodeMesh(data)
}

export { decodeMesh, unweave, unpackField }
