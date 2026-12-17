'use strict'
const catalog = JSON.parse(document.getElementById('catalog').textContent)
const $ = (id) => document.getElementById(id)
const element = (tag, content) => {
  const el = document.createElement(tag)
  if (content != null) el.textContent = content
  return el
}
const button = (label, action) => {
  const b = element('button', label)
  b.addEventListener('click', action)
  return b
}
const prefs = window.matchMedia('(prefers-reduced-motion: reduce)')
const tabNames = ['film', 'plate', 'wall']
if (catalog.clock) tabNames.push('clock')
const names = {
  native: 'Native',
  godot: 'Godot',
  unreal: 'Unreal Engine',
  cycles: 'Blender Cycles',
  whole: 'Whole frame',
  tiled: 'Joined views',
  left: 'Left',
  middle: 'Centre',
  right: 'Right',
  top: 'Top',
  bottom: 'Bottom',
}
const clamp = (v, min, max) => Math.max(min, Math.min(max, v))
const active = (el, on) => el.setAttribute('aria-pressed', String(on))
function formatTime(t) {
  const ticks = Math.round(t * 100)
  const two = (n) => String(n).padStart(2, '0')
  return Math.floor(ticks / 6000) + ':' + two(Math.floor(ticks / 100) % 60) + '.' + two(ticks % 100)
}
const cap = (t, count) => clamp(Math.round(t * 60), 0, count - 1) / 60
const resolveTime = (item, t = 0) => Math.round((item.moment + item.at + t) * 100000) / 100000
const linkTo = (item, t, fixed, dim) => {
  const parts = item.cue ? [item.cue, 'seed=9801', 'moment=' + item.moment] : []
  parts.push('from=' + resolveTime(item, t))
  if (fixed) parts.push('locked')
  if (dim) parts.push('dim')
  if (item.windows) {
    const view = item.windows[state.engine]
    parts.push('wall=' + [...view, ...item.windows.native.slice(2)].join(','))
  }
  if (item.wall) parts.push('wall=' + item.wall.join(','))
  if (item.rects) parts.push('wall=0,0,' + [...item.size, ...item.size].join(','))
  return 'The%20Fjord.html#' + parts.join('&')
}
const state = {
  tab: 'film',
  index: { film: 0, plate: 0, wall: 0 },
  engine: 'native',
  renderer: 'native',
  reference: 'cycles',
  fixed: prefs.matches,
  position: 0,
  take: 0,
  second: 84,
  visit: 'first',
  speed: 1,
  dim: false,
  scale: 1,
  point: [0.5, 0.5],
  ready: false,
  seekSerial: 0,
  close: false,
}
const entry = () => catalog[state.tab][state.index[state.tab]]
const isFilm = () => state.tab === 'film'
const isWall = () => state.tab === 'wall'
const isClock = () => state.tab === 'clock'
const visit = (key = state.visit) => (key === 'first' ? catalog.clock : catalog.clock.returns[key])
const clockTime = () => visit().start + state.second
const videos = $('film')
const stage = $('stage')
const scope = $('scope')
const notify = (message) => {
  $('message').textContent = message
  $('message').hidden = !message
}
function options(items, value) {
  const select = $('engine')
  select.setAttribute('aria-label', entry().windows ? 'Panorama or individual display' : 'Renderer')
  select.replaceChildren()
  for (const [id, label] of items) {
    const opt = element('option', label)
    opt.value = id
    select.append(opt)
  }
  select.value = value
}
function line(range) {
  range.style.setProperty('--progress', (100 * range.value) / range.max + '%')
}
function resize() {
  const height = window.innerHeight
  const region = isFilm() && entry().windows?.[state.engine]
  const aspect = region ? region[2] / region[3] : 16 / 9
  document
    .querySelector('main')
    .style.setProperty('--spread', clamp((height - 254) * aspect, 910, 1760) + 'px')
  if (!isFilm() && !isClock()) positionImages()
}
for (const [name, path] of Object.entries(catalog.launchers || {})) {
  const option = element('option', name)
  option.value = path
  $('player').append(option)
}
for (const id of ['player', 'hold', 'fill']) $(id).onchange = liveCommand
function liveCommand() {
  if (!catalog.player) return
  const unavailable = isFilm() && (state.engine === 'cycles' || !videos.paused)
  $('native').hidden = unavailable
  if (unavailable) return
  const more = Boolean(catalog.launchers) && !isWall() && !(isFilm() && entry().windows)
  $('player').parentElement.hidden = !more
  $('launchNote').hidden = !more || $('player').value === './Watch'
  const parts = [more ? $('player').value : './Watch']
  if (isClock()) parts.push('--moment', clockTime())
  else {
    const item = entry()
    const at = Number((item.at + (isFilm() ? state.position : 0)).toFixed(8))
    if (item.cue) parts.push('--cue', item.cue)
    parts.push('--moment', item.moment, '--at', at)
    if (item.windows) parts.push('--span')
  }
  if ((isFilm() || isClock()) && state.fixed) parts.push('--locked')
  if (state.dim) parts.push('--dim')
  const panoramic = parts.includes('--span')
  $('fill').parentElement.hidden = panoramic
  if (!panoramic && $('fill').checked) parts.push('--fullscreen')
  if ($('hold').checked) parts.push('--paused')
  $('command').textContent = parts.join(' ')
  $('quietCommand').hidden = !isClock()
  if (isClock()) $('natural').textContent = [...parts, '--natural'].join(' ')
}
function syncShown() {
  liveCommand()
  const fixed = isFilm() && state.fixed && !$('locked').disabled
  if (!isClock())
    $('resume').href = linkTo(entry(), isFilm() ? state.position : 0, fixed, state.dim)
  const live = new URL('The%20Fjord.html', document.baseURI)
  const settings = [state.dim && 'dim', state.fixed && 'locked'].filter(Boolean)
  live.hash = settings.join('&')
  $('live').href = live
  live.hash = ['natural', ...settings].join('&')
  $('ordinary').href = live
  const opening = 'from=' + (isClock() ? visit().start : 4880)
  live.hash = [opening, ...settings].join('&')
  $('visit').href = live
  live.hash = [opening, 'natural', ...settings].join('&')
  $('plain').href = live
  if (isClock()) {
    const start = 'from=' + clockTime()
    live.hash = [start, ...settings].join('&')
    $('into').href = live
    live.hash = [start, 'natural', ...settings].join('&')
    $('without').href = live
  }
}
let currentHash = location.hash
function address() {
  const parts = [state.tab, isClock() ? state.second : entry().id]
  if (isClock() && state.visit !== 'first') parts.push(state.visit)
  if (state.tab === 'plate') parts.push($('engine').value)
  if (!isClock() && !isFilm()) {
    if (state.scale !== 1)
      parts.push(
        state.scale === 'pixel' ? 'pixels' : 'detail',
        ...state.point.map((v, i) => Math.round(v * entry().size[i])),
      )
    if ($('split').value !== '50') parts.push('wipe-' + $('split').value)
  }
  const paused = isFilm() && state.ready && videos.paused
  if (paused) {
    parts.push(Math.round(state.position * 60))
    if (state.engine !== 'native') parts.push(state.engine)
  }
  if ((isClock() || paused) && state.fixed) parts.push('shore')
  if (paused && state.close) parts.push('eyes')
  if (paused && state.take) parts.push('visit-' + (state.take + 1))
  if ((!isFilm() || paused) && state.dim) parts.push('dim')
  currentHash = '#' + parts.join('/')
  if (location.hash !== currentHash) location.replace(currentHash)
}
function brightness() {
  document.body.classList.toggle('dim', state.dim)
  active($('dim'), state.dim)
  syncShown()
  if (!isFilm() || (state.ready && videos.paused)) address()
}
function cueButtons() {
  const marks = $('marks')
  marks.replaceChildren()
  const item = entry()
  const moments = state.fixed && item.shoreMarks ? item.shoreMarks : item.marks
  for (const [label, at] of moments) {
    const t =
      item.centre && label === 'Centre'
        ? item.centre[Number(state.fixed)] / 60
        : cap(at - item.at, item.frames)
    const b = button(label, () => seek(t))
    b.prepend(element('time', formatTime(t)))
    marks.append(b)
  }
}
function inspectGap(engine, sample) {
  const [index, ms] = sample
  if (!state.fixed && state.engine === engine) seek(index / 60)
  else {
    videos.pause()
    state.position = index / 60
    state.fixed = false
    state.engine = engine
    loadFilm(false, true)
  }
  const note =
    names[engine] +
    ' · ' +
    formatTime(state.position) +
    ' · ' +
    ms.toFixed(2) +
    ' ms between pictures'
  $('gap').textContent = note
  if (stage.getBoundingClientRect().top < 0) window.scrollTo(0, 0)
}
function showPacing(bookmark) {
  const item = isFilm() && entry()
  const select = $('take')
  select.replaceChildren()
  select.parentElement.hidden = !item.repeats
  $('pacing').hidden = !item.pacing
  state.take = 0
  if (item.repeats) {
    const durations = [item.measured, ...item.repeats.map((r) => r.seconds)]
    for (const [i, seconds] of durations.entries()) {
      const time = seconds % 60 ? seconds + ' s' : seconds / 60 + ' min'
      const option = element('option', 'Visit ' + (i + 1) + ' · ' + time)
      option.value = String(i)
      select.append(option)
      if (bookmark?.includes('visit-' + (i + 1))) state.take = i
    }
    select.value = String(state.take)
  }
  drawPacing(item)
}
$('take').onchange = () => {
  state.take = $('take').selectedIndex
  drawPacing(entry())
  if (videos.paused) address()
}
function drawPacing(item) {
  const data = state.take ? item.repeats[state.take - 1].pacing : item.pacing
  const lanes = $('lanes')
  lanes.replaceChildren()
  $('gap').textContent = ''
  if (!data) return
  const ceiling = Math.max(
    30,
    ...Object.values(data).flatMap((r) => r.bars.map((p) => p?.[1] || 0)),
  )
  const limit = 1250 / 60
  lanes.style.setProperty('--limit', (100 * limit) / ceiling + '%')
  for (const [engine, sample] of Object.entries(data)) {
    const row = element('div')
    const title = element('div', names[engine])
    title.append(element('small', 'p99 ' + sample.p99.toFixed(2) + ' ms'))
    const highest = sample.bars.filter(Boolean).reduce((a, b) => (a[1] >= b[1] ? a : b))
    const jump = button('Peak ' + highest[1].toFixed(2) + ' ms ↗', () =>
      inspectGap(engine, highest),
    )
    jump.setAttribute(
      'aria-label',
      'Show ' + names[engine] + ' peak at ' + formatTime(highest[0] / 60),
    )
    jump.append(element('small', sample.over + ' over · ' + sample.intervals + ' gaps'))
    const ribbon = element('div')
    ribbon.className = 'ribbon'
    ribbon.setAttribute('role', 'group')
    ribbon.setAttribute('aria-label', names[engine] + ' frame times')
    const targets = []
    for (const bar of sample.bars) {
      if (!bar) {
        ribbon.append(element('i'))
        continue
      }
      const [index, gap] = bar
      const item = button(null, () => inspectGap(engine, bar))
      item.title = names[engine] + ' · ' + formatTime(index / 60) + ' · ' + gap.toFixed(2) + ' ms'
      item.setAttribute('aria-label', item.title)
      item.style.setProperty('--height', (100 * gap) / ceiling + '%')
      item.classList.toggle('late', gap > limit)
      item.tabIndex = bar === highest ? 0 : -1
      const spot = targets.length
      targets.push(item)
      item.onpointerenter = () => {
        $('gap').textContent = item.title
      }
      item.onfocus = () => {
        $('gap').textContent = item.title
        for (const target of targets) target.tabIndex = item === target ? 0 : -1
      }
      item.onkeydown = (e) => {
        const move = { ArrowLeft: -1, ArrowRight: 1, Home: -targets.length, End: targets.length }[
          e.key
        ]
        if (!move) return
        e.preventDefault()
        e.stopPropagation()
        targets[clamp(spot + move, 0, targets.length - 1)].focus()
      }
      ribbon.append(item)
    }
    if (entry().frames % 15) ribbon.lastElementChild.style.flexGrow = (entry().frames % 15) / 15
    row.append(title, ribbon, jump)
    lanes.append(row)
  }
}
function transport() {
  const item = entry()
  if (!isFilm()) return
  $('timeline').value = Math.round(state.position * 60)
  $('timeline').setAttribute(
    'aria-valuetext',
    formatTime(state.position) + ' · frame ' + (1 + Math.round(state.position * 60)),
  )
  if (item.pacing)
    $('lanes').style.setProperty('--head', (6000 * state.position) / item.frames + '%')
  $('now').textContent = formatTime(state.position)
  line($('timeline'))
  syncShown()
}
function playIcon() {
  const paused = videos.paused
  $('playIcon').setAttribute('d', paused ? 'M6 3v18l15-9z' : 'M5 4h5v16H5zM14 4h5v16h-5z')
  $('play').setAttribute('aria-label', paused ? 'Play' : 'Pause')
}
function frame() {
  if (!isFilm() || !state.ready || videos.seeking) return
  state.position = clamp(Math.floor(videos.currentTime * 60 + 1e-6), 0, entry().frames - 1) / 60
  if (state.close && (videos.paused || !videos.requestVideoFrameCallback))
    updateDetail(state.position)
  transport()
  if (videos.paused) address()
}

let frameCallback
function cancelDetail() {
  if (frameCallback != null) videos.cancelVideoFrameCallback(frameCallback)
  frameCallback = null
}
function detailFrames() {
  if (!state.close || videos.paused || frameCallback != null || !videos.requestVideoFrameCallback)
    return
  frameCallback = videos.requestVideoFrameCallback((_, info) => {
    frameCallback = null
    if (!isFilm() || !state.close) return
    if (!videos.seeking) updateDetail(info.mediaTime)
    detailFrames()
  })
}
function updateDetail(time) {
  const turn = entry().turn
  let frame = Math.round(time * 60)
  if (!turn || frame < turn.begin || frame > turn.end) state.close = false
  $('eye').textContent = state.close ? 'Full frame' : 'Follow eyes'
  active($('eye'), state.close)
  if (!state.close) {
    videos.style.transform = ''
    cancelDetail()
    return
  }
  const xy = state.fixed ? turn.fixed : turn.moving
  const i = (frame - turn.begin) * 2
  const x = (-10 * xy[i]) / 3840,
    y = (-10 * xy[i + 1]) / 2160
  videos.style.transform = 'scale(' + 3840 / turn.width + ') translate(' + x + '%,' + y + '%)'
}
function followEyes() {
  if (!isFilm() || $('eye').hidden) return
  frame()
  const turn = entry().turn
  state.close = !state.close
  if (state.close) {
    const index = Math.round(state.position * 60)
    if (index < turn.begin || index > turn.end) seek(turn.peak / 60)
    detailFrames()
  }
  updateDetail(state.position)
  if (videos.paused) address()
}
function play() {
  const tag = state.seekSerial
  videos.playbackRate = state.speed
  videos.play().catch((error) => {
    if (tag !== state.seekSerial || error.name === 'AbortError') return
    notify('The film could not start here. Try Open film in your video player.')
    playIcon()
  })
}
function viewLabel(item, id) {
  if (item.windows && id === 'native')
    return 'Panorama · ' + (Object.keys(item.windows).length - 1) + ' screens'
  const rect = item.windows?.[id]
  const size =
    item.versions[id].moving.height === 2160 ? '4K' : rect ? rect.slice(2).join(' × ') : '1440p'
  return names[id] + ' · ' + size
}
function composeFilm(item) {
  const crop = item.windows?.[state.engine]
  const wide = Boolean(crop && state.engine === 'native')
  if (!crop) state.renderer = state.engine
  $('panelKeys').hidden = !crop
  $('spanHelp').hidden = !crop
  if (crop) {
    const n = Object.keys(item.windows).length - 1
    $('panelKeys').textContent =
      'Press 0 for the panorama. Press 1 through ' +
      n +
      ' for individual screens from ' +
      (item.layout === 'stacked' ? 'top to bottom.' : 'left to right.')
  }
  const screen = $('screen')
  const aspect = crop ? crop[2] / crop[3] : 16 / 9
  screen.style.setProperty('--aspect', aspect)
  screen.classList.toggle('panorama', wide)
  screen.classList.toggle('tall', aspect < 1)
  screen.style.aspectRatio = crop ? crop[2] + ' / ' + crop[3] : ''
  const cover = $('cover')
  const panel = crop && !wide
  Object.assign(cover.style, {
    objectFit: panel ? 'fill' : 'contain',
    width: panel ? (100 * item.windows.native[2]) / crop[2] + '%' : '',
    height: panel ? (100 * item.windows.native[3]) / crop[3] + '%' : '',
    left: panel ? (-100 * crop[0]) / crop[2] + '%' : '',
    top: panel ? (-100 * crop[1]) / crop[3] + '%' : '',
  })
  resize()
}
function loadFilm(running = false, open = false) {
  const item = entry()
  const tag = ++state.seekSerial
  notify('')
  state.ready = false
  cancelDetail()
  videos.pause()
  if (!item.versions[state.engine]) state.engine = 'native'
  const collection = item.versions[state.engine]
  const canLock = Boolean(collection.fixed)
  const fixed = canLock && state.fixed
  const version = fixed ? collection.fixed : collection.moving
  $('locked').disabled = !canLock
  $('locked').title = canLock ? 'Switch camera (C)' : 'The Blender reference has one camera'
  active($('locked'), fixed)
  cueButtons()
  const eyes = Boolean(item.turn && state.engine !== 'cycles')
  $('eye').hidden = !eyes
  if (!eyes) state.close = false
  updateDetail(state.position)
  options(
    Object.keys(item.versions).map((id) => [id, viewLabel(item, id)]),
    state.engine,
  )
  composeFilm(item)
  offerMatch(item, fixed)
  $('direct').href = version.src
  $('direct').title = item.title + ' · ' + viewLabel(item, state.engine)
  $('direct').textContent = 'Open film ↗'
  $('timeline').max = item.frames - 1
  $('end').textContent = formatTime(item.frames / 60)
  $('timeline').setAttribute('aria-label', item.title + ' film position')
  $('cover').src = catalog.art[item.thumb][1]
  $('cover').hidden = false
  $('description').textContent =
    state.engine === 'cycles'
      ? 'Blender reference. Same point in the shot, with independent flock movement, light and framing.'
      : fixed && item.id === 'watch'
        ? 'Stay on shore as the mist closes in. Watch for the cyan feather when the Witness banks across the inlet.'
        : item.caption
  const origin =
    item.layout === 'landscape-portrait'
      ? 'Native · 4K + portrait'
      : item.windows
        ? 'Native · ' + (Object.keys(item.windows).length - 1) + ' × 4K'
        : 'Film ' + String(state.index.film + 1).padStart(2, '0')
  $('ordinal').textContent = origin + '   /   60 fps   ·   SDR'
  state.position = cap(state.position, item.frames)
  transport()
  playIcon()
  videos.onerror = () => {
    if (tag === state.seekSerial && videos.getAttribute('src'))
      notify(
        'This browser could not decode the local film. Use Open film to watch the MP4 directly.',
      )
  }
  videos.onloadedmetadata = () => {
    if (tag !== state.seekSerial) return
    videos.playbackRate = state.speed
    if (Math.abs(videos.duration - item.frames / 60) > 0.04)
      notify('Unexpected film duration. Check the local viewing files.')
    if (state.position > 0) videos.currentTime = state.position + 0.00001
  }
  videos.onloadeddata = () => {
    if (tag !== state.seekSerial) return
    state.ready = true
    if (!videos.seeking) $('cover').hidden = true
    frame()
  }
  videos.preload = open ? 'auto' : 'none'
  videos.src = version.src
  videos.load()
  if (running && (canLock || !state.fixed)) play()
}
function switchCamera() {
  if (isClock()) {
    state.fixed = !state.fixed
    active($('locked'), state.fixed)
    setSecond(state.second)
    address()
    return
  }
  if (!isFilm() || $('locked').disabled) return
  frame()
  state.fixed = !state.fixed
  loadFilm(!videos.paused, true)
}
function toggle() {
  if (!isFilm()) return
  if (!videos.paused) {
    videos.pause()
    return
  }
  if (videos.ended || state.position >= (entry().frames - 1) / 60) {
    state.position = 0
    if (state.ready) videos.currentTime = 0
  }
  play()
}
function nudge(delta) {
  frame()
  seek(state.position + delta)
}
function seek(t) {
  if (!isFilm()) return
  videos.pause()
  state.position = cap(t, entry().frames)
  if (state.close) updateDetail(state.position)
  if (state.ready) {
    videos.currentTime = state.position + 0.00001
  } else {
    videos.preload = 'auto'
    if (videos.readyState >= 1) videos.currentTime = state.position + 0.00001
    else videos.load()
  }
  transport()
  if (!videos.seeking) address()
}
function wipe(value) {
  value = Math.round(clamp(value, 0, 100) * 10) / 10
  $('split').value = value
  scope.style.setProperty('--wipe', $('split').value + '%')
  $('divider').hidden = value <= 0 || value >= 100
  const side = value >= 100 || (value > 0 && !isWall()) ? 'left' : 'right'
  $('direct').href = $(side).src
  $('direct').title = $(side).alt
  line($('split'))
}
function compareAt(value) {
  wipe(value)
  address()
}
function restoreProof(mark) {
  const { size } = entry()
  state.scale = 1
  state.point = [0.5, 0.5]
  $('split').value = 50
  if (!mark) return
  state.dim = mark.includes('dim')
  const wipeAt = mark.find((s) => /^wipe-\d{1,3}(\.\d)?$/.test(s))
  if (wipeAt && Number(wipeAt.slice(5)) <= 100) $('split').value = Number(wipeAt.slice(5))
  if (mark[0] !== 'pixels' && (isWall() || mark[0] !== 'detail')) return
  if (!size.every((n, i) => /^\d+$/.test(mark[i + 1]) && Number(mark[i + 1]) <= n)) return
  state.scale = mark[0] === 'pixels' ? 'pixel' : 2.5
  state.point = size.map((n, i) => Number(mark[i + 1]) / n)
}
function positionImages() {
  const [w, h] = entry().size
  const { clientWidth: cw, clientHeight: ch } = scope
  if (!cw || !ch) return
  const fit = Math.min(cw / w, ch / h)
  const density = window.devicePixelRatio || 1
  const scale = state.scale === 'pixel' ? Math.max(fit, 1 / density) : fit * state.scale
  const spans = [w * scale, h * scale]
  const xy = spans.map((n, i) => {
    const outer = i === 0 ? cw : ch
    const offset =
      n <= outer ? (outer - n) / 2 : clamp(outer / 2 - state.point[i] * n, outer - n, 0)
    return state.scale === 'pixel' ? Math.round(offset * density) / density : offset
  })
  for (const name of ['left', 'right']) {
    const img = $(name)
    Object.assign(img.style, {
      width: spans[0] + 'px',
      height: spans[1] + 'px',
      left: xy[0] + 'px',
      top: xy[1] + 'px',
    })
  }
  scope.style.cursor = state.scale === 1 ? 'col-resize' : 'grab'
  return { spans, xy }
}

function zoomButtons() {
  const item = entry()
  const marks = $('marks')
  marks.replaceChildren()
  const choices = [['Fit', 1, [0.5, 0.5]]]
  if (isWall()) {
    item.seams.forEach((xy, i) => choices.push(['Join ' + (i + 1), 'pixel', xy]))
  } else {
    choices.push(['Detail', 2.5, item.focus], ['Actual pixels', 'pixel', item.focus])
  }
  for (const [label, scale, point] of choices) {
    const b = button(label, () => {
      state.scale = scale
      state.point = point
      positionImages()
      for (const peer of marks.children) active(peer, peer === b)
      address()
    })
    const centered = point.every((v, i) => Math.abs(v - state.point[i]) * item.size[i] <= 0.5)
    active(b, state.scale === scale && (!isWall() || centered))
    marks.append(b)
  }
  marks.append(button('Half & half', () => compareAt(50)))
}
function showProof(keep = false, bookmark = null) {
  const item = entry()
  const a = isWall() ? 'whole' : 'native'
  const opts = isWall() ? ['tiled'] : ['cycles', 'godot', 'unreal'].filter((k) => item.images[k])
  if (!opts.length) return
  const b = opts.includes(state.reference) ? state.reference : opts[0]
  options(
    opts.map((k) => [k, names[a] + ' / ' + names[k]]),
    b,
  )
  $('engine').parentElement.hidden = opts.length === 1
  $('aOnly').textContent = names[a]
  $('bOnly').textContent = names[b]
  offerMatch(item, false)
  const [w, h] = item.size
  const tag = ++state.seekSerial
  const show = async (id, key) => {
    const img = $(id)
    img.hidden = true
    img.alt = item.title + ' · ' + names[key]
    img.src = item.images[key]
    await img.decode()
    if (img.naturalWidth !== w || img.naturalHeight !== h) throw Error('dimensions')
  }
  if (!keep) {
    restoreProof(bookmark)
    scope.style.aspectRatio = Math.max(1.52, Math.min(w / h, 4.8)).toString()
    zoomButtons()
  }
  $('preview').src = catalog.art[item.thumb][1]
  $('preview').hidden = false
  $('divider').hidden = true
  $('direct').href = item.images[isWall() ? b : a]
  $('direct').textContent = 'Open PNG ↗'
  $('ordinal').textContent =
    w.toLocaleString('en-US') +
    ' × ' +
    h.toLocaleString('en-US') +
    '   /   ' +
    (isWall() ? item.views + ' views' : item.at.toFixed(2) + ' s')
  $('description').textContent = isWall()
    ? 'Drag to compare one canvas with the joined views. Largest difference at the edges of the views was ' +
      item.edge +
      ' / 255.'
    : b === 'cycles'
      ? 'Same shot time. Blender uses a separate flock, camera and lighting pass.'
      : 'Two Vulkan renders from the same flight, camera and light. Choose Detail and drag to inspect a feather.'
  Promise.all([show('left', a), show('right', b)])
    .then(() => {
      if (tag !== state.seekSerial) return
      positionImages()
      $('left').hidden = $('right').hidden = false
      $('preview').hidden = true
      wipe(Number($('split').value))
    })
    .catch(() => {
      if (tag === state.seekSerial)
        notify(
          'A full-size comparison image could not be opened. Check the files, or open the PNG separately.',
        )
    })
  brightness()
}
function timecode(t) {
  return Math.floor(t / 60) + ':' + String(t % 60).padStart(2, '0')
}
function setSecond(t) {
  const clock = catalog.clock
  const { columns, rows } = clock
  const { sheets } = visit()
  const path = state.visit === 'first' ? 'clock/' : 'clock/' + state.visit + '/'
  state.second = clamp(t, 0, clock.seconds - 1)
  const page = Math.floor(state.second / (columns * rows))
  const col = state.second % columns
  const row = Math.floor(state.second / columns) % rows
  $('second').value = state.second
  $('second').setAttribute('aria-valuetext', timecode(state.second))
  $('elapsed').textContent = timecode(state.second)
  line($('second'))
  notify('')
  for (const [id, list] of [
    ['directed', state.fixed ? sheets.shore : sheets.open],
    ['ordinarySky', state.fixed ? sheets.still : sheets.quiet],
  ]) {
    const strip = $(id)
    const src = path + list[page] + '.webp'
    if (strip.getAttribute('src') !== src) {
      strip.hidden = true
      strip.onload = () => (strip.hidden = false)
      strip.onerror = () => {
        if (isClock()) notify('Preview unavailable. The links still open the live flight.')
      }
      strip.src = src
    }
    Object.assign(strip.style, {
      width: columns * 100 + '%',
      height: rows * 100 + '%',
      top: -row * 100 + '%',
      left: -col * 100 + '%',
    })
  }
  for (const b of $('moments').children) active(b, Number(b.value) === state.second)
  offerFilm()
  syncShown()
}
function offerFilm() {
  const control = $('inFilm')
  const index = catalog.film.findIndex((f) => !f.cue && f.moment === visit().start)
  control.hidden = index < 0
  if (control.hidden) return
  const film = catalog.film[index]
  const tick = Math.round((state.second - film.at) * 60)
  const inside = tick >= 0 && tick < film.frames
  control.textContent = inside
    ? 'See this second in 4K ↗'
    : film.title + ' · 4K from ' + timecode(film.at) + ' ↗'
  control.onclick = () => {
    const mark = [inside ? tick : 0, state.renderer]
    if (state.fixed) mark.push('shore')
    if (state.dim) mark.push('dim')
    show('film', index, true, mark)
  }
}
function offerClock(item) {
  const control = $('toClock')
  control.hidden = true
  if (!catalog.clock || !isFilm() || item.cue) return
  const key = periods.find((period) => visit(period).start === item.moment)
  if (!key) return
  control.hidden = false
  control.onclick = () => {
    frame()
    state.visit = key
    state.second = Math.floor(item.at + state.position)
    show('clock', 0)
    $('second').focus()
  }
}
const visits = {
  first: {
    label: 'First visit',
    title: 'Moonlight to morning',
    marks: [
      [0, 'Night water'],
      [84, 'The Eclipse'],
      [660, 'On the ledge'],
      [842, 'Cloud tops'],
      [922, 'Great wings'],
      [1020, 'Over the pass'],
    ],
  },
  day: {
    label: 'A day later',
    title: 'Passage by moonlight',
    marks: [
      [0, 'Storm on the ridge'],
      [224, 'Above the clouds'],
      [411, 'A close pass'],
      [602, 'The Inversion'],
      [812, 'On the wing'],
      [989, 'The Passage'],
    ],
  },
  week: {
    label: 'A week later',
    title: 'Through the Narrows',
    marks: [
      [0, 'Pale water'],
      [188, 'A rising plume'],
      [465, 'The Narrows'],
      [777, 'The Inversion'],
      [907, 'On the ledge'],
      [1110, 'Through the trees'],
    ],
  },
}
const periods = ['first', ...Object.keys(catalog.clock?.returns || {})]
for (const key of periods) {
  const option = element('option', visits[key].label)
  option.value = key
  $('period').append(option)
}
$('period').onchange = (event) => {
  state.visit = event.target.value
  showClock()
}
function showClock(mark) {
  if (mark) {
    state.visit = periods.find((key) => mark.includes(key)) || 'first'
    state.second = Number(mark[0])
    state.fixed = prefs.matches || mark.includes('shore')
    state.dim = mark.includes('dim')
  }
  document.title = 'World clock · The Fjord'
  $('ordinal').textContent = 'Open flight   /   20 minutes'
  $('period').value = state.visit
  $('title').textContent = visits[state.visit].title
  $('locked').disabled = false
  $('locked').title = 'Switch camera (C)'
  active($('locked'), state.fixed)
  $('second').max = catalog.clock.seconds - 1
  $('moments').replaceChildren()
  for (const [at, name] of visits[state.visit].marks) {
    const b = button(name, () => {
      setSecond(at)
      address()
    })
    b.value = at
    b.prepend(element('time', timecode(at)))
    $('moments').append(b)
  }
  setSecond(state.second)
  brightness()
  resize()
}
$('clockTab').hidden = !catalog.clock
$('second').oninput = (e) => setSecond(Number(e.target.value))
$('second').onchange = address
function offerLens(item, fixed) {
  const lens = $('lens')
  const target = catalog.film.findIndex((f) => f.id === item.lens)
  lens.hidden = fixed || target < 0
  lens.onclick = null
  if (lens.hidden) return
  lens.textContent = 'Same frame · ' + catalog.film[target].title + ' ↗'
  lens.onclick = () => {
    frame()
    const mark = [Math.round(state.position * 60), state.engine]
    if (state.take) mark.push('visit-' + (state.take + 1))
    if (state.dim) mark.push('dim')
    show('film', target, true, mark)
  }
}
function offerMatch(item, fixed) {
  offerLens(item, fixed)
  const link = $('match')
  link.hidden = true
  link.onclick = null
  if (isWall() || fixed) return
  if (isFilm()) {
    const stills = catalog.plate.filter(
      (p) => (p.cue || p.id) === item.id && p.moment === item.moment && p.images[state.engine],
    )
    if (!stills.length) return
    link.textContent = 'Nearest 4K still ↗'
    link.onclick = () => {
      frame()
      const distance = (p) => Math.abs(p.at - item.at - state.position)
      const plate = stills.reduce((a, b) => (distance(b) < distance(a) ? b : a))
      const mark = []
      if (state.close)
        mark.push('pixels', ...plate.focus.map((v, i) => Math.round(v * plate.size[i])))
      if (state.engine !== 'native') state.reference = state.engine
      mark.push(state.engine === 'native' ? 'wipe-100' : 'wipe-0')
      if (state.dim) mark.push('dim')
      show('plate', catalog.plate.indexOf(plate), true, mark)
    }
  } else {
    const index = catalog.film.findIndex(
      (f) => f.id === (item.cue || item.id) && f.moment === item.moment,
    )
    if (index < 0) return
    const film = catalog.film[index]
    const tick = Math.round((item.at - film.at) * 60)
    if (tick < 0 || tick >= film.frames) return
    link.textContent = 'View in film ↗'
    link.onclick = () => {
      const renderer = $('split').value === '100' ? 'native' : $('engine').value
      const mark = [tick, renderer]
      if (state.dim) mark.push('dim')
      show('film', index, true, mark)
    }
  }
  link.hidden = false
}
function companion(item) {
  const target = catalog.film.findIndex((f) => {
    if (f.cue !== item.cue || f.moment !== item.moment) return false
    if (isWall()) return f.layout === item.id
    if (!isFilm()) return false
    if (item.windows) return f.id === item.cue
    return Boolean(f.windows && (item.id === item.cue || item.id === 'crossing'))
  })
  const control = $('panorama')
  control.hidden = target < 0
  if (control.hidden) return
  const shot = catalog.film[target]
  control.textContent = item.windows ? 'Return to ' + shot.title + ' ↗' : 'Watch the panorama ↗'
  control.onclick = () => {
    if (isFilm()) frame()
    const at = item.at + (isFilm() ? state.position : 0) - shot.at
    const index = Math.round(at * 60)
    const mark = [index >= 0 && index < shot.frames ? index : 0]
    if (item.windows) mark.push(state.renderer)
    if (isFilm() && state.fixed) mark.push('shore')
    if (state.dim) mark.push('dim')
    show('film', target, true, mark)
  }
}
function show(tab, index, focusShelf = false, bookmark = null) {
  state.ready = false
  videos.pause()
  state.seekSerial++
  state.close = false
  cancelDetail()
  videos.onerror = videos.onloadeddata = videos.onloadedmetadata = null
  videos.removeAttribute('src')
  videos.load()
  state.position = 0
  state.tab = tab
  state.index[tab] = index
  notify('')
  for (const name of tabNames) active($(name + 'Tab'), name === tab)
  showPacing(bookmark)
  $('journey').hidden = !isClock()
  $('panelKeys').hidden = true
  $('spanHelp').hidden = true
  $('locked').hidden = !isClock() && !isFilm()
  $('engine').parentElement.hidden = isClock()
  $('period').parentElement.hidden = !isClock() || periods.length < 2
  for (const target of [
    stage,
    $('shelf'),
    $('full'),
    document.querySelector('.details'),
    $('description').parentElement,
  ])
    target.hidden = isClock()
  if (isClock()) {
    showClock(bookmark)
    return
  }
  const item = entry()
  $('proof').hidden = isFilm()
  $('crossing').hidden = !isWall() || !catalog.film.some((f) => f.id === 'crossing')
  companion(item)
  offerClock(item)
  $('theatre').hidden = !isFilm()
  $('title').textContent = item.title
  $('resume').firstChild.nodeValue = isFilm() ? 'Continue live from here ' : 'Open live study '
  document.title = item.title + ' · The Fjord'
  if (isFilm()) {
    state.engine = item.windows ? 'native' : state.renderer
    if (bookmark) {
      const [frame, ...options] = bookmark
      state.position = Number(frame) / 60
      state.engine = Object.keys(item.versions).find((key) => options.includes(key)) || 'native'
      state.fixed = prefs.matches || options.includes('shore')
      state.close = options.includes('eyes')
      state.dim = options.includes('dim')
    }
    loadFilm(false, Boolean(bookmark))
    if (bookmark) brightness()
  } else showProof(false, bookmark)
  const shelf = $('shelf')
  shelf.replaceChildren()
  shelf.classList.toggle('films', isFilm())
  shelf.style.setProperty('--count', catalog[tab].length)
  for (const [i, s] of catalog[tab].entries()) {
    const b = button(s.title, () => show(tab, i, true))
    const img = element('img')
    img.src = catalog.art[s.thumb][0]
    img.alt = ''
    b.prepend(img)
    active(b, i === index)
    shelf.append(b)
    if (i === index && focusShelf) b.focus({ preventScroll: true })
  }
  if (!bookmark) address()
  if (focusShelf && $('title').getBoundingClientRect().top < 0) window.scrollTo(0, 0)
  resize()
}

function start() {
  const [tab, key, ...mark] = location.hash.slice(1).split('/')
  if (tab === 'clock' && catalog.clock) {
    const valid = /^\d+$/.test(key) && Number(key) < catalog.clock.seconds
    show('clock', 0, false, valid ? [key, ...mark] : null)
    return
  }
  const mode = tabNames.includes(tab) ? tab : 'film'
  const index = catalog[mode].findIndex((o) => o.id === key)
  if (mode === 'plate' && index >= 0 && mark[0]) state.reference = mark[0]
  if ((mode === 'plate' || mode === 'wall') && index >= 0) {
    show(mode, index, false, mode === 'plate' ? mark.slice(1) : mark)
    return
  }
  const valid =
    tab === 'film' &&
    index >= 0 &&
    /^\d+$/.test(mark[0]) &&
    Number(mark[0]) < catalog.film[index].frames
  show(mode, index < 0 ? 0 : index, false, valid ? mark : null)
}
let drag
scope.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return
  const box = scope.getBoundingClientRect()
  const percent = ((e.clientX - box.left) / box.width) * 100
  drag = {
    x: e.clientX,
    y: e.clientY,
    rect: box,
    id: e.pointerId,
    center: state.point,
    fit: positionImages(),
    slide: state.scale === 1 || Math.abs(percent - $('split').value) < 1.3,
  }
  scope.setPointerCapture(e.pointerId)
  if (drag.slide) wipe(percent)
})
scope.addEventListener('pointermove', (e) => {
  if (!drag || drag.id !== e.pointerId) return
  if (drag.slide) {
    wipe(((e.clientX - drag.rect.left) / drag.rect.width) * 100)
  } else {
    const delta = [e.clientX - drag.x, e.clientY - drag.y]
    state.point = drag.fit.spans.map((len, i) =>
      clamp(((i ? drag.rect.height : drag.rect.width) / 2 - drag.fit.xy[i] - delta[i]) / len, 0, 1),
    )
    positionImages()
  }
})
scope.addEventListener('lostpointercapture', () => {
  drag = null
  if (!isFilm() && !isClock()) address()
})
$('split').oninput = (e) => wipe(Number(e.target.value))
$('split').onchange = address
$('aOnly').onclick = () => compareAt(100)
$('bOnly').onclick = () => compareAt(0)
$('eye').onclick = followEyes
$('crossing').onclick = () =>
  show(
    'film',
    catalog.film.findIndex((f) => f.id === 'crossing'),
    true,
  )
$('play').onclick = toggle
$('screen').onclick = toggle
$('screen').onkeydown = (e) => {
  if (e.key === 'Enter') {
    e.preventDefault()
    toggle()
  }
}
$('previous').onclick = () => nudge(-1 / 60)
$('next').onclick = () => nudge(1 / 60)
$('timeline').oninput = (e) => seek(Number(e.target.value) / 60)
$('speed').onchange = (e) => {
  state.speed = Number(e.target.value)
  videos.playbackRate = state.speed
}
$('locked').onclick = switchCamera
$('dim').onclick = () => {
  state.dim = !state.dim
  brightness()
}
$('engine').onchange = (e) => {
  notify('')
  if (isFilm()) {
    frame()
    state.engine = e.target.value
    loadFilm(!videos.paused, true)
  } else {
    state.reference = e.target.value
    showProof(true)
  }
}
$('resume').onclick = () => {
  frame()
  videos.pause()
  syncShown()
}
for (const link of ['direct', 'live', 'ordinary', 'visit', 'plain'])
  $(link).onclick = () => videos.pause()
for (const name of tabNames) $(name + 'Tab').onclick = () => show(name, state.index[name])
videos.addEventListener('playing', () => {
  liveCommand()
  detailFrames()
  reveal()
})
videos.addEventListener('pause', () => {
  cancelDetail()
  reveal()
})
for (const event of ['play', 'pause', 'ended']) videos.addEventListener(event, playIcon)
for (const event of ['timeupdate', 'seeked', 'pause', 'ended'])
  videos.addEventListener(event, frame)
videos.addEventListener('seeked', () => {
  if (isFilm() && state.ready) $('cover').hidden = true
})
document.addEventListener('visibilitychange', () => {
  if (document.hidden) videos.pause()
})
let hideTimer
function full() {
  return Boolean(document.fullscreenElement) || stage.classList.contains('full')
}
function reveal() {
  clearTimeout(hideTimer)
  stage.classList.remove('clean')
  if (full())
    hideTimer = setTimeout(() => {
      if (!isFilm() || !videos.paused) stage.classList.add('clean')
    }, 1800)
}
async function toggleFull() {
  if (document.fullscreenElement) {
    await document.exitFullscreen()
  } else if (stage.classList.contains('full')) {
    stage.classList.remove('full')
  } else {
    try {
      await stage.requestFullscreen()
    } catch {
      stage.classList.add('full')
    }
  }
  resize()
  reveal()
}
$('full').onclick = toggleFull
stage.addEventListener('pointermove', reveal)
stage.addEventListener('pointerdown', reveal)
stage.addEventListener('dblclick', (e) => {
  if (e.target === $('screen')) toggleFull()
})
document.addEventListener('fullscreenchange', () => {
  resize()
  reveal()
})
document.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return
  const key = e.key.toLowerCase()
  if (key === 'escape' && stage.classList.contains('full')) {
    toggleFull()
    return
  }
  if (e.target.matches('select, input') || (key === ' ' && e.target.matches('button,a,summary')))
    return
  if (key === 'f' && !isClock()) toggleFull()
  else if (key === 'd') $('dim').click()
  else if (key === 'c') switchCamera()
  else if (key === 'z') followEyes()
  else if (isFilm()) {
    if (key === ' ') toggle()
    else if (entry().windows && /^[0-3]$/.test(key)) {
      const view = Object.keys(entry().windows)[Number(key)]
      if (!view || view === state.engine) return
      frame()
      state.engine = view
      loadFilm(!videos.paused, true)
    } else if (['.', ',', 'arrowright', 'arrowleft'].includes(key)) {
      nudge({ arrowright: 2, arrowleft: -2, '.': 1 / 60, ',': -1 / 60 }[key])
    } else return
  } else if (isClock()) {
    if (!['arrowleft', 'arrowright'].includes(key)) return
    setSecond(state.second + (key === 'arrowleft' ? -1 : 1))
    address()
  } else if (key.startsWith('arrow')) {
    const signs = { arrowright: [1, 0], arrowleft: [-1, 0], arrowdown: [0, 1], arrowup: [0, -1] }[
      key
    ]
    if (state.scale !== 1) {
      state.point = state.point.map((n, i) => clamp(n + signs[i] * 0.03, 0, 1))
      positionImages()
    } else wipe(Number($('split').value) + signs[0] * 5)
    address()
  } else return
  e.preventDefault()
  reveal()
})
window.addEventListener('resize', resize)
window.addEventListener('hashchange', () => {
  if (location.hash !== currentHash) start()
})
start()
