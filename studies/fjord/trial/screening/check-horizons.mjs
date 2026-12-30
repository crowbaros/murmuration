import { JSDOM, VirtualConsole } from 'jsdom'
import { pathToFileURL, fileURLToPath } from 'node:url'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const { transport } = await import(pathToFileURL(path.resolve('../../../worlds/fjord/source/river/transport.mjs')))
const sunset = process.argv.includes('--sunset')
const srcfile = path.join(process.argv[2], sunset ? 'Sunset Horizons.html' : 'Horizons.html')
const opening = sunset ? '#look/triple' : '#wings/triple'
const read = fs.readFileSync(srcfile, 'utf8')
const root = process.argv[2]
const films = process.argv.includes('--films')
const capture = fs.existsSync(path.join(root, 'Capture'))
const live = fs.existsSync(path.join(root, 'The Fjord.html'))
const collection = sunset ? 'answer' : 'world'
const { sizes } = JSON.parse(
  fs.readFileSync(path.join(root, 'displays', collection, 'frames.json'))
)
const controls = sunset
  ? Object.fromEntries(Object.entries(sizes).map(([id, s]) => [id, [...s.size, s.panels.length]]))
  : {
      portrait: [1440, 2560, 0],
      uhd: [3840, 2160, 0],
      wide: [3440, 1440, 0],
      super: [5120, 1440, 0],
      eight: [7680, 4320, 0],
      dual: [7680, 2160, 2],
      triple: [11520, 2160, 3],
      bezel: [7744, 2160, 2],
      uneven: [5336, 2560, 2],
      stacked: [3840, 4320, 2],
    }
const scenes = sunset
  ? { look: ['answer', 1104], answer: ['answer', 7989] }
  : {
      climb: ['current', 1080],
      wings: ['current', 1466],
      feather: ['current', 2415],
      face: ['pines', 1331],
      pines: ['pines', 7740],
    }
const errors = [],
  vc = new VirtualConsole()
vc.on('jsdomError', (e) => errors.push(e.message))
let n = 0
const made = new Set()
for (const [ww, hh, dpr] of [
  [1200, 600, 1],
  [358, 290, 2],
  [1876, 911, 1.5],
]) {
  const { window: w } = new JSDOM(read, {
    url: pathToFileURL(srcfile).href,
    virtualConsole: vc,
    runScripts: 'outside-only',
    beforeParse(w) {
      w.matchMedia = () => ({ matches: false })
      Object.defineProperty(w, 'devicePixelRatio', {
        get() {
          return dpr
        },
      })
      Object.defineProperty(w.HTMLElement.prototype, 'clientWidth', {
        get() {
          return ww
        },
      })
      Object.defineProperty(w.HTMLElement.prototype, 'clientHeight', {
        get() {
          return hh
        },
      })
    },
  })
  w.eval(w.document.scripts[0].textContent)
  const doc = w.document,
    id = (k) => doc.getElementById(k),
    emit = (k) =>
      doc.dispatchEvent(
        new w.KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true })
      ),
    press = (k) => id(k).getAttribute('aria-pressed') === 'true'
  const checkLink = (k) => {
    const url = new URL(id(k).href)
    assert(fs.existsSync(fileURLToPath(url)), k)
    return url
  }
  assert.equal(w.location.hash, opening)
  const v = id('view')
  v.setPointerCapture = () => {}
  function click(x, y) {
    const a = { pointerId: 1, isPrimary: true, button: 0, clientX: x, clientY: y }
    v.onpointerdown(a)
    v.onpointerup(a)
  }
  const centre = () => [v.scrollLeft, v.scrollTop]
  click(ww * 0.65, hh * 0.5)
  assert.equal(v.dataset.zoom, 'true')
  assert(
    Math.abs(centre()[0] - ((11520 * 0.65) / dpr - ww * 0.5)) < 0.1,
    'clicked point not preserved at actual pixels'
  )
  assert(
    Math.abs(centre()[1] - ((2160 * 0.5) / dpr - hh * 0.5)) < 0.1,
    'vertical centre not preserved'
  )
  const coords = centre()
  id('shore').click()
  assert(Math.abs(centre()[0] - coords[0]) < 0.01 && Math.abs(centre()[1] - coords[1]) < 0.01)
  emit('z')
  assert.equal(v.dataset.zoom, 'false')
  emit('c')
  assert(!press('shore'))
  for (const [key, [name, frame]] of Object.entries(scenes)) {
    id(key).click()
    assert(press(key))
    for (const [tag, [width, height, count]] of Object.entries(controls)) {
      id('size').value = tag
      id('size').dispatchEvent(new w.Event('change'))
      assert.equal(id('views').children.length, count ? count + 1 : 0)
      assert.equal(id('edges').hidden, !count)
      for (const fixed of [false, true]) {
        id(fixed ? 'shore' : 'drift').click()
        const file = key + '-' + tag + (fixed ? '-shore' : '') + '.png'
        assert(id('image').src.endsWith('/' + file))
        made.add(file)
        assert.equal(id('image').src, checkLink('png').href)
        assert.equal(id('live').hidden, !live)
        assert.equal(id('film').hidden, !films)
        if (films) {
          const suffix = fixed ? '/shore' : sunset ? '/flight' : ''
          assert.equal(checkLink('film').hash, '#' + name + '/' + frame + suffix)
        }
        for (let i = 0; i <= count; i++) {
          if (count) id('views').children[i].click()
          const hash = '#' + key + '/' + tag + (fixed ? '/shore' : '') + (i ? '/' + i : '')
          assert.equal(w.location.hash, hash)
          const layout = sizes[tag]
          const [x, y, a, b] = i ? layout.panels[i - 1] : [0, 0, width, height]
          assert.equal(id('when').textContent, a + ' × ' + b)
          const program = capture ? './Capture' : '"$PLAYER"'
          const scene = sunset ? 0 : name === 'current' ? 387108 : 358914
          const at = (sunset ? 1810528 : 0) + frame / 60
          const anchor = layout.portrait
          const bounds = anchor
            ? anchor[2] + 'x' + anchor[3] + '+' + anchor[0] + '+' + anchor[1]
            : ''
          const cmd = id('capture').textContent
          const filename = file.slice(0, -4) + (i ? '-panel-' + i : '') + '.png'
          const boxes = i ? [layout.panels[i - 1]] : layout.panels
          const list = boxes.map(([u, v, dx, dy]) => dx + 'x' + dy + '+' + u + '+' + v).join(',')
          assert.equal(
            cmd,
            program +
              ' still' +
              (capture ? '' : ' --pack "$PACK"') +
              ' --moment ' +
              scene +
              ' --at ' +
              at +
              ' --seed 9801 --size ' +
              width +
              'x' +
              height +
              (sunset ? ' --cue ' + (fixed ? 'lookout' : 'answer') : '') +
              (fixed ? ' --locked' : '') +
              (anchor ? ' --portrait-area ' + bounds : '') +
              (list ? ' --panels ' + list : '') +
              (i ? ' --panel-size ' + a + 'x' + b : '') +
              ' --output ' +
              filename
          )
          assert.equal(id('setup').hidden, capture)
          if (live) {
            const url = checkLink('live')
            const q = new URLSearchParams(url.hash.slice(1))
            const flight = transport(q, false, 1797400000)
            assert.equal(flight.options.locked, fixed)
            if (sunset) {
              assert.equal(flight.options.cue.observe, fixed ? undefined : 'answer')
              assert.equal(Boolean(flight.options.cue.watch), fixed)
              const panel = anchor?.map((v, k) => v / (k % 2 ? height : width))
              assert.deepEqual(flight.options.portrait, panel)
            }
            const expected = scene + at
            assert(Math.abs(flight.current(1797400000) - expected) < 1e-6)
            assert.deepEqual(flight.options.wall, [x, y, a, b, width, height])
          }
          if (i && tag === 'triple') assert.deepEqual([x, y, a, b], [(i - 1) * 3840, 0, 3840, 2160])
          if (tag === 'stacked' && i === 2) assert.equal(y, 2160)
          if (tag === 'bezel' && i === 2) assert.equal(x, 3904)
          if (tag === 'uneven' && i === 2) assert.deepEqual([x, y, a, b], [3896, 0, 1440, 2560])
          const sw = parseFloat(id('window').style.width),
            sh = parseFloat(id('window').style.height)
          assert(sw <= ww + 0.001 && sh <= hh + 0.001)
          assert(Math.abs(sw / sh - a / b) < 0.0001)
          id('fit').click()
          assert(press('fit'))
          for (const [prop, value] of Object.entries({ width, height, left: -x, top: -y })) {
            assert(Math.abs(parseFloat(id('image').style[prop]) - value / dpr) < 0.01)
          }
          if (count) {
            id('edges').click()
            assert(!id('outlines').hidden)
            assert.equal(id('outlines').children.length, i === 0 ? count : 1)
            emit('j')
            assert(id('outlines').hidden)
          }
          emit('z')
          n++
        }
      }
    }
  }
  const bookmarks = sunset
    ? ['#answer/odd4k/shore/2', '#look/desk/1', '#answer/wall/shore/4']
    : ['#feather/triple/shore/2', '#wings/bezel/2', '#pines/uneven/shore']
  for (const token of bookmarks) {
    w.location.hash = token
    w.dispatchEvent(new w.HashChangeEvent('hashchange'))
    assert.equal(w.location.hash, token)
  }
  w.location.hash = sunset ? '#answer/triple/9' : '#pines/triple/9'
  w.dispatchEvent(new w.HashChangeEvent('hashchange'))
  assert.equal(w.location.hash, opening)
  assert.deepEqual(errors, [])
  w.close()
}
assert.equal(made.size, sunset ? 112 : 100)
console.log(
  'Checked',
  n,
  'camera, panel and layout combinations, all',
  made.size,
  'images, zoom, keyboard and available links'
)
