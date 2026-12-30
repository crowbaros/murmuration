import fs from 'node:fs'
import { JSDOM, VirtualConsole } from 'jsdom'
import { pathToFileURL, fileURLToPath } from 'node:url'
import path from 'node:path'
import assert from 'node:assert/strict'
const { transport } = await import(pathToFileURL(path.resolve('../../../worlds/fjord/source/river/transport.mjs')))
const folder = process.argv[2],
  sub = process.argv.includes('--passages') ? 'passages/' : ''
const live = fs.existsSync(path.join(folder, 'The Fjord.html'))
const commands = ['Against the Current', 'Into the Pines'].every((title) =>
  fs.existsSync(path.join(folder, title))
)
const file = path.join(folder, 'Two flights.html'),
  src = fs.readFileSync(file, 'utf8')
assert(!/__VIEWS__|__OPTIONS__|__LINKS__/.test(src))
const mistakes = [],
  vc = new VirtualConsole()
vc.on('jsdomError', (error) => mistakes.push(error.message))
let total = 0
const current = {
  key: 'current',
  title: 'Against the Current',
  start: 387108,
  frames: 4320,
  marks: [0, 1080, 1466, 2415, 3360],
}
const pines = {
  key: 'pines',
  title: 'Into the Pines',
  start: 358914,
  frames: 12240,
  marks: [0, 1020, 1331, 2820, 7740],
}
function checkSeek(video, frame) {
  // Chromium can truncate a seek to whole microseconds while the decoder
  // rounds the frame timestamp. The seek must reach the selected picture.
  const us = Math.trunc(video.currentTime * 1e6)
  const stamp = Math.round((frame * 1e6) / 60)
  assert(us >= stamp && us <= stamp + 1, `Frame ${frame} sought at ${us} µs`)
}
const pass = (hash = '', reduced = false, callback = false) => {
  const doc = new JSDOM(src, {
    url: pathToFileURL(file).href + hash,
    virtualConsole: vc,
    runScripts: 'outside-only',
    pretendToBeVisual: true,
    beforeParse(w) {
      w.matchMedia = () => ({ matches: reduced })
      const h = w.HTMLVideoElement.prototype
      h.play = function () {
        this.state = true
        return Promise.resolve()
      }
      h.pause = function () {
        this.state = false
      }
      h.load = function () {
        this.currentTime = 0
        this.state = false
      }
      if (callback)
        h.requestVideoFrameCallback = function (f) {
          this.cb = f
        }
      Object.defineProperty(h, 'paused', {
        get() {
          return !this.state
        },
      })
      Object.defineProperty(h, 'duration', {
        get() {
          return this.src.includes('pines') ? 204 : 72
        },
      })
    },
  })
  doc.window.eval(doc.window.document.scripts[0].textContent)
  const w = doc.window,
    el = (id) => w.document.getElementById(id),
    video = el('player')
  const loaded = () => video.dispatchEvent(new w.Event('loadedmetadata'))
  const pressed = (id) => el(id).getAttribute('aria-pressed') === 'true'
  const move = (frame) => {
    el('timeline').value = String(frame)
    el('timeline').dispatchEvent(new w.Event('input'))
  }
  const key = (k) =>
    w.document.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }))
  function check(visit, fixed, n, bookmark = true) {
    const at = n / 60
    assert.equal(pressed(visit.key), true)
    assert.equal(pressed('shore'), fixed)
    assert.equal(pressed('follow'), !fixed)
    assert.equal(Number(el('timeline').max), visit.frames)
    assert.equal(Number(el('timeline').value), n)
    assert.equal(el('errors').hidden, true)
    const p = 'unreal-' + visit.key + (fixed ? '-shore' : '')
    assert(video.src.endsWith('/films/' + sub + p + '.mp4'))
    assert.equal(el('file').href, video.src)
    assert.equal(el('marks').children.length, 5)
    if (bookmark) assert.equal(w.location.hash, '#' + visit.key + '/' + n + (fixed ? '/shore' : ''))
    assert.equal(el('continue').hidden, !live)
    assert.equal(el('command').hidden, false)
    if (live) {
      const a = new URL(el('continue').href)
      assert.equal(path.basename(fileURLToPath(a)), 'The Fjord.html')
      const clock = transport(new URLSearchParams(a.hash.slice(1)), false, 1797347401.972)
      assert.equal(clock.options.locked, fixed)
      assert(!clock.options.cue)
      assert(!clock.options.natural)
      for (const step of [0, 0.5, 360])
        assert(Math.abs(clock.current(1797347401.972 + step) - visit.start - at - step) < 1e-6)
    }
    const player = commands
      ? './"' + visit.title + '"'
      : '"$PLAYER" --pack "$PACK" --adaptive --moment ' + visit.start
    assert.equal(
      el('native').textContent,
      player + ' --at ' + at.toFixed(7) + (fixed ? ' --locked' : '') + ' --paused --fullscreen'
    )
    const available =
      visit.key === 'current'
        ? [
            [1080, 'climb'],
            [1466, 'wings'],
            [2415, 'feather'],
          ]
        : [
            [1331, 'face'],
            [7740, 'pines'],
          ]
    const around = available.reduce((a, b) => (Math.abs(b[0] - n) < Math.abs(a[0] - n) ? b : a))
    assert.equal(new URL(el('layouts').href).hash, '#' + around[1] + '/triple' + (fixed ? '/shore' : ''))
    const nearest = visit.marks.reduce((a, b) => (Math.abs(b - n) < Math.abs(a - n) ? b : a))
    assert(el('plate').href.endsWith('/stills/' + sub + p + '-' + nearest + '.png'))
    {
      for (const token of ['file', 'plate', 'layouts', ...(live ? ['continue'] : [])])
        assert(fs.existsSync(fileURLToPath(el(token).href)), el(token).href)
      for (const img of el('marks').querySelectorAll('img')) assert(fs.existsSync(fileURLToPath(img.src)))
    }
    total++
  }
  return { w, check, el, video, loaded, move, key, pressed }
}
for (const callback of [false, true]) {
  const { w, check, el, video, loaded, move, key, pressed } = pass('', false, callback)
  loaded()
  check(current, false, 0)
  key('ArrowRight')
  check(current, false, 1)
  checkSeek(video, 1)
  key('ArrowLeft')
  check(current, false, 0)
  checkSeek(video, 0)
  for (const visit of [current, pines]) {
    el(visit.key).click()
    loaded()
    for (const fixed of [false, true]) {
      el(fixed ? 'shore' : 'follow').click()
      loaded()
      for (let i = 0; i < 5; i++) {
        el('marks').children[i].click()
        check(visit, fixed, visit.marks[i])
        assert(!el('still').hidden)
        assert.equal(el('still').src, el('plate').href)
        checkSeek(video, visit.marks[i])
      }
      for (let i = 0; i <= 32; i++) {
        const pos = Math.round((visit.frames * i) / 32)
        move(pos)
        check(visit, fixed, pos)
        checkSeek(video, Math.min(pos, visit.frames - 1))
      }
      el('play').click()
      assert(video.state)
      assert.equal(video.currentTime, 0)
      assert(el('still').hidden)
      video.currentTime = 4.5
      if (callback) video.cb(0, { mediaTime: 4.5 })
      else video.dispatchEvent(new w.Event('timeupdate'))
      check(visit, fixed, 270, false)
      key('c')
      loaded()
      assert(video.state)
      check(visit, !fixed, 270)
      el('play').click()
      assert(!video.state)
      key('c')
      loaded()
      key('ArrowLeft')
      check(visit, fixed, 269)
      key('ArrowRight')
      check(visit, fixed, 270)
      el('speed').click()
      assert.equal(video.playbackRate, 0.25)
      el('speed').click()
      assert.equal(video.playbackRate, 1)
      el('play').click()
      video.currentTime = visit.frames / 60
      video.dispatchEvent(new w.Event('ended'))
      check(visit, fixed, visit.frames)
      assert.equal(el('play').textContent, 'Replay')
      assert.equal(video.loop, false)
    }
  }
  w.close()
}
for (const [hash, r, v, f, n] of [
  ['', true, current, true, 0],
  ['#pines/1331', true, pines, false, 1331],
  ['#current/2415/shore', false, current, true, 2415],
  ['#pines/600000', false, pines, false, 12240],
  ['#unknown/plus', false, current, false, 0],
]) {
  const { w, loaded, check } = pass(hash, r)
  loaded()
  check(v, f, n)
  w.close()
}
assert.deepEqual(mistakes, [])
console.log(
  'Verified',
  total,
  'film positions, both cameras, stills, reduced motion, bookmarks, speed, end and available links'
)
