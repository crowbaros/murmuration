import fs from 'node:fs'
import { JSDOM, VirtualConsole } from 'jsdom'
import { pathToFileURL, fileURLToPath } from 'node:url'
import path from 'node:path'
import assert from 'node:assert/strict'

const { transport } = await import(pathToFileURL(path.resolve('../../../worlds/fjord/source/river/transport.mjs')))
const folder = process.argv[2]
const names = {
  witness: 'The Witness',
  answer: 'The Answer',
  evening: 'One Evening',
  leviathan: 'The Leviathan',
  'answer-desk': 'The Answer Across Displays',
  returns: 'The Return',
  pair: 'Into the light',
  'long-return': 'The Long Return',
  'long-return-4k': 'The Long Return 4K',
  stillness: 'The Stillness',
  'stillness-portrait': 'The Stillness Portrait',
  iris: 'Inside the gaze',
  follow: 'Follow the light',
  'follow-desk': 'Follow the light across displays',
  awakening: 'The Awakening',
  'awakening-desk': 'The Awakening Across Displays',
}
const programme = Object.keys(names).find((k) => process.argv.includes('--' + k)) || 'witness'
const title = names[programme]
const iris = programme === 'iris'
const evening = programme === 'evening'
const visits = { arrival: 1104, answer: 7989, still: 32408, breach: 43362 }
const engines = ['native', 'godot', 'unreal']
const answer = programme === 'answer' || programme === 'answer-desk'
const leviathan = programme === 'leviathan'
const portrait = programme === 'stillness-portrait'
const stillness = portrait || programme === 'stillness'
const uhd = programme === 'long-return-4k'
const long = uhd || programme === 'long-return'
const desk = programme.endsWith('-desk')
const follow = programme === 'follow' || programme === 'follow-desk'
const awakening = programme === 'awakening-desk' || programme === 'awakening'
const pair = desk || programme === 'pair' || programme === 'long-return'
const timeline = long || stillness
const matched = timeline || awakening
const companions = {
  answer: ['answer-desk', 'Across displays'],
  'answer-desk': ['answer', 'One screen'],
  'long-return': ['long-return-4k', 'One screen · 4K'],
  'long-return-4k': ['long-return', 'Two screens · Panorama'],
  stillness: ['stillness-portrait', 'Portrait'],
  'stillness-portrait': ['stillness', 'Landscape'],
  awakening: ['awakening-desk', 'Across displays'],
  'awakening-desk': ['awakening', 'One screen'],
  follow: ['follow-desk', 'Across displays'],
  'follow-desk': ['follow', 'One screen'],
}
const [other, sideLabel] = companions[programme] || []
const otherFile = names[other] + '.html'
const file = path.join(folder, title + '.html')
const source = fs.readFileSync(file, 'utf8')
const present = (n) => fs.existsSync(path.join(folder, n))
const commands = !iris && !evening && present('fjord') && present('Fjord.pack')
const browser = present('The Fjord.html')
assert(!/__VIEWS__|__OPTIONS__|__LINKS__/.test(source))
const errors = []
const log = new VirtualConsole()
log.on('jsdomError', (e) => errors.push(e.message))
function cameras(chapter, stem) {
  const suffix = uhd ? '-4k' : portrait ? '-portrait' : ''
  return [
    [chapter, 'flight', stem + suffix],
    [chapter, 'shore', stem + '-shore' + suffix],
  ]
}
function programmeShots() {
  if (evening)
    return Object.keys(visits).flatMap((name) =>
      engines.flatMap((key) => cameras(name, 'evening-' + name + '-' + key)),
    )
  if (answer) return cameras('answer', programme)
  if (leviathan) return cameras('leviathan', programme)
  if (follow)
    return ['glint', 'brow', 'wide', 'shore'].map((view) => [
      'turn',
      view,
      programme + '-' + view,
    ])
  if (iris) return ['brow', 'glint', 'shore'].map((view) => ['turn', view, view])
  if (awakening) {
    const suffix = desk ? '-desk' : ''
    return [
      ...cameras('gaze', 'awakening' + suffix),
      ...cameras('open', 'awakening-open' + suffix),
    ]
  }
  if (stillness) return [...cameras('still', 'stillness'), ...cameras('open', 'stillness-open')]
  if (long) return [...cameras('return', 'long-return'), ...cameras('open', 'open-sky')]
  if (programme !== 'witness') {
    const prefix = pair ? 'pair-' : ''
    return [...cameras('return', prefix + 'return'), ...cameras('moon', prefix + 'moon')]
  }
  return [
    ...cameras('sky', 'sky'),
    ...cameras('gold', 'ember'),
    ['stroke', 'flight', 'flight'],
    ['stroke', 'shore', 'shore'],
    ['stroke', 'detail', 'detail'],
  ]
}
const shots = programmeShots()
function read(stem) {
  const record = (subfolder) =>
    JSON.parse(fs.readFileSync(path.join(folder, subfolder, stem + '.json'), 'utf8'))
  if (!iris) return record('films').shot
  const report = record('checks')
  assert.equal(report.angle, stem)
  assert.equal(report.frames, 1800)
  assert.equal(report.start, 386539.55)
  assert.equal(report.speed, 1 / 3)
  return {
    width: report.format.width,
    height: report.format.height,
    moment: 0,
    at: report.start,
    locked: stem === 'shore',
    fps: 60 / report.speed,
    frames: report.frames,
  }
}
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
function checkTake(e, chapter, lens, engine, n, panel) {
  const link = e.el('otherTake')
  const search = new URLSearchParams(e.w.location.search)
  const source = search.get('desk')
  const visit = leviathan
    ? 'breach'
    : n >= 384 && n < 1824
      ? 'arrival'
      : n >= 7269 && n < 8709
        ? 'answer'
        : null
  const target = chapter === 'breach' ? 'leviathan' : 'answer'
  const wide = names[target] + '.html'
  const mixed = names['answer-desk'] + '.html'
  const fromDesk = ['panorama', 'left', 'right'].includes(source)
  const useDesk = target === 'answer' && present(mixed) && (fromDesk || !present(wide))
  const file = evening ? (useDesk ? mixed : wide) : names.evening + '.html'
  const available = evening ? chapter !== 'still' : (answer || leviathan) && !!visit
  assert.equal(link.hidden, !(available && present(file)))
  if (link.hidden) return
  assert.equal(fileURLToPath(link.href), path.resolve(folder, file))
  if (evening) {
    const frame = chapter === 'breach' ? n : visits[chapter] - 720 + n
    const parts = [target, frame, lens]
    if (useDesk && ['left', 'right'].includes(source)) parts.push(source)
    assert.equal(link.hash, '#' + parts.join('/'))
    assert.equal(link.search, '?player=' + engine)
  } else {
    const frame = leviathan ? n : n - visits[visit] + 720
    const player = search.get('player')
    const next = engines.includes(player) ? player : 'native'
    assert.equal(link.hash, '#' + [visit, frame, lens, next].join('/'))
    assert.equal(link.search, desk ? '?desk=' + (panel || 'panorama') : '')
  }
}
function verify(e, chapter, lens, stem, shot, n, paused = true, panel = '') {
  const { el, video, w } = e
  const engine = evening ? stem.split('-')[2] : ''
  checkTake(e, chapter, lens, engine, n, panel)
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
  assert.equal(!!visit, timeline && present('Twenty minutes.html'))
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
      '#' + [chapter, n, lens, engine || panel].filter((x) => x !== '').join('/'),
    )
  assert.equal(el('panels').hidden, !pair)
  assert.equal(el('skyKey').hidden, !matched)
  assert.equal(
    w.document.body.classList.contains('single'),
    uhd || stillness || desk || !!panel,
  )
  assert.equal(
    w.document.body.classList.contains('portrait'),
    portrait || (desk && panel === 'right'),
  )
  assert.equal(el('players').hidden, !evening)
  if (evening) {
    assert.equal(shot.at, 1810528 + (visits[chapter] - 720) / 60)
    assert.equal(shot.cue, lens === 'flight' ? 'answer' : 'lookout')
    assert.equal(shot.locked, lens === 'shore')
    assert.equal(shot.frames, 1440)
    assert.equal(shot.exposures, undefined)
    assert.equal(el('steps').children.length, 5)
    assert.equal(el('players').children.length, 3)
    const active = el('players').querySelectorAll('[aria-pressed=true]')
    assert.equal(active.length, 1)
    assert.equal(active[0].textContent.toLowerCase(), engine)
    assert(el('info').textContent.startsWith(active[0].textContent + ' · Vulkan'))
  }
  if (answer || leviathan) {
    assert.equal(shot.at, leviathan ? 1811238.7 : 1810528)
    assert.equal(shot.frames, leviathan ? 1440 : 9600)
    assert.equal(shot.cue, lens === 'flight' ? 'answer' : 'lookout')
    assert.equal(shot.locked, lens === 'shore')
    assert.equal(shot.shutter, 126)
    assert.equal(el('cameras').children.length, 2)
    assert.equal(el('steps').children.length, leviathan ? 5 : 7)
    if (leviathan) {
      assert.equal(shot.exposures, 64)
      for (const title of [names.answer, names['answer-desk']]) {
        const file = title + '.html'
        const link = [...el('related').querySelectorAll('a')].find(
          (a) => fileURLToPath(a.href) === path.resolve(folder, file),
        )
        assert.equal(!!link, present(file))
        if (link) assert.equal(link.hash, '#answer/0/' + lens)
      }
    }
  }
  if (awakening || follow) {
    assert.equal(shot.at, 386529.55)
    if (follow) {
      assert.equal(shot.cue, { glint: 'catchlight', brow: 'gaze', wide: '', shore: '' }[lens])
      assert.equal(shot.locked, lens === 'shore')
      assert.equal(shot.frames, 1920)
      assert.equal(shot.exposures, undefined)
      assert.equal(shot.sampling, undefined)
      assert.equal(el('cameras').children.length, 4)
      assert.equal(el('steps').children.length, 7)
    } else assert.equal(shot.cue, lens === 'shore' ? 'lookout' : '')
  }
  if (awakening || follow || answer || leviathan || evening) {
    assert.deepEqual([shot.width, shot.height], desk ? [3424, 2560] : [3840, 1600])
    assert.equal(shot.moment, 0)
    assert.equal(el('desk').hidden, !desk || !!panel)
    if (desk) {
      assert.deepEqual(shot.panels, [
        [0, 1480, 1920, 1080],
        [1984, 0, 1440, 2560],
      ])
      assert.deepEqual(
        [...el('panels').children].map((x) => x.textContent),
        ['Both screens', 'Landscape', 'Portrait'],
      )
    }
  }
  if (stillness)
    assert.deepEqual([shot.width, shot.height], portrait ? [2160, 3840] : [3840, 2160])
  if (uhd) assert.deepEqual([shot.width, shot.height], [3840, 2160])
  if (el('companion').hidden) {
    assert(!other || !present(otherFile))
  } else {
    assert(other && present(otherFile))
    assert.equal(el('companion').textContent, sideLabel + ' ↗')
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
    if (shot.locked) keys.push('locked')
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
    const dims = [shot.width, shot.height, shot.width, shot.height]
    assert.deepEqual(
      clock.options.portrait,
      shot.portrait_area.map((x, i) => x / dims[i]),
    )
    if (desk) {
      const value = (k) => Number.parseFloat(w.document.body.style.getPropertyValue('--' + k))
      const [x, y, width, height] = crop
      assert.equal(value('offset'), (-100 * x) / width || 0)
      assert.equal(value('offset-y'), (-100 * y) / height || 0)
      assert.equal(value('coverage'), (100 * shot.width) / width)
      assert.equal(value('coverage-y'), (100 * shot.height) / height)
    }
  } else {
    assert.deepEqual(
      clock.options.wall,
      portrait ? [...crop, shot.width, shot.height] : undefined,
    )
    assert.equal(clock.options.portrait, undefined)
  }
  assert.equal(Boolean(clock.options.cue), Boolean(shot.cue))
  if (follow || ((answer || leviathan || evening) && !shot.locked))
    assert.equal(clock.options.cue?.observe, shot.cue || undefined)
  if ((answer || leviathan || evening) && shot.locked)
    assert.equal(clock.options.cue.watch.lookout, 0)
  assert.equal(clock.options.locked, shot.locked)
  assert.equal(clock.options.natural, Boolean(shot.natural))
  assert.equal(Boolean(shot.natural), chapter === 'open')
  const following = long
    ? [20505, 30629, 43795, 55295, 67351]
    : answer
      ? [19776, 32408, 43362, 58340, 68494]
      : []
  const later = [...el('later').children]
  assert.equal(el('beyond').hidden, !following.length)
  assert.equal(later.length, following.length)
  const pass = answer ? 'The Leviathan.html' : 'The Stillness.html'
  assert.equal(el('crossing').hidden, !following.length || !present(pass))
  if (!el('crossing').hidden) {
    assert.equal(fileURLToPath(el('pass').href), path.resolve(folder, pass))
    const key = answer ? 'leviathan' : shot.natural ? 'open' : 'still'
    assert.equal(el('pass').hash, '#' + [key, 0, lens].join('/'))
    const label = answer ? 'The Leviathan' : shot.natural ? 'Open Sky' : 'The Stillness'
    assert(el('pass').textContent.includes(label))
  }
  for (const [i, link] of later.entries()) {
    const name = stem + '-' + following[i]
    assert(link.querySelector('img').src.endsWith('/thumbs/' + name + '.webp'))
    assert(present('thumbs/' + name + '.webp') && present('stills/' + name + '.png'))
    if (answer && i === 2) assert(link.textContent.includes('The Leviathan'))
    if (long && i === 3) assert.equal(link.textContent.includes('The Passage'), !shot.natural)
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
  if (iris) {
    assert(el('command').hidden)
    assert(el('info').textContent.startsWith('OpenGL · EGL'))
    assert.equal(el('spec').textContent, 'One third speed  ·  10 seconds of flight')
    assert.equal(el('cameras').children.length, 3)
    assert.equal(el('steps').children.length, 7)
    checks++
    return
  }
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
        if (panel) assert.equal(arg('panel-size'), crop.slice(2).join('x'))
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
    const player = evening ? '/' + stem.split('-')[2] : ''
    const e = context('#' + chapter + '/0/' + lens + player, false, feedback)
    const { meta, w, key, el, go, video } = e
    meta()
    const test = (n, paused) => verify(e, chapter, lens, stem, shot, n, paused)
    test(0)
    if (evening) {
      go(720)
      for (const [i, target] of engines.entries()) {
        key(String(i + 1))
        meta()
        const name = 'evening-' + chapter + '-' + target + (lens === 'shore' ? '-shore' : '')
        verify(e, chapter, lens, name, read(name), 720)
        assert(el('poster').src.endsWith('/' + name + '-720.png'))
      }
      el('players').children[engines.indexOf(player.slice(1))].click()
      meta()
      test(720)
    }
    if (answer || leviathan) {
      const other = shots.find(([, key]) => key !== lens)
      const marks = leviathan
        ? [0, 360, 720, 1038, 1362]
        : [
            383, 384, 610, 1104, 1647, 1823, 1824, 3400, 7268, 7269, 7800, 7989, 8070, 8071,
            8708, 8709,
          ]
      for (const n of marks) {
        go(n)
        key('c')
        meta()
        verify(e, ...other, read(other[2]), n)
        key('c')
        meta()
        test(n)
      }
      for (const n of (shot.sampling || []).flatMap(([a, b]) => [a - 1, a, b - 1, b])) {
        go(n)
        test(n)
      }
    }
    if (follow) {
      go(922)
      key('s')
      test(922)
      for (const n of [95, 96, 300, 1320, 1535, 1536]) {
        go(n)
        test(n)
      }
    }
    if (matched) {
      assert.equal(shot.frames, awakening ? 1920 : stillness ? 1440 : 10800)
      const anchor = awakening ? 840 : stillness ? 720 : 8174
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
      const stops = awakening
        ? [839, 840, 841, 921, 922, 923]
        : stillness
          ? [719, 720, 721]
          : [2999, 3000, 8174]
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
      const lenses = el('cameras').children.length
      for (let i = 0; i < lenses; i++) {
        key('c')
        meta()
        assert.equal(el('scene').dataset.panel, 'left')
      }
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
if (evening) {
  for (const origin of ['left', 'right', 'panorama', 'unknown']) {
    const e = context('?desk=' + origin + '#answer/720/shore/godot', false, true)
    e.meta()
    const stem = 'evening-answer-godot-shore'
    verify(e, 'answer', 'shore', stem, read(stem), 720)
    e.w.close()
  }
}
if (answer || leviathan) {
  for (const player of ['unreal', 'unknown']) {
    const [chapter, lens, stem] = shots[0]
    const n = leviathan ? 1383 : 8070
    const panel = desk ? 'right' : ''
    const route = [chapter, n, lens, panel].filter(Boolean).join('/')
    const e = context('?player=' + player + '#' + route, false, true)
    e.meta()
    verify(e, chapter, lens, stem, read(stem), n, true, panel)
    e.w.close()
  }
}
function replayLinks() {
  const first = shots[0][0]
  if (evening)
    return [
      ['', true, '#arrival/0/shore/native'],
      ['#breach/720/flight/unreal', true, '#breach/720/flight/unreal'],
      ['#still/9999/shore/godot', false, '#still/1439/shore/godot'],
      ['#answer/720/flight/other', false, '#answer/720/flight/native'],
    ]
  const shore = ['', true, '#' + first + '/0/shore']
  if (answer)
    return [
      shore,
      ['#answer/7989/flight', true, '#answer/7989/flight'],
      ['#answer/1104/shore', false, '#answer/1104/shore'],
      ['#unknown/610/other', false, '#answer/610/flight'],
      ['#answer/9600/flight/right', false, '#answer/9599/flight' + (desk ? '/right' : '')],
    ]
  if (leviathan)
    return [
      shore,
      ['#leviathan/720/flight', true, '#leviathan/720/flight'],
      ['#leviathan/1440/shore/right', false, '#leviathan/1439/shore'],
    ]
  if (follow)
    return [
      shore,
      ['#turn/720/glint', true, '#turn/720/glint'],
      ['#unknown/966/detail', false, '#turn/966/glint'],
      ['#turn/1960/brow/right', false, '#turn/1919/brow' + (desk ? '/right' : '')],
    ]
  if (iris)
    return [
      shore,
      ['#turn/720/glint', true, '#turn/720/glint'],
      ['#unknown/966/detail', false, '#turn/966/brow'],
      ['#turn/1800/shore', false, '#turn/1799/shore'],
    ]
  if (matched) {
    const last = awakening ? 1920 : stillness ? 1440 : 10800
    const peak = awakening ? 922 : stillness ? 720 : 8174
    const side = long ? '/left' : '/right'
    const quiet = '#open/' + peak + '/shore'
    return [
      shore,
      [quiet + side, false, quiet + (pair ? side : '')],
      ['#' + first + '/' + last + '/flight', true, '#' + first + '/' + (last - 1) + '/flight'],
    ]
  }
  const unknown = ['#unknown/10/deep', false, '#' + first + '/10/flight']
  const past =
    programme === 'witness'
      ? ['#stroke/9000/detail', true, '#stroke/899/detail']
      : ['#moon/8888/flight', true, '#moon/2999/flight']
  return [shore, unknown, past]
}
const links = replayLinks()
const moonKey = shots.some(([chapter]) => chapter === 'moon') ? 'moon' : shots[0][0]
links.push([
  '#moon/1419/shore/right',
  false,
  '#' + moonKey + '/1419/shore' + (pair ? '/right' : evening ? '/native' : ''),
])
if (pair && !desk) links.push(['#return/112/flight/centre', false, '#return/112/flight'])
for (const [hash, reduced, expected] of links) {
  const e = context(hash, reduced, true)
  e.meta()
  assert.equal(e.w.location.hash, expected)
  e.w.close()
}
if (timeline && present('Twenty minutes.html')) {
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
