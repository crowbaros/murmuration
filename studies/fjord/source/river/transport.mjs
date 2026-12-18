import { hash } from './weather.mjs'
import { screening } from './currents.mjs'

const epoch = 1767225600
const cues = {
  1: 'encounter',
  2: 'gathering',
  3: 'falls',
  4: 'gaze',
  5: 'catchlight',
  6: 'answer',
  a: 'alongside',
  s: 'treeline',
  b: 'last',
  k: 'leviathan',
  o: 'awakening',
  j: 'cove',
  y: 'narrows',
  u: 'divide',
  x: 'crosswind',
  w: 'witness',
  r: 'roost',
  z: 'lookout',
  q: 'profile',
  l: 'landing',
  g: 'great',
  p: 'passage',
  e: 'eclipse',
  v: 'plume',
  t: 'still',
  i: 'inversion',
}
const light = {
  treeline: 1186,
  last: 1091,
  leviathan: 1096,
  awakening: 1083,
  gaze: 386529.55,
  catchlight: 386529.55,
  answer: 1810528,
  cove: 28940,
  narrows: 1040,
  divide: 990,
  crosswind: 1200,
  encounter: 691,
  gathering: 590,
  falls: 1080,
  eclipse: 7632,
  alongside: 1150,
  roost: 691,
  lookout: 387108,
  profile: 387108,
  landing: 1275,
}

function fits([x, y, w, h], width, height) {
  return x >= 0 && y >= 0 && w > 0 && h > 0 && x + w <= width && y + h <= height
}

function rectangle(params) {
  const wide = [3840, 2160]
  if (params.has('left')) return [0, 0, ...wide, 7680, 2160]
  if (params.has('right')) return [3840, 0, ...wide, 7680, 2160]
  if (params.has('third')) {
    const i = Number(params.get('third')) - 1
    if (Number.isInteger(i) && i >= 0 && i < 3) return [3840 * i, 0, ...wide, 11520, 2160]
  }
  if (!params.has('wall')) return undefined
  const layout = params.get('wall').split(',').map(Number)
  if (layout.length !== 6 || !layout.every(Number.isSafeInteger)) return undefined
  const [, , , , width, height] = layout
  if (width > 65536 || height > 65536 || !fits(layout, width, height)) return undefined
  return layout
}

function portraitArea(params, wall) {
  const value = params.get('portrait')
  if (!wall || !value || !/^\d+(,\d+){3}$/.test(value)) return
  const region = value.split(',').map(Number)
  if (fits(region, wall[4], wall[5])) return region
}

function transport(params, preference, stamp) {
  const wall = rectangle(params)
  const portrait = portraitArea(params, wall)
  const options = {
    wall,
    locked: params.has('locked'),
    dim: params.has('dim'),
    natural: params.has('natural'),
    reduced: params.has('gentle') || preference,
  }
  if (portrait) {
    const [x, y, w, h] = portrait
    options.portrait = [x / wall[4], y / wall[5], w / wall[4], h / wall[5]]
  }
  let selection = null
  let offset = 0,
    paused = false,
    frozen = 0
  const rate = () => (options.reduced ? 0.48 : 1)
  function current(time) {
    return paused ? frozen : (time - epoch) * rate() + offset
  }
  function select(name, time, seed, fromLink = false, moment) {
    if (!name) {
      paused = false
      offset = 0
      selection = null
      options.cue = null
      return
    }
    const origin = current(time)
    const base = moment ?? light[name] ?? origin
    const id =
      seed ??
      (name === 'encounter' || name === 'gathering' ? 9801 : hash(Math.floor(origin * 137), 21))
    paused = false
    offset = base - (time - epoch) * rate()
    selection = { name, base, id, begin: base }
    options.cue = screening(name, base, id)
    if (
      !fromLink &&
      ![
        'roost',
        'lookout',
        'profile',
        'landing',
        'witness',
        'alongside',
        'treeline',
        'last',
        'cove',
        'narrows',
        'divide',
        'crosswind',
        'gathering',
        'falls',
        'gaze',
        'catchlight',
        'answer',
      ].includes(name) &&
      !options.reduced
    )
      options.natural = false
  }
  function freeze(time) {
    if (paused) offset = frozen - (time - epoch) * rate()
    else frozen = current(time)
    paused = !paused
  }
  function gentle(reduced, time) {
    if (reduced === options.reduced) return
    const t = current(time)
    options.reduced = reduced
    offset = t - (time - epoch) * rate()
  }
  function seconds(key) {
    const str = params.get(key)
    if (!str || !/^-?\d+(\.\d+)?$/.test(str)) return
    const value = Number(str)
    if (Math.abs(value) < 1e11) return value
  }
  function bookmark(time) {
    const query = new URLSearchParams()
    const earlier = current(time) - 30 * rate()
    if (selection) {
      query.set(selection.name, '')
      query.set('seed', selection.id)
      query.set('moment', selection.base)
    }
    query.set('from', selection ? Math.max(selection.begin, earlier) : earlier)
    if (wall) query.set('wall', wall.join(','))
    if (portrait) query.set('portrait', portrait.join(','))
    for (const key of ['locked', 'natural', 'dim']) if (options[key]) query.set(key, '')
    if (options.reduced) query.set('gentle', '')
    if (params.has('native')) query.set('native', '')
    return query
      .toString()
      .replace(/=(?=&|$)/g, '')
      .replaceAll('%2C', ',')
  }
  const name = Object.values(cues).find((k) => params.has(k))
  const shared = Number(params.get('sync'))
  const hasEpoch = Number.isFinite(shared) && shared > 0 && shared < 1e11
  const seed = Number(params.get('seed'))
  const validSeed = params.has('seed') && Number.isSafeInteger(seed)
  const baseTime = hasEpoch ? shared : stamp
  if (name) select(name, baseTime, validSeed ? seed : 9801, true, seconds('moment'))
  const from = seconds('from')
  if (from !== undefined) {
    offset = from - (baseTime - epoch) * rate()
    if (selection) selection.begin = Math.min(selection.base, from)
  }
  return {
    options,
    current,
    bookmark,
    select,
    freeze,
    gentle,
    get paused() {
      return paused
    },
  }
}

export { epoch, cues, rectangle, transport }
