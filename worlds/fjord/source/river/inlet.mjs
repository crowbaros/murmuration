import { optics } from './director.mjs'
import { exposure } from './currents.mjs'
import { transport, cues } from './transport.mjs'
import { flight } from './flight.mjs'
import { unpackField } from './unpack.mjs'
import { pathCache } from './course.mjs'
import { discover } from './vigil.mjs'

const stage = document.querySelector('#stage')
const canvas = document.querySelector('canvas')
const poster = document.querySelector('#still')
const help = document.querySelector('#help')
const replay = document.querySelector('#replay')
const message = document.querySelector('#message')
let origin = performance.timeOrigin
function instant(stamp = performance.now()) {
  const present = performance.now(),
    wall = Date.now()
  if (Math.abs(wall - present - origin) > 250) origin = wall - present
  return (origin + stamp) / 1000
}
const parameters = () => new URLSearchParams(location.hash.slice(1))
const atlasNames = [
  'stone',
  'soundings',
  'weather',
  'reflection',
  'wind',
  'rock',
  'moon',
  'cape',
  'spur',
  'fronds',
  'skerries',
  'relief',
]
const surfaceNames = [
  'uTerrain',
  'uShelter',
  'uVault',
  'uWater',
  'uGust',
  'uWeather',
  'uFlock',
  'uRock',
  'uHaze',
  'uMoonMap',
  'uCape',
  'uSpur',
  'uMirrors',
  'uFronds',
  'uShelf',
  'uPenumbra',
]
const shaderSources = __SHADERS__
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)')
let options = {},
  clock = null,
  running = false,
  waiting = 0
let program = null,
  bbox = null,
  lastFrame = 0,
  setup = 0,
  refresh = 0,
  policy = 0
let fullSize = false,
  frameCount = 0,
  slowFrames = 0,
  tries = 0
let gpu = null,
  cache = null

function loadScene() {
  const params = parameters()
  clock = transport(params, reducedMotion.matches, instant())
  options = clock.options
  policy = 1
  fullSize = params.has('native')
}

function getBytes(key) {
  const encoded = document.getElementById('asset-' + key).textContent
  if (Uint8Array.fromBase64) return Uint8Array.fromBase64(encoded)
  const characters = atob(encoded)
  const bytes = new Uint8Array(characters.length)
  for (let i = 0; i < bytes.length; i++) bytes[i] = characters.charCodeAt(i)
  return bytes
}
async function inflate(key) {
  const buffer = getBytes(key)
  const input = new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip'))
  return unpackField(key, await new Response(input).arrayBuffer())
}
async function bitmaps(limit) {
  const entries = []
  for (const source of atlasNames) {
    const blob = new Blob([getBytes(source)], { type: 'image/webp' })
    const premultiplyAlpha = source === 'cape' || source === 'spur' ? 'premultiply' : 'none'
    let image = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha })
    if (Math.max(image.width, image.height) > limit) {
      const scale = Math.min(limit / image.width, limit / image.height)
      const smaller = await createImageBitmap(image, {
        premultiplyAlpha,
        resizeWidth: Math.floor(image.width * scale),
        resizeHeight: Math.floor(image.height * scale),
        resizeQuality: 'high',
      })
      image.close()
      image = smaller
    }
    entries.push(image)
  }
  return entries
}
async function decode(limit) {
  const [
    images,
    weather,
    tracks,
    school,
    scouts,
    roster,
    unfold,
    spruce,
    tide,
    cliffs,
    stands,
    ranges,
    cliff,
    groves,
  ] = await Promise.all([
    bitmaps(limit),
    inflate('clouds'),
    inflate('tracks'),
    inflate('school'),
    inflate('scouts'),
    Promise.all(
      ['outlier', 'witness', 'ledge', 'roost'].map(async (stem) => {
        const [geometry, ao] = await Promise.all([inflate(stem), inflate(stem + '-ao')])
        if (ao.byteLength * 12 !== geometry.target.byteLength)
          throw Error('Incomplete shading for ' + stem)
        return { geometry, ao }
      })
    ),
    inflate('unfold'),
    inflate('spruce'),
    inflate('tide'),
    inflate('narrows'),
    inflate('stands'),
    inflate('divide'),
    inflate('cliff'),
    inflate('groves'),
  ])
  if (unfold.byteLength * 24 !== roster[3].geometry.target.byteLength * 10)
    throw Error('Incomplete wing data')
  return {
    images,
    weather,
    tracks,
    school,
    scouts,
    roster,
    unfold,
    spruce,
    tide,
    cliffs,
    stands,
    ranges,
    cliff,
    groves,
  }
}

function shader(gl, type, name, variant = '') {
  if (name === 'birds.vert') variant += '\n#define FLIGHT_KEYS'
  const pass = gl.createShader(type)
  gl.shaderSource(pass, shaderSources.header + '\n' + variant + '\n' + shaderSources[name])
  gl.compileShader(pass)
  if (!gl.getShaderParameter(pass, gl.COMPILE_STATUS))
    throw Error(name + ' ' + gl.getShaderInfoLog(pass))
  return pass
}
function pipeline(gl, vs, fs, variant = '') {
  const obj = gl.createProgram()
  const inputs = [
    shader(gl, gl.VERTEX_SHADER, vs, variant),
    shader(gl, gl.FRAGMENT_SHADER, fs, variant),
  ]
  for (const part of inputs) gl.attachShader(obj, part)
  gl.linkProgram(obj)
  for (const part of inputs) gl.deleteShader(part)
  if (!gl.getProgramParameter(obj, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(obj))
  gl.useProgram(obj)
  const uniforms = []
  for (let i = 0; i < gl.getProgramParameter(obj, gl.ACTIVE_UNIFORMS); i++) {
    const desc = gl.getActiveUniform(obj, i)
    const name = desc.name.split('[')[0]
    const slot = gl.getUniformLocation(obj, desc.name)
    if (name === 'uDeck' || name === 'uRelief') gl.uniform1i(slot, 8)
    else if (name === 'uPeaks') gl.uniform1i(slot, 13)
    else if (surfaceNames.includes(name)) gl.uniform1i(slot, surfaceNames.indexOf(name))
    else uniforms.push([slot, name, desc.type])
  }
  function apply(data) {
    for (const [slot, name, type] of uniforms) {
      const value = data[name]
      if (value === undefined) continue
      if (type === gl.FLOAT_VEC2) gl.uniform2fv(slot, value)
      else if (type === gl.FLOAT_VEC3) gl.uniform3fv(slot, value)
      else if (type === gl.FLOAT_VEC4) gl.uniform4fv(slot, value)
      else if (type === gl.FLOAT) gl.uniform1f(slot, value)
      else throw Error('Unexpected uniform ' + name)
    }
  }
  return {
    select(data) {
      gl.useProgram(obj)
      apply(data)
    },
    apply,
  }
}
function gpuBuffer(gl, values, target = gl.ARRAY_BUFFER) {
  const entry = gl.createBuffer()
  gl.bindBuffer(target, entry)
  gl.bufferData(target, values, gl.STATIC_DRAW)
  return entry
}
function input(gl, location, size, type, stride, offset, step = 0) {
  gl.enableVertexAttribArray(location)
  gl.vertexAttribPointer(location, size, type, false, stride, offset)
  if (step) gl.vertexAttribDivisor(location, step)
}
function schoolArray(gl, stream, geometry) {
  const array = gl.createVertexArray()
  gl.bindVertexArray(array)
  gl.bindBuffer(gl.ARRAY_BUFFER, stream)
  for (let i = 0; i < 3; i++) input(gl, i, 4, gl.SHORT, 40, 8 * i, 1)
  input(gl, 5, 4, gl.SHORT, 40, 24, 1)
  input(gl, 6, 4, gl.SHORT, 40, 32, 1)
  let count = 0
  if (geometry) {
    const [n, k] = new Uint32Array(geometry, 0, 2)
    count = k
    gpuBuffer(gl, new Float32Array(geometry, 8, n * 5))
    input(gl, 3, 3, gl.FLOAT, 20, 0)
    input(gl, 4, 2, gl.FLOAT, 20, 12)
    gpuBuffer(gl, new Uint16Array(geometry, 8 + n * 20, k), gl.ELEMENT_ARRAY_BUFFER)
  }
  gl.bindVertexArray(null)
  return { array, count }
}
function crowns(gl, models) {
  return models.map((model) =>
    model.map((vertices) => {
      const array = gl.createVertexArray()
      gl.bindVertexArray(array)
      gpuBuffer(gl, vertices)
      input(gl, 0, 4, gl.SHORT, 16, 0, 1)
      input(gl, 1, 4, gl.SHORT, 16, 8, 1)
      gl.bindVertexArray(null)
      return { array, count: vertices.length / 8 }
    })
  )
}
function straitArray(gl, mesh) {
  const array = gl.createVertexArray()
  gl.bindVertexArray(array)
  gpuBuffer(gl, mesh.target)
  input(gl, 0, 4, gl.SHORT, 16, 0)
  if (mesh.trees) {
    input(gl, 1, 4, gl.SHORT, 16, 8)
    gpuBuffer(gl, mesh.trees)
    input(gl, 3, 4, gl.SHORT, 16, 0, 1)
    input(gl, 4, 4, gl.SHORT, 16, 8, 1)
  } else {
    input(gl, 1, 4, gl.BYTE, 16, 8)
    input(gl, 2, 4, gl.UNSIGNED_BYTE, 16, 12)
  }
  gpuBuffer(gl, mesh.sequence, gl.ELEMENT_ARRAY_BUFFER)
  gl.bindVertexArray(null)
  return { array, count: mesh.sequence.length, instances: mesh.trees ? mesh.trees.length / 8 : 1 }
}

function modelArray(gl, mesh, ao, spread) {
  const array = gl.createVertexArray()
  gl.bindVertexArray(array)
  gpuBuffer(gl, mesh.target)
  input(gl, 0, 4, gl.SHORT, 24, 0)
  input(gl, 1, 4, gl.BYTE, 24, 8)
  input(gl, 2, 2, gl.SHORT, 24, 12)
  input(gl, 3, 4, gl.BYTE, 24, 16)
  input(gl, 4, 4, gl.BYTE, 24, 20)
  gpuBuffer(gl, ao)
  input(gl, 5, 2, gl.UNSIGNED_BYTE, 2, 0)
  if (spread) {
    gpuBuffer(gl, spread)
    input(gl, 6, 3, gl.SHORT, 10, 0)
    input(gl, 7, 4, gl.BYTE, 10, 6)
  }
  gpuBuffer(gl, mesh.sequence, gl.ELEMENT_ARRAY_BUFFER)
  gl.bindVertexArray(null)
  return { array, count: mesh.sequence.length }
}
function texture(gl, unit, image) {
  const data = gl.createTexture()
  gl.activeTexture(gl.TEXTURE0 + unit)
  gl.bindTexture(gl.TEXTURE_2D, data)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
  for (const axis of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T])
    gl.texParameteri(gl.TEXTURE_2D, axis, unit === 4 || unit === 7 ? gl.REPEAT : gl.CLAMP_TO_EDGE)
  if (image) {
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, image)
    gl.generateMipmap(gl.TEXTURE_2D)
  }
  return data
}
function atmos(gl, field) {
  const volume = gl.createTexture()
  gl.activeTexture(gl.TEXTURE5)
  gl.bindTexture(gl.TEXTURE_3D, volume)
  gl.texImage3D(gl.TEXTURE_3D, 0, gl.RG8, 96, 96, 96, 0, gl.RG, gl.UNSIGNED_BYTE, field)
  gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MAX_LEVEL, 5)
  gl.generateMipmap(gl.TEXTURE_3D)
  gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR)
  gl.texParameteri(gl.TEXTURE_3D, gl.TEXTURE_MAG_FILTER, gl.LINEAR)
}

function highRenderer(gl, ranges, plates, drawFalls) {
  const summit = pipeline(gl, 'divide.vert', 'divide.frag')
  const deck = pipeline(gl, 'screen.vert', 'stratus.frag')
  const peaks = straitArray(gl, ranges)
  let terrain = null,
    shelf = null
  function bind(slot, image) {
    gl.activeTexture(gl.TEXTURE0 + slot)
    gl.bindTexture(gl.TEXTURE_2D, image)
  }
  function target(slot, w, h, solid) {
    const frame = gl.createFramebuffer()
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame)
    const image = texture(gl, slot)
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, image, 0)
    const depth = solid ? gl.createRenderbuffer() : null
    if (depth) {
      gl.bindRenderbuffer(gl.RENDERBUFFER, depth)
      gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h)
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth)
      gl.bindRenderbuffer(gl.RENDERBUFFER, null)
    }
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
      throw Error('Unable to draw inland ranges')
    return {
      w,
      h,
      frame,
      image,
      close() {
        if (depth) gl.deleteRenderbuffer(depth)
        gl.deleteTexture(image)
        gl.deleteFramebuffer(frame)
      },
    }
  }
  return (common) => {
    const [w, h] = common.uBuffer
    const active = common.uSummit[3] > 0 || common.uFalls[3] > 0
    if (terrain && (!active || w !== terrain.w || h !== terrain.h)) {
      terrain.close()
      shelf.close()
      terrain = shelf = null
      bind(13, plates.fronds)
      bind(14, plates.skerries)
    }
    if (!active) return
    if (!terrain) {
      const stride = Math.max(1, Math.round(h / 768))
      terrain = target(13, w, h, true)
      shelf = target(14, Math.ceil(w / stride), Math.ceil(h / stride), false)
    }
    bind(8, plates.relief)
    gl.bindFramebuffer(gl.FRAMEBUFFER, terrain.frame)
    gl.viewport(0, 0, w, h)
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)
    gl.enable(gl.DEPTH_TEST)
    if (common.uFalls[3] > 0) {
      bind(13, plates.fronds)
      drawFalls(common)
      gl.disable(gl.DEPTH_TEST)
      gl.bindFramebuffer(gl.FRAMEBUFFER, null)
      bind(13, terrain.image)
      return
    }
    bind(13, terrain.image)
    summit.select({ ...common, uPixels: common.uBuffer })
    gl.bindVertexArray(peaks.array)
    gl.drawElements(gl.TRIANGLES, peaks.count, gl.UNSIGNED_INT, 0)
    gl.bindVertexArray(null)
    gl.disable(gl.DEPTH_TEST)
    gl.bindFramebuffer(gl.FRAMEBUFFER, shelf.frame)
    gl.viewport(0, 0, shelf.w, shelf.h)
    deck.select({ ...common, uPixels: [shelf.w, shelf.h] })
    gl.drawArrays(gl.TRIANGLES, 0, 3)
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
  }
}

function artist(gl, data, limit) {
  const sizes = [0, 0]
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE)
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1)
  const land = pipeline(gl, 'screen.vert', 'coast.frag')
  const nimbus = pipeline(gl, 'screen.vert', 'nimbus.frag')
  const crowd = pipeline(gl, 'birds.vert', 'birds.frag')
  const shadow = pipeline(gl, 'birds.vert', 'penumbra.frag', '#define PENUMBRA')
  const small = pipeline(gl, 'birds.vert', 'scouts.frag', '#define SMALL_GROUP')
  const canopy = pipeline(gl, 'canopy.vert', 'canopy.frag')
  const trees = crowns(gl, data.spruce)
  const bank = pipeline(gl, 'narrows.vert', 'narrows.frag')
  const pines = pipeline(gl, 'narrows.vert', 'narrows.frag', '#define SPRUCE')
  const slate = straitArray(gl, data.cliffs)
  const stands = data.stands.map((model) => straitArray(gl, model))
  const cliff = straitArray(gl, data.cliff)
  const groves = data.groves.map((model) => straitArray(gl, model))
  const torrent = pipeline(gl, 'whitewater.vert', 'whitewater.frag')
  function drawFalls(common) {
    const [x, y, z] = common.uFalls
    const plate = {
      ...common,
      uStrait: [x, y, z - 5.3, 1],
      uView: common.uWorld,
      uPixels: common.uBuffer,
      uFilm: [0, 0, ...common.uBuffer],
    }
    narrowsPass(plate, 0, cliff, groves)
    torrent.select(plate)
    gl.enable(gl.BLEND)
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ZERO, gl.ONE)
    gl.depthMask(false)
    gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, 109500)
    gl.depthMask(true)
    gl.disable(gl.BLEND)
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
  }
  function narrowsPass(common, below, wall = slate, forest = stands) {
    const shot = { ...common, uBelow: below }
    bank.select(shot)
    gl.bindVertexArray(wall.array)
    gl.drawElements(gl.TRIANGLES, wall.count, gl.UNSIGNED_INT, 0)
    pines.select(shot)
    if (!common.uFalls[3]) gl.enable(gl.BLEND)
    for (const { array, count, instances } of forest) {
      gl.bindVertexArray(array)
      gl.drawElementsInstanced(gl.TRIANGLES, count, gl.UNSIGNED_SHORT, 0, instances)
    }
    gl.disable(gl.BLEND)
    gl.bindVertexArray(null)
  }
  const reefs = pipeline(gl, 'skerries.vert', 'skerries.frag')
  const rocks = gl.createVertexArray()
  gl.bindVertexArray(rocks)
  gpuBuffer(gl, data.tide, gl.ELEMENT_ARRAY_BUFFER)
  gl.bindVertexArray(null)
  function terrain(common, below) {
    reefs.select({ ...common, uBelow: below })
    gl.bindVertexArray(rocks)
    gl.drawElements(gl.TRIANGLES, data.tide.length, gl.UNSIGNED_INT, 0)
    gl.bindVertexArray(null)
  }
  const spray = pipeline(gl, 'spray.vert', 'spray.frag')
  const witness = pipeline(gl, 'witness.vert', 'witness.frag')
  const settled = pipeline(gl, 'roost.vert', 'witness.frag', '#define ROOST')
  const focus = pipeline(gl, 'screen.vert', 'focus.frag')
  const paths = pathCache(
    (values) => gpuBuffer(gl, values),
    (buffer) => gl.deleteBuffer(buffer)
  )
  function bindFlight(buffer) {
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer)
    input(gl, 7, 3, gl.FLOAT, 0, 0, 1)
  }
  const birds = gpuBuffer(gl, data.school)
  const flock = schoolArray(gl, birds)
  const scouts = schoolArray(gl, birds, data.scouts)
  const mesh = data.roster.map(({ geometry, ao }, i) =>
    modelArray(gl, geometry, ao, i === 3 ? data.unfold : null)
  )
  const frame = gl.createFramebuffer()
  const plates = {}
  data.images.forEach((image, i) => {
    const slot = [0, 1, 2, 3, 4, 7, 9, 10, 11, 13, 14, 8][i]
    plates[atlasNames[i]] = texture(gl, slot, image)
  })
  const highCountry = highRenderer(gl, data.ranges, plates, drawFalls)
  atmos(gl, data.weather)
  const gathered = texture(gl, 6)
  const sunView = gl.createFramebuffer()
  const penumbra = texture(gl, 15)
  gl.bindFramebuffer(gl.FRAMEBUFFER, sunView)
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 1024, 256, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
  gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, penumbra, 0)
  if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
    throw Error('Unable to draw light through the flock')
  gl.bindFramebuffer(gl.FRAMEBUFFER, null)
  const cloudFrame = gl.createFramebuffer()
  const clouds = texture(gl, 8)
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR)
  let cloudWidth = 0,
    cloudHeight = 0
  function weatherPass(plate) {
    const [left, bottom, , h] = plate.uFilm
    const stride = Math.max(2, Math.min(6, Math.round(h / 519)))
    const [w, height] = plate.uPixels.map((n) => Math.ceil(n / stride) + 4)
    const box = [left, bottom].map((x) => stride * (Math.floor(x / stride) - 1) - x)
    const frame = { ...plate, uBankView: [...box, stride, 0] }
    gl.bindFramebuffer(gl.FRAMEBUFFER, cloudFrame)
    gl.activeTexture(gl.TEXTURE8)
    gl.bindTexture(gl.TEXTURE_2D, clouds)
    if (w !== cloudWidth || height !== cloudHeight) {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, clouds, 0)
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
        throw Error('Unable to light clouds')
      cloudWidth = w
      cloudHeight = height
    }
    gl.viewport(0, 0, w, height)
    nimbus.select(frame)
    gl.drawArrays(gl.TRIANGLES, 0, 3)
    gl.bindFramebuffer(gl.FRAMEBUFFER, lens?.target ?? (plate.uBorder ? distant : null))
    if (lens) gl.clear(gl.DEPTH_BUFFER_BIT)
    return frame
  }
  const lookingGlass = gl.createFramebuffer()
  const shadows = texture(gl, 12)
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 1, 1, 0, gl.RED, gl.UNSIGNED_BYTE, null)
  let reflectionWidth = 1,
    reflectionHeight = 1,
    reflectionFormat = gl.R8,
    reflectionDepth = null
  function reflect(common, birds) {
    const shallow = common.uShallows[0] > 0
    const strait = common.uStrait[3] !== 0
    if (!birds.length && !shallow && !strait) return
    const format = shallow || strait ? gl.RGBA8 : gl.R8
    const [width, height] = common.uMirrorPixels.map((n) => Math.min(limit, n))
    gl.bindFramebuffer(gl.FRAMEBUFFER, lookingGlass)
    gl.activeTexture(gl.TEXTURE12)
    gl.bindTexture(gl.TEXTURE_2D, shadows)
    if (
      width !== reflectionWidth ||
      height !== reflectionHeight ||
      format !== reflectionFormat ||
      Boolean(reflectionDepth) !== strait
    ) {
      gl.texImage2D(
        gl.TEXTURE_2D,
        0,
        format,
        width,
        height,
        0,
        format === gl.RGBA8 ? gl.RGBA : gl.RED,
        gl.UNSIGNED_BYTE,
        null
      )
      if (strait) {
        reflectionDepth ??= gl.createRenderbuffer()
        gl.bindRenderbuffer(gl.RENDERBUFFER, reflectionDepth)
        gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, width, height)
        gl.bindRenderbuffer(gl.RENDERBUFFER, null)
      } else if (reflectionDepth) {
        gl.deleteRenderbuffer(reflectionDepth)
        reflectionDepth = null
      }
      gl.framebufferRenderbuffer(
        gl.FRAMEBUFFER,
        gl.DEPTH_ATTACHMENT,
        gl.RENDERBUFFER,
        reflectionDepth
      )
      reflectionFormat = format
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, shadows, 0)
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
        throw Error('Unable to project reflections')
      reflectionWidth = width
      reflectionHeight = height
    }
    gl.viewport(0, 0, width, height)
    if (strait) gl.enable(gl.DEPTH_TEST)
    gl.clear(gl.COLOR_BUFFER_BIT | (strait ? gl.DEPTH_BUFFER_BIT : 0))
    const mirror = {
      ...common,
      uPixels: [width, height],
      uView: common.uSkim,
      uWorld: common.uSkim,
      uFilm: [0, 0, width, height],
    }
    witness.select(mirror)
    gl.bindVertexArray(mesh[0].array)
    for (const crow of birds) {
      witness.apply(crow)
      gl.drawElements(gl.TRIANGLES, mesh[0].count, gl.UNSIGNED_INT, 0)
    }
    if (shallow) terrain(mirror, 1)
    if (strait) {
      narrowsPass(mirror, 1)
      gl.disable(gl.DEPTH_TEST)
    }
    gl.bindVertexArray(null)
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
    gl.generateMipmap(gl.TEXTURE_2D)
  }
  const distant = gl.createFramebuffer()
  const samples = Math.min(4, gl.getParameter(gl.SAMPLES))
  function depthLayer(w, h) {
    const target = gl.createFramebuffer()
    const surfaces = []
    gl.bindFramebuffer(gl.FRAMEBUFFER, target)
    for (const [point, format] of [
      [gl.COLOR_ATTACHMENT0, gl.RGBA8],
      [gl.DEPTH_ATTACHMENT, gl.DEPTH_COMPONENT24],
    ]) {
      const surface = gl.createRenderbuffer()
      gl.bindRenderbuffer(gl.RENDERBUFFER, surface)
      gl.renderbufferStorageMultisample(gl.RENDERBUFFER, samples, format, w, h)
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, point, gl.RENDERBUFFER, surface)
      gl.bindRenderbuffer(gl.RENDERBUFFER, null)
      surfaces.push(surface)
    }
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
      throw Error('Unable to draw the birds in depth')
    return {
      target,
      resolve(output) {
        gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, output)
        gl.blitFramebuffer(0, 0, w, h, 0, 0, w, h, gl.COLOR_BUFFER_BIT, gl.NEAREST)
      },
      release() {
        gl.deleteFramebuffer(target)
        for (const surface of surfaces) gl.deleteRenderbuffer(surface)
      },
    }
  }
  let wings = null
  let haze = null,
    lens = null,
    farWidth = 0,
    farHeight = 0
  function prepareLens(fw, fh, depth) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, distant)
    lens?.release()
    lens = null
    if (!fw) {
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, null, 0)
      gl.deleteTexture(haze)
      haze = null
    } else {
      haze ??= texture(gl, 8)
      gl.activeTexture(gl.TEXTURE8)
      gl.bindTexture(gl.TEXTURE_2D, haze)
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, fw, fh, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, haze, 0)
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
        throw Error('Lens view too large')
      if (depth) lens = depthLayer(fw, fh)
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null)
    farWidth = fw
    farHeight = fh
  }
  function backdrop(common) {
    if (!common.uFocus[0]) {
      if (haze) prepareLens(0, 0, false)
      return common
    }
    const plate = optics(common, limit)
    const [fw, fh] = plate.uPixels
    const separate = Boolean(common.uFocus[1])
    if (fw !== farWidth || fh !== farHeight || separate !== Boolean(lens))
      prepareLens(fw, fh, separate)
    return { ...common, ...plate }
  }
  gl.clearColor(0, 0, 0, 0)
  gl.clearDepth(1)
  gl.depthFunc(gl.LEQUAL)
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
  gl.disable(gl.DITHER)
  if (gl.getError() !== gl.NO_ERROR) throw Error('Unable to prepare the landscape')
  function drawCast(common, cast) {
    if (cast.length) {
      witness.select(common)
      gl.enable(gl.BLEND)
      for (const crow of cast.sort((a, b) => b.uCentre[1] - a.uCentre[1])) {
        if (crow.uPassing[1] === 0 || crow.uPassing[0] === 4) continue
        const model = mesh[Number(crow.quality)]
        gl.bindVertexArray(model.array)
        witness.apply(crow)
        if (crow.uPassing[1] < 0.997) {
          gl.colorMask(false, false, false, false)
          gl.drawElements(gl.TRIANGLES, model.count, gl.UNSIGNED_INT, 0)
          gl.colorMask(true, true, true, true)
        }
        gl.drawElements(gl.TRIANGLES, model.count, gl.UNSIGNED_INT, 0)
      }
      gl.disable(gl.BLEND)
    }
  }
  function paint(t, width, height) {
    options.limit = limit
    const shot = exposure(t, width, height, options)
    const keys = paths(shot.flocks)
    const common = shot.common
    const vigil = discover(t, shot, options)
    const cast = flight(data.tracks, shot)
    const [w, h] = common.uBuffer
    highCountry(common)
    gl.activeTexture(gl.TEXTURE6)
    gl.bindTexture(gl.TEXTURE_2D, gathered)
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame)
    const close = shot.flocks.some((band) => band.uFlockView?.[0])
    const resize = sizes[0] !== w || sizes[1] !== h
    if (wings && (!close || resize)) {
      wings.release()
      wings = null
    }
    if (resize) {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null)
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, gathered, 0)
      if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE)
        throw Error('Flock view too large')
      sizes[0] = w
      sizes[1] = h
    }
    if (close) {
      wings ??= depthLayer(w, h)
      gl.bindFramebuffer(gl.FRAMEBUFFER, wings.target)
    }
    gl.viewport(0, 0, w, h)
    gl.disable(gl.DEPTH_TEST)
    gl.clear(gl.COLOR_BUFFER_BIT | (close ? gl.DEPTH_BUFFER_BIT : 0))
    gl.enable(gl.BLEND)
    const sky = {
      ...common,
      uView: common.uWorld,
      uPixels: common.uBuffer,
      uFilm: [0, 0, ...common.uBuffer],
    }
    function drawBirds(background, shared) {
      small.select({ ...background, uFlockLayer: Number(shared) })
      gl.bindVertexArray(scouts.array)
      for (const band of shot.flocks) {
        const count = shared
          ? band.uFlockView?.[0]
          : band.number <= 500 || band.uFlow[3] >= 2
            ? band.number
            : 0
        if (!count) continue
        bindFlight(keys.get(band))
        small.apply(band)
        gl.drawElementsInstanced(gl.TRIANGLES, scouts.count, gl.UNSIGNED_SHORT, 0, count)
      }
    }
    for (const pass of [crowd, shadow]) {
      gl.bindVertexArray(flock.array)
      if (pass === shadow) {
        gl.activeTexture(gl.TEXTURE15)
        gl.bindTexture(gl.TEXTURE_2D, penumbra)
        gl.bindFramebuffer(gl.FRAMEBUFFER, sunView)
        gl.viewport(0, 0, 1024, 256)
        gl.clear(gl.COLOR_BUFFER_BIT)
        gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_COLOR)
      }
      pass.select(sky)
      for (const band of shot.flocks) {
        if (band.number <= 500 || band.uFlow[3] >= (pass === shadow ? 0.5 : 2)) continue
        if (pass === crowd && band.uFlockView?.[0] === band.number) continue
        bindFlight(keys.get(band))
        pass.apply(band)
        gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, band.number)
      }
      if (pass === crowd && wings) {
        gl.enable(gl.DEPTH_TEST)
        drawBirds(sky, true)
        gl.disable(gl.DEPTH_TEST)
        wings.resolve(frame)
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, null)
      gl.generateMipmap(gl.TEXTURE_2D)
    }
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA)
    gl.disable(gl.BLEND)
    gl.bindVertexArray(null)
    gl.clear(gl.DEPTH_BUFFER_BIT)
    const reflections = cast.filter((c) => c.uPassing[0] === 4)
    reflect(common, reflections)
    const plate = weatherPass(backdrop(common))
    gl.viewport(0, 0, ...plate.uPixels)
    land.select(
      reflections.length || common.uShallows[0] || common.uStrait[3]
        ? plate
        : { ...plate, uSkim: [0, 0, 0, 0] }
    )
    gl.drawArrays(gl.TRIANGLES, 0, 3)
    gl.enable(gl.DEPTH_TEST)
    gl.enable(gl.BLEND)
    drawBirds(plate, false)
    gl.disable(gl.BLEND)
    const bankFocus = common.uFocus[1] > 0
    if (bankFocus) {
      drawCast(
        plate,
        cast.filter((c) => c.uPassing[0] !== 0)
      )
      narrowsPass(plate, 0)
      lens.resolve(distant)
    }
    if (plate.uBorder) {
      gl.disable(gl.DEPTH_TEST)
      gl.bindFramebuffer(gl.FRAMEBUFFER, null)
      gl.activeTexture(gl.TEXTURE8)
      gl.bindTexture(gl.TEXTURE_2D, haze)
      gl.generateMipmap(gl.TEXTURE_2D)
      gl.viewport(0, 0, width, height)
      gl.bindVertexArray(null)
      focus.select({ ...common, uBorder: plate.uBorder })
      gl.drawArrays(gl.TRIANGLES, 0, 3)
      gl.enable(gl.DEPTH_TEST)
    }
    drawCast(common, bankFocus ? cast.filter((c) => c.uPassing[0] === 0) : cast)
    if (common.uBrush[1] && common.uBrush[0] < 0.52) {
      spray.select(common)
      gl.bindVertexArray(null)
      gl.enable(gl.BLEND)
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, 157)
      gl.disable(gl.BLEND)
    }
    if (vigil) {
      settled.select(common)
      settled.apply(vigil)
      for (let i = 2; i < 4; i++) {
        if (i === 3 && vigil.uDeparture[3] > 0.5) break
        gl.bindVertexArray(mesh[i].array)
        gl.drawElements(gl.TRIANGLES, mesh[i].count, gl.UNSIGNED_INT, 0)
      }
    }
    if (common.uShallows[0]) terrain(common, 0)
    if (common.uStrait[3] && !bankFocus) narrowsPass(common, 0)
    if (shot.trees.length) {
      canopy.select(common)
      gl.enable(gl.BLEND)
      for (let layer = 0; layer < 2; layer++) {
        gl.depthMask(layer === 0)
        for (const tree of shot.trees) {
          const part = trees[tree.type][layer]
          gl.bindVertexArray(part.array)
          canopy.apply(tree)
          gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, layer === 0 ? 12 : 10, part.count)
        }
      }
      gl.depthMask(true)
      gl.disable(gl.BLEND)
    }
    gl.disable(gl.DEPTH_TEST)
    gl.bindVertexArray(null)
  }
  return paint
}
function fit() {
  if (!gpu) return
  const bounds = stage.getBoundingClientRect()
  const max = gpu.getParameter(gpu.MAX_VIEWPORT_DIMS)
  const cap = Math.min(
    gpu.getParameter(gpu.MAX_TEXTURE_SIZE),
    gpu.getParameter(gpu.MAX_RENDERBUFFER_SIZE)
  )
  let w = Math.max(2, bounds.width),
    h = Math.max(2, bounds.height)
  if (options.wall) {
    const ratio = options.wall[2] / options.wall[3]
    w = Math.min(w, h * ratio)
    h = w / ratio
  }
  const scale = Math.min(
    devicePixelRatio * policy,
    cap / w,
    cap / h,
    max[0] / w,
    max[1] / h,
    Math.sqrt(26600000 / (w * h))
  )
  const width = Math.max(2, Math.round(w * scale))
  const height = Math.max(2, Math.round(h * scale))
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width
    canvas.height = height
    frameCount = 0
    slowFrames = 0
  }
  canvas.style.width = w + 'px'
  canvas.style.height = h + 'px'
  bbox = [gpu.drawingBufferWidth, gpu.drawingBufferHeight]
}
function stop() {
  if (waiting) cancelAnimationFrame(waiting)
  waiting = 0
}
function wake() {
  if (!waiting && !document.hidden && running) waiting = requestAnimationFrame(frame)
}
function fail(error) {
  running = false
  stop()
  poster.hidden = false
  message.hidden = false
  canvas.hidden = true
  console.error('The Fjord', error)
}
function frame(stamp) {
  waiting = 0
  if (!running || document.hidden) return
  try {
    const step = options.reduced ? 1000 / 30 : 1000 / 60
    if (!clock.paused && stamp + 1 < refresh) {
      wake()
      return
    }
    const next = Math.max(stamp, refresh)
    refresh = next + step
    if (refresh - stamp > step + 2) refresh = stamp + step
    if (!bbox) fit()
    program(clock.current(instant(stamp)), ...bbox)
    if (frameCount === 0) {
      const code = gpu.getError()
      if (code !== gpu.NO_ERROR) throw Error('Frame rejected ' + code)
      message.hidden = poster.hidden = true
      canvas.hidden = false
    }
    if (!fullSize && !options.wall && !clock.paused && frameCount >= 24) {
      if (stamp - lastFrame > Math.max(step * 2.6, 52)) slowFrames++
      else slowFrames = Math.max(0, slowFrames - 2)
      if (slowFrames > 49 && policy > 0.64) {
        policy = Math.max(0.64, policy * 0.83)
        bbox = null
      }
    }
    lastFrame = stamp
    frameCount++
    if (!clock.paused) wake()
  } catch (error) {
    fail(error)
  }
}
function ready() {
  refresh = 0
  lastFrame = 0
  bbox = null
  wake()
}
async function initialize() {
  const ticket = ++setup
  try {
    gpu = canvas.getContext('webgl2', {
      alpha: false,
      antialias: true,
      depth: true,
      stencil: false,
      premultipliedAlpha: false,
      preserveDrawingBuffer: false,
    })
    if (!gpu) throw Error('WebGL 2 is unavailable')
    const limit = Math.min(
      gpu.getParameter(gpu.MAX_TEXTURE_SIZE),
      gpu.getParameter(gpu.MAX_RENDERBUFFER_SIZE),
      ...gpu.getParameter(gpu.MAX_VIEWPORT_DIMS)
    )
    if (!cache) cache = await decode(limit)
    if (ticket !== setup || gpu.isContextLost()) return
    program = artist(gpu, cache, limit)
    tries = 0
    frameCount = 0
    running = true
    if (!clock) loadScene()
    ready()
  } catch (error) {
    if (ticket === setup) fail(error)
  }
}

async function expand() {
  if (document.fullscreenElement) await document.exitFullscreen()
  else if (stage.requestFullscreen) await stage.requestFullscreen()
}
function guide(show) {
  if (show) replay.setAttribute('href', '#' + clock.bookmark(instant()))
  help.hidden = !show
  stage.classList.toggle('reading', show)
}
function key(event) {
  if (event.repeat || event.metaKey || event.ctrlKey || event.altKey) return
  const k = event.key.toLowerCase()
  if (!clock) return
  if (k === '?' || k === 'h') guide(help.hidden)
  else if (k === 'escape' && !help.hidden) guide(false)
  else if (k === 'f') expand().catch(() => {})
  else if (k === ' ') clock.freeze(instant())
  else if (k === 'n') options.natural = !options.natural
  else if (k === 'c') options.locked = !options.locked
  else if (k === 'd') options.dim = !options.dim
  else if (k === 'm') clock.gentle(!options.reduced, instant())
  else if (k === '0') clock.select(null, instant())
  else if (cues[k]) clock.select(cues[k], instant())
  else return
  if (cues[k] || k === '0') guide(false)
  event.preventDefault()
  ready()
}
canvas.addEventListener('webglcontextlost', (event) => {
  event.preventDefault()
  running = false
  stop()
  poster.hidden = false
  canvas.hidden = true
  setup++
})
canvas.addEventListener('webglcontextrestored', () => {
  if (++tries < 4) initialize()
  else fail(Error('Graphics context did not recover'))
})
document.addEventListener('visibilitychange', () => {
  if (document.hidden) stop()
  else ready()
})
window.addEventListener('pagehide', stop)
window.addEventListener('pageshow', ready)
window.addEventListener('resize', ready)
window.addEventListener('hashchange', () => {
  loadScene()
  ready()
})
window.addEventListener('keydown', key)
reducedMotion.addEventListener('change', () => {
  if (clock) clock.gentle(reducedMotion.matches || parameters().has('gentle'), instant())
  ready()
})
stage.addEventListener('dblclick', () => expand().catch(() => {}))
replay.addEventListener('click', (event) => {
  if (location.hash === replay.hash && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
    event.preventDefault()
    loadScene()
    ready()
  }
})
help.addEventListener('click', () => guide(false))
initialize()
