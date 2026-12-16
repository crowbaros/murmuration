import fs from 'node:fs'
import { JSDOM, VirtualConsole } from 'jsdom'
import { pathToFileURL, fileURLToPath } from 'node:url'
import path from 'node:path'
import assert from 'node:assert/strict'

const { transport } = await import(pathToFileURL(path.resolve('../source/river/transport.mjs')))
const folder = process.argv[2]
const portrait = process.argv.includes('--stillness-portrait')
const stillness = portrait || process.argv.includes('--stillness')
const uhd = process.argv.includes('--long-return-4k')
const long = uhd || process.argv.includes('--long-return')
const pair = (long && !uhd) || process.argv.includes('--pair')
const returns = long || pair || process.argv.includes('--returns')
const matched = long || stillness
const title = stillness
  ? 'The Stillness' + (portrait ? ' Portrait' : '')
  : long
    ? 'The Long Return' + (uhd ? ' 4K' : '')
    : pair
      ? 'Into the light'
      : returns
        ? 'The Return'
        : 'The Witness'
const file = path.join(folder, title + '.html')
const source = fs.readFileSync(file, 'utf8')
const present = (n) => fs.existsSync(path.join(folder, n))
const commands = present('fjord') && present('Fjord.pack')
const browser = present('The Fjord.html')
assert(!/__VIEWS__|__OPTIONS__|__LINKS__/.test(source))
const errors = []
const log = new VirtualConsole()
log.on('jsdomError', (e) => errors.push(e.message))
const shots = stillness
  ? [
      ['still', 'flight', 'stillness'],
      ['still', 'shore', 'stillness-shore'],
      ['open', 'flight', 'stillness-open'],
      ['open', 'shore', 'stillness-open-shore'],
    ]
  : long
    ? [
        ['return', 'flight', 'long-return'],
        ['return', 'shore', 'long-return-shore'],
        ['open', 'flight', 'open-sky'],
        ['open', 'shore', 'open-sky-shore'],
      ]
    : returns
      ? [
          ['return', 'flight', 'return'],
          ['return', 'shore', 'return-shore'],
          ['moon', 'flight', 'moon'],
          ['moon', 'shore', 'moon-shore'],
        ]
      : [
          ['sky', 'flight', 'sky'],
          ['sky', 'shore', 'sky-shore'],
          ['gold', 'flight', 'ember'],
          ['gold', 'shore', 'ember-shore'],
          ['stroke', 'flight', 'flight'],
          ['stroke', 'shore', 'shore'],
          ['stroke', 'detail', 'detail'],
        ]
if (pair && !long) for (const shot of shots) shot[2] = 'pair-' + shot[2]
if (uhd) for (const shot of shots) shot[2] += '-4k'
if (portrait) for (const shot of shots) shot[2] += '-portrait'
const otherFile = stillness
  ? 'The Stillness' + (portrait ? '' : ' Portrait') + '.html'
  : uhd
    ? 'The Long Return.html'
    : 'The Long Return 4K.html'
const read = (stem) =>
  JSON.parse(fs.readFileSync(path.join(folder, 'films', stem + '.json'), 'utf8')).shot
const context = (start, reduced, feedback) => {
  const doc = new JSDOM(source, {
    url: pathToFileURL(file).href + start,
    pretendToBeVisual: true,
    runScripts: 'outside-only',
    virtualConsole: log,
  })
  const w = doc.window
  const el = (id) => w.document.getElementById(id)
  w.matchMedia = () => ({ matches: reduced })
  const video = el('movie')
  video.load = () => {
    video.currentTime = 0
  }
  video.pause = () => {
    video.running = false
  }
  video.play = () => {
    video.running = true
    return Promise.resolve()
  }
  if (feedback)
    video.requestVideoFrameCallback = (fn) => {
      video.tick = fn
    }
  const meta = () => {
    const stem = path.basename(fileURLToPath(video.src), '.mp4')
    Object.defineProperty(video, 'duration', {
      value: read(stem).frames / 60,
      configurable: true,
    })
    video.onloadedmetadata()
  }
  const key = (k) =>
    w.document.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, cancelable: true }))
  const go = (n) => {
    el('scrub').value = n
    el('scrub').dispatchEvent(new w.Event('input'))
  }
  w.eval(w.document.querySelector('script').textContent)
  return { el, video, w, meta, key, go }
}
let checks = 0
function verify(e, chapter, lens, stem, shot, n, paused = true, panel = '') {
  const { el, video, w } = e
  assert(video.src.endsWith('/films/' + stem + '.mp4'))
  assert.equal(el('clip').href, video.src)
  assert.equal(el('status').hidden, true)
  assert.equal(Number(el('scrub').max), shot.frames - 1)
  assert.equal(Number(el('scrub').value), n)
  assert.equal(el('live').hidden, !browser)
  assert.equal(el('clock').hidden, !browser)
  assert.equal(el('command').hidden, !commands)
  const visit = Array.from(el('related').querySelectorAll('a')).find((a) =>
    a.pathname.endsWith('/Twenty%20minutes.html'),
  )
  assert.equal(!!visit, matched && present('Twenty minutes.html'))
  if (visit) {
    const frame = n + (stillness ? 66631 : 0)
    const point = [1515, 8174, 67351].includes(frame)
      ? frame
      : Math.floor(frame / 600) * 600 + 300
    assert.equal(visit.hash, '#' + [shot.natural ? 'open' : 'return', point, 'power'].join('/'))
  }
  if (paused)
    assert.equal(
      w.location.hash,
      '#' + [chapter, n, lens, panel].filter((x) => x !== '').join('/'),
    )
  assert.equal(el('panels').hidden, !pair)
  assert.equal(el('skyKey').hidden, !matched)
  assert.equal(w.document.body.classList.contains('single'), uhd || stillness || !!panel)
  assert.equal(w.document.body.classList.contains('portrait'), portrait)
  if (stillness)
    assert.deepEqual([shot.width, shot.height], portrait ? [2160, 3840] : [3840, 2160])
  if (uhd) assert.deepEqual([shot.width, shot.height], [3840, 2160])
  if (el('companion').hidden) {
    assert(!matched || !present(otherFile))
  } else {
    assert(matched && present(otherFile))
    assert.equal(
      el('companion').textContent,
      (stillness
        ? portrait
          ? 'Landscape'
          : 'Portrait'
        : pair
          ? 'One screen · 4K'
          : 'Two screens · Panorama') + ' ↗',
    )
    assert.equal(fileURLToPath(el('companion').href), path.resolve(folder, otherFile))
    assert.equal(el('companion').hash, '#' + [chapter, n, lens].join('/'))
  }
  assert.equal(el('spec').textContent.includes('Without spectacles'), Boolean(shot.natural))
  assert(el('info').textContent.includes(shot.width + ' × ' + shot.height))
  if (pair) {
    assert.equal(el('scene').dataset.panel, panel)
    const active = el('panels').querySelectorAll('[aria-pressed="true"]')
    assert.equal(active.length, 1)
    assert.equal(active[0].dataset.panel, panel)
  }
  const offset = shot.at + n / shot.fps
  const at = 1797347401
  const url = new URL(el('live').href)
  const params = new URLSearchParams(url.hash.slice(1))
  assert.equal(w.document.title, title + ' · The Fjord')
  if (shot.cue) {
    assert(params.has(shot.cue))
    assert.equal(Number(params.get('seed')), shot.seed)
    assert.equal(Number(params.get('moment')), shot.moment)
  } else {
    const keys = ['from']
    if (shot.natural) keys.push('natural')
    if (pair) keys.push('wall', 'portrait')
    if (portrait) keys.push('wall')
    assert.deepEqual([...params.keys()], keys)
    assert(url.hash.startsWith('#from='))
  }
  assert.equal(Number(params.get('from')), shot.moment + offset)
  const clock = transport(params, false, at)
  const crop =
    panel === 'left'
      ? shot.panels[0]
      : panel === 'right'
        ? shot.panels[1]
        : [0, 0, shot.width, shot.height]
  if (pair) {
    assert.deepEqual(clock.options.wall, [...crop, shot.width, shot.height])
    assert.deepEqual(clock.options.portrait, [0, 0, 0.5, 1])
  } else {
    assert.deepEqual(
      clock.options.wall,
      portrait ? [...crop, shot.width, shot.height] : undefined,
    )
    assert.equal(clock.options.portrait, undefined)
  }
  assert.equal(Boolean(clock.options.cue), Boolean(shot.cue))
  assert.equal(clock.options.locked, shot.locked)
  assert.equal(clock.options.natural, Boolean(shot.natural))
  assert.equal(Boolean(shot.natural), chapter === 'open')
  const following = long ? [20505, 30629, 43795, 55295, 67351] : []
  const later = [...el('later').children]
  assert.equal(el('beyond').hidden, !long)
  assert.equal(later.length, following.length)
  const pass = 'The Stillness.html'
  assert.equal(el('crossing').hidden, !long || !present(pass))
  if (!el('crossing').hidden) {
    assert.equal(fileURLToPath(el('pass').href), path.resolve(folder, pass))
    assert.equal(el('pass').hash, '#' + [shot.natural ? 'open' : 'still', 0, lens].join('/'))
    assert(el('pass').textContent.includes(shot.natural ? 'Open Sky' : 'The Stillness'))
  }
  for (const [i, link] of later.entries()) {
    const name = stem + '-' + following[i]
    assert(link.querySelector('img').src.endsWith('/thumbs/' + name + '.webp'))
    assert(present('thumbs/' + name + '.webp') && present('stills/' + name + '.png'))
    if (i === 3) assert.equal(link.textContent.includes('The Passage'), !shot.natural)
    if (browser) {
      const destination = new URL(link.href)
      assert.equal(destination.pathname, url.pathname)
      const next = new URLSearchParams(destination.hash.slice(1))
      const start = shot.moment + shot.at + following[i] / 60 - 12
      assert.equal(Number(next.get('from')), start)
      const visit = transport(next, false, at)
      assert(Math.abs(visit.current(at + 12) - start - 12) < 1e-6)
      next.set('from', params.get('from'))
      assert.equal(next.toString(), params.toString())
    } else {
      assert(link.href.endsWith('/stills/' + name + '.png'))
    }
  }
  for (const t of [0, 0.75, 782])
    assert(Math.abs(clock.current(at + t) - shot.moment - offset - t) < 1e-6)
  for (const [id, head] of [
    ['native', './fjord --adaptive'],
    ['png', './fjord still'],
  ]) {
    const cmd = el(id).textContent
    assert(cmd.startsWith(head + ' '))
    const args = cmd.split(' ')
    const arg = (k) => args[args.indexOf('--' + k) + 1]
    assert.equal(Number(arg('moment')), shot.moment)
    assert.equal(Number(arg('seed')), shot.seed)
    if (shot.cue) assert.equal(arg('cue'), shot.cue)
    else assert(!args.includes('--cue'))
    assert(!args.includes(''))
    assert.equal(args.includes('--locked'), shot.locked)
    assert.equal(args.includes('--natural'), Boolean(shot.natural))
    assert.equal(Number(arg('at')), offset)
    if (id === 'png') {
      assert.equal(arg('size'), shot.width + 'x' + shot.height)
      assert.equal(args.includes('--panels'), pair)
      assert.equal(args.includes('--portrait-area'), pair)
      assert.equal(args.includes('--panel-size'), !!panel)
      if (pair) {
        const format = ([x, y, w, h]) => w + 'x' + h + '+' + x + '+' + y
        assert.equal(arg('panels'), (panel ? [crop] : shot.panels).map(format).join(','))
        assert.equal(arg('portrait-area'), format(shot.portrait_area))
        if (panel) assert.equal(arg('panel-size'), '1920x1080')
      }
    } else {
      assert(args.includes('--paused'))
      assert.equal(args.includes('--span'), pair)
      assert.equal(args.includes('--fullscreen'), !pair)
      assert(!args.includes('--portrait-area'))
      assert(!args.includes('--panels'))
    }
    if (id === 'png' && shot.exposures > 1) {
      const range = shot.sampling?.find(([from, to]) => n >= from && n < to)
      assert.equal(Number(arg('exposures')), range ? range[2] : shot.exposures)
      for (const k of ['fps', 'shutter']) assert.equal(Number(arg(k)), shot[k])
    } else assert(!args.includes('--exposures'))
  }
  checks++
}
for (const [chapter, lens, stem] of shots) {
  const shot = read(stem)
  for (const feedback of [false, true]) {
    const e = context('#' + chapter + '/0/' + lens, false, feedback)
    const { meta, w, key, el, go, video } = e
    meta()
    const test = (n, paused) => verify(e, chapter, lens, stem, shot, n, paused)
    test(0)
    if (matched) {
      assert.equal(shot.frames, stillness ? 1440 : 10800)
      const anchor = stillness ? 720 : 8174
      const other = shots.find(([key, camera]) => key !== chapter && camera === lens)
      const button = chapter === 'open' ? 0 : 1
      go(anchor)
      key('p')
      key('p')
      el('chapters').children[button].click()
      meta()
      const side = pair ? 'right' : ''
      verify(e, ...other, read(other[2]), anchor, true, side)
      assert(!el('poster').hidden)
      el('run').click()
      video.currentTime = (anchor + 11) / 60
      key('s')
      meta()
      verify(e, chapter, lens, stem, shot, anchor + 11, false, side)
      assert(video.running)
      el('run').click()
      key('p')
      const joins = (shot.sampling || []).flatMap(([a, b]) => [a - 1, a, b - 1, b])
      const stops = stillness ? [719, 720, 721] : [2999, 3000, 8174]
      for (const n of [...joins, ...stops]) {
        go(n)
        test(n)
      }
    }
    if (pair) {
      const views = ['', 'left', 'right']
      go(1515)
      const progress = video.currentTime
      for (const i of [1, 2, 0]) {
        el('panels').children[i].click()
        verify(e, chapter, lens, stem, shot, 1515, true, views[i])
        assert.equal(video.currentTime, progress)
      }
      el('run').click()
      key('p')
      assert(video.running)
      verify(e, chapter, lens, stem, shot, 1515, false, 'left')
      key('c')
      meta()
      assert.equal(el('scene').dataset.panel, 'left')
      key('c')
      meta()
      el('run').click()
      verify(e, chapter, lens, stem, shot, 1515, true, 'left')
      key('p')
      verify(e, chapter, lens, stem, shot, 1515, true, 'right')
      key('p')
      test(1515)
    }
    for (const b of el('steps').children) {
      b.click()
      const n = Number(el('scrub').value)
      test(n)
      assert(!el('poster').hidden)
      assert.equal(el('photo').href, el('poster').src)
      assert(el('poster').src.endsWith('/' + stem + '-' + n + '.png'))
      assert(fs.existsSync(fileURLToPath(el('poster').src)))
      assert(fs.existsSync(fileURLToPath(b.querySelector('img').src)))
      assert.equal(b.getAttribute('aria-pressed'), 'true')
    }
    for (const n of [1, 17, 63, shot.frames - 2, shot.frames - 1]) {
      go(n)
      test(n)
      assert(Math.abs(video.currentTime * 60 - n) < 0.1)
    }
    key('ArrowRight')
    test(shot.frames - 1)
    assert.equal(el('run').textContent, 'Replay')
    assert.equal(el('scene').getAttribute('aria-label'), 'Replay the film')
    el('run').click()
    assert(video.running)
    test(0, false)
    video.currentTime = (shot.frames - 0.75) / 60
    key('c')
    meta()
    assert(!video.running)
    assert.equal(el('run').textContent, 'Replay')
    for (let i = 1; i < el('cameras').children.length; i++) {
      key('c')
      meta()
    }
    test(shot.frames - 1)
    key('ArrowLeft')
    test(shot.frames - 2)
    assert.equal(el('run').textContent, 'Play')
    go(55)
    el('rate').click()
    el('run').click()
    assert.equal(video.playbackRate, 0.5)
    video.currentTime = 89 / 60
    if (feedback) video.tick(0, { mediaTime: 89 / 60 })
    else video.ontimeupdate()
    test(89, false)
    key('c')
    meta()
    assert(video.running)
    assert.equal(Number(el('scrub').value), 89)
    const count = el('cameras').children.length
    for (let i = 1; i < count; i++) {
      key('c')
      meta()
    }
    assert(video.running)
    video.currentTime = shot.frames / 60
    video.onended()
    test(shot.frames - 1)
    assert.equal(el('run').textContent, 'Replay')
    el('run').click()
    test(0)
    assert(video.running)
    video.onerror()
    assert(!el('status').hidden)
    el('steps').children[1].click()
    assert(!el('poster').hidden)
    w.close()
  }
}
const links = stillness
  ? [
      ['', true, '#still/0/shore'],
      ['#open/720/shore/right', false, '#open/720/shore'],
      ['#still/1440/flight', true, '#still/1439/flight'],
    ]
  : long
    ? [
        ['', true, '#return/0/shore'],
        ['#open/8174/shore/left', false, pair ? '#open/8174/shore/left' : '#open/8174/shore'],
        ['#open/10800/flight', true, '#open/10799/flight'],
      ]
    : returns
      ? [
          ['', true, '#return/0/shore'],
          ['#unknown/10/deep', false, '#return/10/flight'],
          ['#moon/8888/flight', true, '#moon/2999/flight'],
        ]
      : [
          ['', true, '#sky/0/shore'],
          ['#unknown/10/deep', false, '#sky/10/flight'],
          ['#stroke/9000/detail', true, '#stroke/899/detail'],
        ]
const moonKey = stillness ? 'still' : long ? 'return' : returns ? 'moon' : 'sky'
links.push([
  '#moon/1419/shore/right',
  false,
  '#' + moonKey + '/1419/shore' + (pair ? '/right' : ''),
])
if (pair) links.push(['#return/112/flight/centre', false, '#return/112/flight'])
for (const [hash, reduced, expected] of links) {
  const e = context(hash, reduced, true)
  e.meta()
  assert.equal(e.w.location.hash, expected)
  e.w.close()
}
if (matched && present('Twenty minutes.html')) {
  for (const mode of ['power', 'poses', 'gap', 'other']) {
    const n = stillness ? 720 : 8174
    const e = context('?metric=' + mode + '#open/' + n, true, true)
    e.meta()
    const metric = mode === 'other' ? 'power' : mode
    const search = metric === 'power' ? '' : '?metric=' + metric
    const link = e.el('related').querySelector('a[href*="Twenty%20minutes.html"]')
    assert.equal(link.hash, '#open/' + (stillness ? 67351 : n) + '/' + metric)
    if (present(otherFile)) assert.equal(e.el('companion').search, search)
    if (long && present('The Stillness.html')) assert.equal(e.el('pass').search, search)
    assert.equal(e.el('live').search, '')
    e.w.close()
  }
}
assert.deepEqual(errors, [])
console.log(
  checks,
  'checked frame positions across',
  shots.length,
  'movies and two playback clocks',
)
