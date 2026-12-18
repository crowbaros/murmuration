'use strict'
const marks = __MARKS__
const crops = __CROPS__
let follow = false
const tracks = ['moving', 'fixed', 'detail']
const pairs = __PAIRS__
const flight = __FLIGHT__
const names = { unreal: 'Unreal', cycles: 'Cycles', native: 'Native', godot: 'Godot' }
const releases = {
  unreal: 'Unreal 5.9',
  cycles: 'Blender Cycles',
  native: 'Native Vulkan',
  godot: 'Godot 4.8',
}
let duet, modes
const titles = {
  moving: 'The camera crosses the rock and settles at eye level.',
  fixed: 'Keep an eye on the wing against the distant shore.',
  detail: 'Follow the reflection across the eye as the head turns.',
}
const captions = {
  99: 'A shift in the wind. The bill lifts a little.',
  190: 'The third eyelid sweeps across the cornea.',
  339: 'The head turns into the light. The brow stays low.',
  559: 'The shoulder rises before the wing settles.',
  700: 'The bill returns to the line of the far shore.',
}
const get = (id) => document.getElementById(id)
const canvas = get('screen')
const ctx = canvas.getContext('2d', { alpha: false })
const slide = get('slide')
const range = get('position')
const live = get('live')
const overview = get('note').textContent
const limit = (n) => Math.min(719, Math.max(0, Math.round(n)))
const pad = (n) => String(n).padStart(3, '0')
const second = (n) => (n / 60).toFixed(2)
const on = (b, t) => b.setAttribute('aria-pressed', String(t))
let track,
  mode,
  player,
  ready = false,
  playing = false,
  frame = 0,
  rate = 1,
  held = null,
  version = 0,
  lastKey = ''
function status(text = '') {
  get('status').hidden = !text
  get('status').textContent = text
}
function note() {
  lastKey = '#' + [track, frame, mode].join('/') + (duet === 'both' ? '' : '/' + duet)
  if (location.hash !== lastKey) location.replace(lastKey)
}
function output(n) {
  const before = frame
  frame = limit(n)
  range.value = frame
  range.setAttribute('aria-valuetext', second(frame) + ' seconds, frame ' + frame)
  get('time').textContent = second(frame) + ' s · ' + pad(frame)
  if (flight) {
    const { cue, moment, seed, rate, locked } = flight[track]
    const from = moment + frame / rate
    live.href = `The%20Fjord.html#${cue}&seed=${seed}&moment=${moment}&from=${from}${locked ? '&locked' : ''}`
    live.hidden = false
  }
  get('play').textContent = playing ? 'Pause' : frame === 719 ? 'Replay' : 'Play'
  if (before !== frame || !playing) {
    get('caption').textContent = playing ? titles[track] : captions[frame] || titles[track]
    get('marks')
      .querySelectorAll('button')
      .forEach((b) => on(b, !playing && +b.dataset.frame === frame))
  }
}
function draw() {
  if (!held && (!player || !ready || player.readyState < 2)) return
  const w = held ? 3840 : 2400,
    h = (w * 5) / 12
  if (canvas.width !== w) {
    canvas.width = w
    canvas.height = h
  }
  const cut =
    mode === modes[0] ? w : mode === modes[2] ? 0 : Math.round((w * Number(slide.value)) / 100)
  const [x, y, s] = follow ? crops[track][frame] : [0, 0, 1]
  if (cut) ctx.drawImage(held ? held[0] : player, x * w, y * h, cut * s, h * s, 0, 0, cut, h)
  if (cut < w)
    ctx.drawImage(
      held ? held[1] : player,
      x * w + cut * s,
      (held ? 0 : h) + y * h,
      (w - cut) * s,
      h * s,
      cut,
      0,
      w - cut,
      h,
    )
}
function divide() {
  get('mat').style.setProperty('--cut', slide.value + '%')
  slide.setAttribute('aria-valuetext', slide.value + '% ' + names[modes[0]])
  slide.hidden = mode !== 'split'
  get('bar').hidden = slide.hidden || ['0', '100'].includes(slide.value)
  draw()
}
function choose(value) {
  mode = value
  document.querySelectorAll('[data-mode]').forEach((b) => on(b, b.dataset.mode === mode))
  divide()
  note()
}
function release() {
  version++
  get('held').hidden = true
  held = null
}
function originals(n) {
  if (!(n in marks)) return
  const ticket = version
  const pair = pairs[duet].map((renderer) => {
    const image = new Image()
    image.src = 'stills/' + renderer + '-' + track + '-' + n + '.png'
    return image
  })
  Promise.all(pair.map((image) => image.decode()))
    .then(() => {
      if (ticket !== version) return
      held = pair
      get('stillU').href = pair[0].src
      get('stillB').href = pair[1].src
      get('held').hidden = false
      draw()
    })
    .catch(() => {
      if (ticket === version)
        status('The original PNGs could not be opened. The film is still available.')
    })
}
function hold(n, record = true) {
  playing = false
  player.pause()
  release()
  output(n)
  if (ready) player.currentTime = (frame + 0.25) / 60
  originals(frame)
  if (record) note()
}
function start() {
  release()
  if (frame === 719) {
    frame = 0
    if (ready) player.currentTime = 0
  }
  playing = true
  get('caption').textContent = titles[track]
  get('marks')
    .querySelectorAll('button')
    .forEach((b) => on(b, false))
  output(frame)
  if (ready) {
    const ticket = version
    player.play().catch(() => {
      if (ticket !== version) return
      hold(frame)
      status('Playback paused. Try Play again or open a film below.')
    })
  }
}
function toggle() {
  if (playing) hold(frame)
  else start()
}
function swap(key, n = frame, resume = playing) {
  release()
  const old = player
  ready = false
  playing = false
  track = key
  document.querySelectorAll('[data-track]').forEach((b) => on(b, b.dataset.track === track))
  for (const b of get('marks').querySelectorAll('button')) {
    b.querySelector('img').src = 'stills/' + track + '-' + b.dataset.frame + '.webp'
  }
  for (const [link, renderer] of [
    ['linkU', modes[0]],
    ['linkB', modes[2]],
  ]) {
    get(link).href = 'films/' + renderer + '-' + key + '.mp4'
  }
  const movie = document.createElement('video')
  player = movie
  if (old) {
    old.pause()
    old.removeAttribute('src')
    old.load()
  }
  movie.muted = true
  movie.playsInline = true
  movie.preload = 'auto'
  movie.playbackRate = rate
  movie.onloadedmetadata = () => {
    if (movie !== player) return
    if (
      movie.videoWidth !== 2400 ||
      movie.videoHeight !== 2000 ||
      Math.abs(movie.duration - 12) > 0.001
    ) {
      status('Check the paired movie for this camera.')
      return
    }
    ready = true
    movie.currentTime = (frame + 0.25) / 60
    status()
    if (playing) start()
  }
  movie.onseeked = () => {
    if (movie === player && !playing) draw()
  }
  movie.onloadeddata = () => {
    if (movie === player && !movie.seeking) draw()
  }
  movie.onended = () => {
    if (movie === player) hold(719)
  }
  movie.onerror = () => {
    if (movie !== player) return
    ready = false
    playing = false
    output(frame)
    status(
      'The comparison film could not play here. Open either original film below or select a still.',
    )
  }
  const tick = (t, metadata) => {
    if (movie !== player) return
    if (playing && ready && !movie.seeking) {
      output(metadata ? Math.round(metadata.mediaTime * 60) : Math.floor(movie.currentTime * 60))
      draw()
    }
    if (movie.requestVideoFrameCallback) movie.requestVideoFrameCallback(tick)
  }
  if (movie.requestVideoFrameCallback) movie.requestVideoFrameCallback(tick)
  else
    movie.onplay = () => {
      const animate = () => {
        if (movie !== player || !playing) return
        tick()
        requestAnimationFrame(animate)
      }
      requestAnimationFrame(animate)
    }
  movie.src = 'films/' + duet + '-' + key + '.mp4'
  movie.load()
  hold(n)
  if (resume) start()
}
function full() {
  const task = document.fullscreenElement
    ? document.exitFullscreen?.()
    : get('picture').requestFullscreen?.()
  if (!task) status('Full screen is unavailable here.')
  else task.catch(() => status('Full screen is unavailable here.'))
}
function setPair(value) {
  duet = Object.hasOwn(pairs, value) ? value : 'both'
  get('pair').value = duet
  const [left, right] = pairs[duet]
  modes = [left, 'split', right]
  for (const [button, link, original, renderer] of [
    ['first', 'linkU', 'stillU', left],
    ['second', 'linkB', 'stillB', right],
  ]) {
    get(button).dataset.mode = renderer
    get(button).textContent = get(original).textContent = names[renderer]
    get(link).textContent = releases[renderer]
  }
  slide.setAttribute(
    'aria-label',
    'Show ' + names[left] + ' on the left and ' + names[right] + ' on the right',
  )
}
function restore() {
  const [camera, at, render, chosenPair] = location.hash.slice(1).split('/')
  setPair(chosenPair)
  mode = modes.includes(render) ? render : modes[0]
  const n = /^[0-9]{1,3}$/.test(at || '') ? limit(Number(at)) : 0
  swap(tracks.includes(camera) ? camera : 'detail', n, false)
  choose(mode)
}
for (const [key, sides] of Object.entries(pairs)) {
  const option = document.createElement('option')
  option.value = key
  option.textContent = sides.map((renderer) => names[renderer]).join('  /  ')
  get('pair').append(option)
}
get('pair').hidden = Object.keys(pairs).length === 1
get('pair').onchange = () => {
  const before = modes.indexOf(mode)
  setPair(get('pair').value)
  if (!modes.includes(mode)) mode = modes[before]
  swap(track)
  choose(mode)
}
for (const [n, title] of Object.entries(marks)) {
  const b = document.createElement('button')
  b.dataset.frame = n
  const image = document.createElement('img')
  image.alt = ''
  const row = document.createElement('span')
  row.textContent = title
  const stamp = document.createElement('time')
  stamp.textContent = second(n) + ' s'
  row.append(stamp)
  b.append(image, row)
  b.onclick = () => hold(+n)
  get('marks').append(b)
}
document.querySelectorAll('[data-track]').forEach((b) => (b.onclick = () => swap(b.dataset.track)))
document.querySelectorAll('[data-mode]').forEach((b) => (b.onclick = () => choose(b.dataset.mode)))
slide.oninput = divide
range.oninput = () => hold(+range.value, false)
range.onchange = note
get('play').onclick = toggle
live.onclick = () => hold(frame)
get('back').onclick = () => hold(frame - 1)
get('next').onclick = () => hold(frame + 1)
get('full').onclick = full
get('follow').onclick = () => {
  follow = !follow
  on(get('follow'), follow)
  get('note').textContent = follow
    ? 'A crop follows the eye. Turn off Follow eye to see the full camera view.'
    : overview
  draw()
}
get('slow').onclick = () => {
  rate = rate === 1 ? 0.5 : 1
  player.playbackRate = rate
  on(get('slow'), rate !== 1)
}
canvas.onclick = toggle
window.onhashchange = () => {
  if (location.hash !== lastKey) restore()
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden && playing) hold(frame)
})
document.addEventListener('keydown', (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey || (e.repeat && e.code === 'Space')) return
  if (e.target instanceof HTMLSelectElement) return
  const control = e.target instanceof HTMLInputElement
  if (control && ['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return
  if (
    e.code === 'Space' &&
    (control || e.target instanceof HTMLButtonElement || e.target instanceof HTMLAnchorElement)
  )
    return
  const commands = {
    Space: toggle,
    ArrowLeft: () => hold(frame - 1),
    ArrowRight: () => hold(frame + 1),
    Home: () => hold(0),
    End: () => hold(719),
    KeyC: () => swap(tracks[(tracks.indexOf(track) + 1) % 3]),
    KeyV: () => choose(modes[(modes.indexOf(mode) + 1) % 3]),
    KeyF: full,
    KeyE: () => get('follow').click(),
  }
  if (commands[e.code]) {
    e.preventDefault()
    commands[e.code]()
  }
})
restore()
