import { JSDOM, VirtualConsole } from 'jsdom'
import { pathToFileURL, fileURLToPath } from 'node:url'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

const { transport } = await import(pathToFileURL(path.resolve('../../../worlds/fjord/source/river/transport.mjs')))
const root = process.argv[2]
const src = path.join(root, 'Sightlines.html')
const { sizes } = JSON.parse(fs.readFileSync(path.join(root, 'displays/world/frames.json')))
const errors = [],
  vc = new VirtualConsole()
vc.on('jsdomError', (e) => errors.push(e.message))
const { window: w } = new JSDOM(fs.readFileSync(src, 'utf8'), {
  url: pathToFileURL(src).href,
  virtualConsole: vc,
  runScripts: 'outside-only',
})
const id = (k) => w.document.getElementById(k)
const play = fs.existsSync(path.join(root, 'Fly')) ? './Fly' : '"$PLAYER" --pack "$PACK" --adaptive'
const save = fs.existsSync(path.join(root, 'Capture'))
  ? './Capture still'
  : '"$PLAYER" still --pack "$PACK"'
const live = fs.existsSync(path.join(root, 'The Fjord.html'))
const { fit } = w.eval(w.document.scripts[0].textContent + ';({fit})')
const pick = (key, v) => {
  id(key).value = v
  id(key).onchange()
}
const panels = {
  bezel: [
    [3840, 2160],
    [2560, 1440],
  ],
  uneven: [
    [3840, 2160],
    [1080, 1920],
  ],
  triple: [
    [1920, 1080],
    [3840, 2160],
    [1920, 1080],
  ],
  stacked: [
    [3840, 2160],
    [2560, 1440],
  ],
  dual: [
    [3840, 2160],
    [3840, 2160],
  ],
}
const stops = {
  climb: [387108, 1080],
  wings: [387108, 1466],
  feather: [387108, 2415],
  face: [358914, 1331],
  pines: [358914, 7740],
}
const crop = ([x, y, a, b]) => a + 'x' + b + '+' + x + '+' + y
const link = (key, box, start, locked) => {
  assert.equal(id(key).hidden, !live)
  if (!live) return
  assert(fs.existsSync(fileURLToPath(id(key).href)))
  const opts = new URLSearchParams(new URL(id(key).href).hash.slice(1))
  const flight = transport(opts, false, 1e9)
  assert.equal(flight.options.locked, locked)
  assert(Math.abs(flight.current(1e9) - start) < 1e-6)
  assert.deepEqual(flight.options.wall, box)
}
let count = 0
for (const [tag, outputs] of Object.entries(panels)) {
  pick('example', tag)
  const { size, panels: rects } = sizes[tag]
  const setup = ' --size ' + size.join('x') + ' --panels '
  const base = play + ' --span' + setup + rects.map(crop).join(',')
  assert.equal(id('play').textContent, base)
  id('instant').click()
  for (const [key, [start, frame]] of Object.entries(stops)) {
    pick('scene', key)
    const clock = ' --moment ' + start + ' --at ' + frame / 60 + ' --seed 9801'
    for (const fixed of [false, true]) {
      const suffix = fixed ? '-shore' : ''
      const when = clock + (fixed ? ' --locked' : '')
      const png = key + '-' + tag + suffix + '.png'
      assert(!id('photo').hidden)
      assert.equal(id('photo').getAttribute('src'), 'displays/world/' + png)
      assert(fs.existsSync(fileURLToPath(id('photo').src)))
      assert.equal(id('play').textContent, base + when)
      link('full', [0, 0, ...size, ...size], start + frame / 60, fixed)
      for (const [i, resolution] of outputs.entries()) {
        id('mask').children[i].click()
        const still =
          save +
          when +
          setup +
          crop(rects[i]) +
          ' --panel-size ' +
          resolution.join('x') +
          ' --output ' +
          key +
          suffix +
          '-panel-' +
          (i + 1) +
          '.png'
        assert.equal(id('save').textContent, still)
        link('live', [...rects[i], ...size], start + frame / 60, fixed)
        count++
      }
      id('shore').click()
    }
  }
  id('instant').click()
  id('grid').click()
  assert(id('photo').hidden)
  assert.equal(id('sheets').children.length, outputs.length)
  id('grid').click()
}
assert.equal(count, 110)
pick('example', 'bezel')
function enter(i, n, value) {
  const el = id('desk').children[i].querySelectorAll('input')[n]
  el.value = value
  el.oninput()
}
for (const [column, value] of [
  [0, 0],
  [0, 1.5],
  [1, 1e6],
  [2, ''],
  [3, 0],
  [3, ''],
  [4, ''],
  [3, -50001],
]) {
  id('reset').click()
  enter(1, column, value)
  assert(id('recipes').hidden)
  assert(id('fail').textContent)
  for (const n of ['play', 'save']) assert(!id(n).textContent)
  for (const n of ['live', 'full']) assert(!id(n).hasAttribute('href'))
}
id('reset').click()
enter(0, 3, -4)
enter(1, 4, -45)
assert.equal(
  id('play').textContent,
  play + ' --span --size 7770x2448 --panels 3840x2160+0+288,3840x2160+3930+0'
)
assert(id('photo').hidden)
for (let i = 2; i < 8; i++) id('add').click()
assert.equal(id('desk').children.length, 8)
assert(id('add').disabled)
assert.match(id('where').textContent, /limit/)
for (let i = 7; i > 0; i--) id('desk').children[i].lastElementChild.click()
assert.equal(id('desk').children.length, 1)
assert(id('desk').children[0].lastElementChild.disabled)
assert.equal(id('fail').textContent, '')
const close = (n, expected) => assert(Math.abs(n - expected) < 0.50001)
for (let i = 1; i <= 1000; i++) {
  let left = -10000
  const rows = Array.from({ length: (i % 8) + 1 }, (_, k) => {
    const width = 209 + (((k + 1) * i * 13) % 519) / 1.17
    const col = [i % 3 === 0 ? 7680 : 2560, k % 2 === 0 ? 2160 : 1440, width, left, k * 14.25 - 16]
    left += width + 3.123
    return col
  })
  const {
    extent: [W, H],
    rects,
    scale,
  } = fit(rows)
  assert(W <= 16384 && H <= 16384 && W * H <= 48000000)
  for (const [j, [w, h, mm, x, y]] of rows.entries()) {
    const [a, b, c, d] = rects[j]
    assert(c > 0 && d > 0 && a >= 0 && b >= 0 && a + c <= W && b + d <= H)
    if (j) assert(a >= rects[j - 1][0] + rects[j - 1][2])
    close(a, (x + 10000) * scale)
    close(b, (y + 16) * scale)
    close(a + c, (x + mm + 10000) * scale)
    close(b + d, (y + (mm * h) / w + 16) * scale)
  }
}
assert.deepEqual(errors, [])
w.close()
console.log(count, 'panel commands and 1000 custom layouts checked')
