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

function decodeMesh(data) {
  const [vertices, count] = new Uint32Array(data, 0, 2)
  const split = 8 + vertices * 24
  if (!vertices || !count || split + count * 4 !== data.byteLength)
    throw Error('Incomplete bird geometry')
  const sequence = new Uint32Array(data, split, count)
  for (let i = 1; i < count; i++) sequence[i] += sequence[i - 1]
  const target = unweave(new Uint8Array(data, 8, vertices * 24), 24, true)
  return { target, sequence }
}

function unpackField(name, data) {
  const source = new Uint8Array(data)
  if (name === 'clouds') return unweave(source, 2, true)
  if (name === 'unfold') return unweave(source, 10, true)
  if (name === 'school') return new Int16Array(unweave(source, 24).buffer)
  if (name.endsWith('-ao')) return unweave(source, 2)
  if (name === 'tracks') return new Float32Array(data)
  if (name === 'scouts') return data
  return decodeMesh(data)
}

export { decodeMesh, unweave, unpackField }
