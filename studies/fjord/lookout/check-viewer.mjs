import { JSDOM, VirtualConsole } from 'jsdom'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { existsSync, readFileSync } from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

const directory = process.argv[2]
const checkFiles = !process.argv.includes('--template')
const file = path.join(directory, 'Lookout.html')
const content = readFileSync(file, 'utf8')
assert(!/__MARKS__|__PLAYER__|__CROPS__|__PAIRS__|__FLIGHT__/u.test(content))
const flight = existsSync(path.join(directory, 'The Fjord.html'))
if (process.argv.includes('--flight')) assert(flight)
const failures = []
const vc = new VirtualConsole()
vc.on('jsdomError', (error) => failures.push(error.message))
const tracks = ['detail', 'moving', 'fixed']
const cues = [99, 190, 339, 559, 700]
const modes = ['unreal', 'cycles', 'split']
let inspections = 0

function visit(hash = '', useCallback = true) {
  const draws = [],
    movies = [],
    requests = []
  const dom = new JSDOM(content, {
    url: pathToFileURL(file).href + hash,
    pretendToBeVisual: true,
    virtualConsole: vc,
    runScripts: 'outside-only',
    beforeParse(w) {
      w.HTMLCanvasElement.prototype.getContext = () => ({
        drawImage(...args) {
          draws.push(args)
        },
      })
      w.HTMLImageElement.prototype.decode = () => Promise.resolve()
      w.requestAnimationFrame = (f) => requests.push(f)
      const video = w.HTMLVideoElement.prototype
      video.load = function () {
        this.state = false
        this.currentTime = 0
        if (this.hasAttribute('src')) movies.push(this)
      }
      video.play = function () {
        this.state = true
        this.dispatchEvent(new w.Event('play'))
        return Promise.resolve()
      }
      video.pause = function () {
        this.state = false
      }
      Object.defineProperties(video, {
        videoWidth: { get: () => 2400 },
        videoHeight: { get: () => 2000 },
        duration: { get: () => 12 },
        readyState: { get: () => 4 },
      })
      if (useCallback)
        video.requestVideoFrameCallback = function (f) {
          this.cb = f
        }
    },
  })
  const w = dom.window,
    d = w.document
  w.eval(d.scripts[0].textContent)
  const id = (k) => d.getElementById(k),
    find = (s) => d.querySelector(s),
    all = (s) => [...d.querySelectorAll(s)]
  const movie = () => movies.at(-1)
  const press = (code, target = d) =>
    target.dispatchEvent(
      new w.KeyboardEvent('keydown', { key: code, code, bubbles: true, cancelable: true }),
    )
  const load = () => {
    movie().onloadedmetadata()
    movie().onseeked()
  }
  const frame = (n) => {
    const m = movie()
    m.currentTime = n / 60
    if (m.cb) m.cb(0, { mediaTime: m.currentTime })
    else requests.shift()(0)
  }
  const drag = (idName, n) => {
    const el = id(idName)
    el.value = n
    for (const ev of ['input', 'change']) el.dispatchEvent(new w.Event(ev))
  }
  const link = (url, suffix) => {
    assert(url.endsWith('/' + suffix), url)
    if (checkFiles) assert(existsSync(fileURLToPath(url)), url)
  }
  const check = (camera, n, mode, playing = false, duet = 'both') => {
    const [left, right] = duet === 'both' ? ['unreal', 'cycles'] : duet.split('-')
    assert.equal(id('pair').value, duet)
    assert.equal(id('first').dataset.mode, left)
    assert.equal(id('second').dataset.mode, right)
    assert.ok(
      id('slide')
        .getAttribute('aria-label')
        .toLowerCase()
        .includes(left + ' on the left and ' + right + ' on the right'),
    )
    inspections++
    assert.equal(id('position').value, String(n))
    assert.equal(id('time').textContent, (n / 60).toFixed(2) + ' s · ' + String(n).padStart(3, '0'))
    assert.equal(id('live').hidden, !flight)
    if (flight) {
      const url = new URL(id('live').href)
      assert.equal(fileURLToPath(url), path.resolve(directory, 'The Fjord.html'))
      const cue = camera === 'detail' ? 'profile' : 'lookout'
      const fixed = camera === 'fixed' ? '&locked' : ''
      assert.equal(url.hash, `#${cue}&seed=9801&moment=387108&from=${387108 + n / 60}${fixed}`)
    } else assert(!id('live').hasAttribute('href'))
    assert.equal(movie().state, playing)
    assert.equal(id('play').textContent, playing ? 'Pause' : n === 719 ? 'Replay' : 'Play')
    assert.equal(find('[data-track][aria-pressed=true]').dataset.track, camera)
    assert.equal(find('[data-mode][aria-pressed=true]').dataset.mode, mode)
    assert.equal(id('slide').hidden, mode !== 'split')
    assert.equal(
      all('#marks button[aria-pressed=true]').length,
      Number(!playing && cues.includes(n)),
    )
    link(movie().src, 'films/' + duet + '-' + camera + '.mp4')
    link(id('linkU').href, 'films/' + left + '-' + camera + '.mp4')
    link(id('linkB').href, 'films/' + right + '-' + camera + '.mp4')
    const thumbs = all('#marks img')
    assert.equal(thumbs.length, cues.length)
    thumbs.forEach((im, i) => link(im.src, 'stills/' + camera + '-' + cues[i] + '.webp'))
    if (!playing)
      assert.equal(
        w.location.hash,
        '#' + camera + '/' + n + '/' + mode + (duet === 'both' ? '' : '/' + duet),
      )
  }
  return {
    id,
    find,
    all,
    press,
    frame,
    load,
    check,
    draws,
    drag,
    movie,
    link,
    close: () => w.close(),
  }
}
for (const camera of tracks)
  for (const mode of modes) {
    const { load, check, press, movie, frame, find, draws, id, drag, link, close } = visit(
      '#' + camera + '/339/' + mode,
    )
    load()
    check(camera, 339, mode)
    await new Promise((resolve) => setImmediate(resolve))
    assert(!id('held').hidden)
    assert.equal(id('screen').width, 3840)
    press('KeyE')
    assert.equal(id('follow').getAttribute('aria-pressed'), 'true')
    const [, x, y, width, height] = draws.at(-1)
    assert(
      x > 0 && y > 0 && width < 3840 && height < 1600 && x + width <= 3840 && y + height <= 1600,
    )
    press('KeyE')
    assert.equal(id('follow').getAttribute('aria-pressed'), 'false')
    if (mode === 'split') {
      for (const cut of [0, 1, 33, 64, 99, 100]) {
        draws.length = 0
        drag('slide', cut)
        const px = Math.round((cut * 3840) / 100)
        assert.equal(draws.length, cut === 100 || cut === 0 ? 1 : 2)
        assert.equal(
          draws.reduce((sum, draw) => sum + draw[3], 0),
          3840,
        )
        if (px) assert.equal(draws[0][3], px)
        if (px < 3840) assert.equal(draws.at(-1)[1], px)
      }
      drag('slide', 50)
    }
    for (const n of cues) {
      find('[data-frame="' + n + '"]').click()
      await new Promise((resolve) => setImmediate(resolve))
      check(camera, n, mode)
      link(id('stillU').href, 'stills/unreal-' + camera + '-' + n + '.png')
      link(id('stillB').href, 'stills/cycles-' + camera + '-' + n + '.png')
    }
    id('back').click()
    check(camera, 699, mode)
    id('next').click()
    press('Space')
    frame(708)
    check(camera, 708, mode, true)
    assert.equal(id('screen').width, 2400)
    assert.equal(id('held').hidden, true)
    if (mode === 'split') assert.equal(draws.at(-1)[2], 1000)
    id('slow').click()
    assert.equal(movie().playbackRate, 0.5)
    const stale = movie()
    const other = tracks[(tracks.indexOf(camera) + 1) % 3]
    find('[data-track="' + other + '"]').click()
    load()
    stale.onended()
    stale.onerror()
    stale.cb(0, { mediaTime: 2.5 })
    assert.equal(id('status').hidden, true)
    check(other, 708, mode, true)
    assert.equal(movie().playbackRate, 0.5)
    movie().onended()
    check(other, 719, mode)
    press('ArrowRight')
    check(other, 719, mode)
    id('play').click()
    check(other, 0, mode, true)
    drag('position', 110)
    check(other, 110, mode)
    press('ArrowRight', id('position'))
    check(other, 110, mode)
    drag('position', 190)
    drag('position', 240)
    await new Promise((resolve) => setImmediate(resolve))
    assert(id('held').hidden)
    press('Home')
    press('ArrowLeft')
    check(other, 0, mode)
    movie().onerror()
    assert(!id('status').hidden)
    close()
  }
{
  const p = visit('#bad/-2/whatever', false)
  p.load()
  p.check('detail', 0, 'unreal')
  p.press('KeyV')
  p.press('Space')
  p.frame(52)
  p.check('detail', 52, 'split', true)
  p.press('Space')
  p.check('detail', 52, 'split')
  p.press('KeyC')
  p.load()
  p.check('moving', 52, 'split')
  p.close()
}

{
  const sample = visit('#detail/190/split/__proto__')
  sample.load()
  sample.check('detail', 190, 'split')
  const options = sample.all('#pair option').map((item) => item.value)
  const expanded = options.length > 1
  assert.ok([1, 3, 6].includes(options.length))
  if (process.argv.includes('--godot')) {
    assert.deepEqual(options.slice(3), ['godot-cycles', 'godot-unreal', 'godot-native'])
  }
  assert.equal(sample.id('pair').hidden, !expanded)
  if (process.argv.includes('--native')) assert.ok(expanded)
  sample.close()
  if (expanded) {
    for (const camera of tracks) {
      for (const key of options.slice(1)) {
        const [left, right] = key.split('-')
        const p = visit('#' + camera + '/339/split/' + key)
        p.load()
        p.check(camera, 339, 'split', false, key)
        p.press('ArrowRight', p.id('pair'))
        await new Promise((resolve) => setImmediate(resolve))
        p.link(p.id('stillU').href, 'stills/' + left + '-' + camera + '-339.png')
        p.link(p.id('stillB').href, 'stills/' + right + '-' + camera + '-339.png')
        p.id('first').click()
        p.check(camera, 339, left, false, key)
        p.id('second').click()
        p.check(camera, 339, right, false, key)
        p.press('KeyV')
        p.check(camera, 339, left, false, key)
        p.press('KeyV')
        p.press('KeyE')
        p.press('Space')
        p.frame(523)
        const stale = p.movie()
        p.drag('pair', 'both')
        p.load()
        stale.onended()
        p.check(camera, 523, 'split', true)
        assert.equal(p.id('follow').getAttribute('aria-pressed'), 'true')
        p.press('Space')
        for (const n of cues) {
          p.find('[data-frame="' + n + '"]').click()
          p.drag('pair', 'both')
          p.drag('pair', key)
          p.load()
          await new Promise((resolve) => setImmediate(resolve))
          p.check(camera, n, 'split', false, key)
          assert.equal(p.id('screen').width, 3840)
          p.link(p.id('stillU').href, 'stills/' + left + '-' + camera + '-' + n + '.png')
          p.link(p.id('stillB').href, 'stills/' + right + '-' + camera + '-' + n + '.png')
        }
        p.id('first').click()
        p.drag('pair', 'both')
        p.load()
        p.check(camera, 700, 'unreal')
        p.close()
      }
    }
  }
}
if (flight) {
  for (const camera of tracks) {
    const p = visit('#' + camera + '/0/split')
    p.load()
    p.press('KeyE')
    p.id('slow').click()
    p.press('Space')
    p.frame(431)
    p.check(camera, 431, 'split', true)
    const live = p.id('live')
    const href = live.href
    live.addEventListener('click', (event) => event.preventDefault())
    live.click()
    p.check(camera, 431, 'split')
    assert.equal(live.href, href)
    p.close()
  }
}
assert.deepEqual(failures, [])
console.log(inspections, 'playback states checked')
