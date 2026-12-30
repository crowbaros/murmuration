import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { JSDOM, VirtualConsole } from 'jsdom'

const { transport } = await import(pathToFileURL(path.resolve('../../../worlds/fjord/source/river/transport.mjs')))
const root = path.resolve(process.argv[2])
const source = fs.readFileSync(path.join(root, 'Full span.html'), 'utf8')
const { clips } = JSON.parse(fs.readFileSync(path.join(root, 'checks/span.json')))
const live = fs.existsSync(path.join(root, 'The Fjord.html'))
const errors = []
const log = new VirtualConsole()
log.on('jsdomError', (e) => errors.push(e.message))
const crops = {
  desk: [0, 0, 2784, 1536],
  canvas: [0, 0, 2784, 1536],
  wide: [0, 0, 1920, 1080],
  tall: [1920, 0, 864, 1536],
}
const context = (fragment = '', fixed = false, feedback = true) => {
  const dom = new JSDOM(source, {
    url: pathToFileURL(path.join(root, 'Full span.html')).href + fragment,
    pretendToBeVisual: true,
    runScripts: 'outside-only',
    virtualConsole: log,
  })
  const w = dom.window
  const d = w.document
  const el = (key) => d.getElementById(key)
  const movie = () => d.querySelector('video')
  w.matchMedia = () => ({ matches: fixed })
  const media = w.HTMLVideoElement.prototype
  media.play = function () {
    this.running = true
    return Promise.resolve()
  }
  media.pause = function () {
    this.running = false
  }
  media.load = function () {
    this.currentTime = 0
  }
  if (feedback)
    media.requestVideoFrameCallback = function (cb) {
      this.tick = cb
    }
  w.eval(d.querySelector('script').textContent)
  const meta = (v = movie(), duration) => {
    const stem = v.src && path.basename(fileURLToPath(v.src), '.mp4')
    Object.defineProperties(v, {
      duration: { value: duration ?? clips[stem].frames / 60, configurable: true },
      readyState: { value: 1, configurable: true },
    })
    v.onloadedmetadata()
  }
  const key = (key, node = d) =>
    node.dispatchEvent(new w.KeyboardEvent('keydown', { key, bubbles: true, cancelable: true }))
  const change = (id, value) => {
    el(id).value = String(value)
    el(id).dispatchEvent(new w.Event(id === 'position' ? 'input' : 'change'))
  }
  return { w, d, el, movie, meta, key, change }
}
let checks = 0
const verify = (e, scene, camera, build, area, frame, playing = false) => {
  const { el, d, w, movie } = e
  const name = [build, scene, camera].join('-')
  const clip = clips[name]
  const video = movie()
  assert.equal(d.querySelectorAll('video').length, 1)
  assert.equal(video.running, playing)
  assert.equal(video.src, el('movie').href)
  assert.equal(fileURLToPath(video.src), path.join(root, 'films', name + '.mp4'))
  assert.equal(el('stage').dataset.view, area)
  assert.equal(el('view').value, area)
  assert.equal(el('note').textContent, el('poster').alt)
  if (area === 'tall') {
    assert(el('note').textContent.includes('right screen'))
    assert(!el('note').textContent.includes('cyan feather'))
  }
  if (area === 'canvas') assert(!el('note').textContent.includes('Choose Whole canvas'))
  assert.equal(el('poster').hidden, playing || frame !== clip.peak)
  assert.equal(fileURLToPath(el('poster').src), path.join(root, 'stills', name + '.webp'))
  assert.equal(
    fileURLToPath(el('picture').href),
    path.join(root, 'stills', name + '-' + clip.peak + '.png'),
  )
  assert.equal(Number(el('position').value), frame)
  assert.equal(Number(el('position').max), clip.frames - 1)
  assert.equal(el('notice').textContent, '')
  if (!playing) {
    assert.equal(w.location.hash, '#' + [scene, frame, camera, build, area].join('/'))
    assert(
      Math.abs(video.currentTime * 60 - frame) < 0.1 ||
        (frame === clip.frames - 1 && video.currentTime === video.duration),
    )
  }
  for (const [kind, value] of Object.entries({ scene, camera, build })) {
    const selected = d.querySelectorAll('[data-' + kind + '][aria-pressed=true]')
    assert.equal(selected.length, 1)
    assert.equal(selected[0].dataset[kind], value)
  }
  for (const a of d.links) {
    if (!a.hasAttribute('href')) continue
    assert.equal(a.protocol, 'file:')
    assert(fs.existsSync(fileURLToPath(a.href)), a.href)
  }
  assert.equal(el('stream').hidden, !live)
  for (const link of ['live', 'open']) {
    const a = el(link)
    if (!live) {
      assert(!a.hasAttribute('href'))
      continue
    }
    const params = new URLSearchParams(a.hash.slice(1))
    const time = 267 + ((scene === 'great' ? 8174 : 67351) - clip.peak + frame) / 60
    assert(Math.abs(Number(params.get('from')) - time) < 1e-8)
    const clock = transport(params, false, 1797347401)
    assert.deepEqual(clock.options.wall, [...crops[area], 2784, 1536])
    assert.deepEqual(
      clock.options.portrait,
      build === 'span' ? [0, 0, 1920 / 2784, 1080 / 1536] : undefined,
    )
    assert.equal(clock.options.locked, camera === 'shore')
    assert.equal(clock.options.natural, link === 'open')
    assert(!clock.options.cue)
    assert(Math.abs(clock.current(1797347401 + 31) - time - 31) < 1e-6)
  }
  checks++
}
assert.equal(Object.keys(clips).length, 8)
for (const scene of ['great', 'still'])
  for (const camera of ['flight', 'shore'])
    for (const build of ['original', 'span'])
      for (const feedback of [false, true]) {
        const peak = scene === 'great' ? 480 : 210
        const last = peak * 2 - 1
        const e = context('#' + [scene, peak, camera, build, 'desk'].join('/'), false, feedback)
        const { movie, el, key, change, w, meta } = e
        meta()
        const check = (n, running = false, area = 'desk') =>
          verify(e, scene, camera, build, area, n, running)
        check(peak)
        for (const n of [1, 0, peak - 1, peak, peak + 1, last]) {
          change('position', n)
          for (const crop in crops) {
            change('view', crop)
            check(n, false, crop)
          }
        }
        change('view', 'desk')
        key('ArrowRight')
        check(last)
        key('ArrowLeft')
        check(last - 1)
        key('r')
        check(peak)
        change('rate', 0.25)
        el('start').click()
        check(0, true)
        assert.equal(movie().playbackRate, 0.25)
        movie().currentTime = 3.5
        if (feedback) movie().tick(0, { mediaTime: 3.5 })
        else movie().ontimeupdate()
        check(210, true)
        const old = movie()
        key('b')
        key('c')
        meta(old, 0)
        old.onerror()
        old.onended()
        meta()
        verify(
          e,
          scene,
          camera === 'flight' ? 'shore' : 'flight',
          build === 'span' ? 'original' : 'span',
          'desk',
          210,
          true,
        )
        assert.equal(movie().playbackRate, 0.25)
        key('c')
        key('b')
        meta()
        check(210, true)
        movie().currentTime = movie().duration
        movie().onended()
        check(last)
        assert.equal(el('play').textContent, 'Replay')
        key(' ')
        check(0, true)
        change('position', 71)
        check(71)
        key('ArrowRight', el('position'))
        check(71)
        el('image').click()
        check(71, true)
        movie().onerror()
        assert(!el('poster').hidden)
        assert.equal(Number(el('position').value), peak)
        assert(el('play').disabled)
        assert(!movie().running && el('notice').textContent.includes('H.264'))
        el('turn').click()
        assert(!el('poster').hidden)
        w.close()
      }
for (const [hash, fixed, expected] of [
  ['', true, '#great/480/shore/span/desk'],
  ['#bad/-1/path/none/none', false, '#great/480/flight/span/desk'],
  ['#still/1000000/flight/original/tall', true, '#still/419/flight/original/tall'],
  ['#great/4.5/shore/span/canvas', false, '#great/480/shore/span/canvas'],
]) {
  const { w, meta, movie, el } = context(hash, fixed)
  assert.equal(w.location.hash, expected)
  el('play').click()
  el('play').click()
  meta()
  assert(!movie().running)
  assert.equal(w.location.hash, expected.replace('/419/', '/0/'))
  w.close()
}
{
  const e = context()
  const { w, meta, movie, el, d } = e
  el('start').click()
  meta(movie(), 13)
  assert(el('notice').textContent.includes('length'))
  assert.equal(el('play').textContent, 'Play')
  d.querySelector('[data-scene="still"]').click()
  meta()
  verify(e, 'still', 'flight', 'span', 'desk', 210)
  el('play').click()
  d.querySelector('[data-scene="great"]').click()
  meta()
  verify(e, 'great', 'flight', 'span', 'desk', 0, true)
  movie().play = () => Promise.reject(new Error('denied'))
  el('play').click()
  el('play').click()
  await Promise.resolve()
  assert(el('notice').textContent.includes('paused'))
  el('play').click()
  el('play').click()
  movie().play = () => {
    movie().running = true
    return Promise.resolve()
  }
  el('play').click()
  await Promise.resolve()
  verify(e, 'great', 'flight', 'span', 'desk', 0, true)
  w.close()
}
assert.deepEqual(errors, [])
console.log(checks, 'frame, playback and live link checks for eight recordings')
