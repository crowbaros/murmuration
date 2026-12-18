import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL, fileURLToPath } from 'node:url'
import { JSDOM } from 'jsdom'

const root = path.resolve(process.argv[2])
const file = path.join(root, 'Twenty minutes.html')
const source = fs.readFileSync(file, 'utf8')
const moments = [1515, 8174, 20505, 30629, 43795, 55295, 67351]
const live = fs.existsSync(path.join(root, 'The Fjord.html'))
function show(fragment) {
  const { window: w } = new JSDOM(source, {
    url: pathToFileURL(file).href + fragment,
    runScripts: 'outside-only',
    pretendToBeVisual: true,
  })
  const chart = w.document.getElementById('chart')
  Object.defineProperties(chart, { clientWidth: { value: 720 }, clientHeight: { value: 170 } })
  chart.getContext = () => new Proxy({}, { get: () => () => {} })
  w.ResizeObserver = class {
    observe() {}
  }
  w.matchMedia = () => ({ addEventListener() {} })
  w.eval(w.document.scripts[0].textContent)
  return w
}
const w = show('#open/8174/poses')
const id = (k) => w.document.getElementById(k)
const key = (el, k) =>
  el.dispatchEvent(new w.KeyboardEvent('keydown', { key: k, bubbles: true }))
const image = (el) => {
  const p = fileURLToPath(el.src)
  assert(p.startsWith(root + path.sep) && fs.statSync(p).size > 10)
}
function check(n, quiet, mark) {
  assert.equal(id('free').getAttribute('aria-pressed'), String(quiet))
  assert.equal(+id('cursor').value, Math.floor(n / 600))
  assert.equal(id('image').alt, id('caption').textContent)
  assert(id('image').alt.length > 12)
  image(id('image'))
  assert(fs.existsSync(fileURLToPath(id('still').href)))
  const crossing = n >= 66631 && n < 68071
  const available = (name) => fs.existsSync(path.join(root, name))
  const late = ['The Stillness.html', 'The Stillness Portrait.html'].filter(available)
  const linked = crossing && late.length > 0
  const films = linked
    ? late
    : ['The Long Return.html', 'The Long Return 4K.html'].filter(available)
  const links = Array.from(id('films').children)
  assert.equal(links.length, films.length)
  for (const [i, a] of links.entries()) {
    const chapter = quiet ? 'open' : linked ? 'still' : 'return'
    const frame = linked ? n - 66631 : n < 10800 ? n : 0
    assert.equal(fileURLToPath(a.href), path.join(root, films[i]))
    assert.equal(a.search, ['', '?metric=poses', '?metric=gap'][+id('metric').value])
    assert.equal(a.hash, '#' + [chapter, frame].join('/'))
    assert(a.textContent.endsWith(linked || n < 10800 ? id('when').textContent : 'from start'))
  }
  assert.equal(!!id('launch'), live)
  assert.equal(!!id('shore'), live)
  if (live)
    for (const side of ['launch', 'shore']) {
      const a = id(side),
        fields = new URLSearchParams(a.hash.slice(1))
      assert.equal(path.basename(fileURLToPath(a.href)), 'The Fjord.html')
      assert.equal(fields.has('natural'), quiet)
      assert.equal(fields.has('locked'), side === 'shore')
      assert.equal(fields.has('lookout'), side === 'shore')
      assert.equal(fields.get('portrait'), mark ? '0,0,1920,1080' : '0,0,3840,2160')
      assert(Math.abs(Number(fields.get('from')) - (267 + n / 60 - (mark ? 12 : 0))) < 1e-7)
    }
  const label = id('cursor').getAttribute('aria-valuetext')
  assert(label.includes(id('slice').textContent))
  assert(!/NaN|Infinity/.test(label))
  assert(label.includes(id('fast').textContent))
  assert(label.includes(id('slow').textContent))
}
assert.equal(+id('metric').value, 1)
check(8174, true, true)
for (const quiet of [false, true]) {
  id(quiet ? 'free' : 'following').click()
  for (const [i, n] of moments.entries()) {
    const card = id('gallery').children[i]
    card.click()
    assert.equal(card.getAttribute('aria-current'), 'true')
    image(card.querySelector('img'))
    check(n, quiet, true)
  }
  const first = id('gallery').firstElementChild
  key(first, 'Home')
  check(1515, quiet, true)
  key(first, 'ArrowRight')
  check(8174, quiet, true)
  for (const [metric, anchor] of ['power', 'poses', 'gap'].entries()) {
    id('metric').value = metric
    id('metric').dispatchEvent(new w.Event('change'))
    for (const link of id('films').children)
      assert.equal(link.search, metric ? '?metric=' + anchor : '')
    for (let step = 0; step < 120; step++) {
      const n = step * 600 + 300
      id('cursor').value = step
      id('cursor').dispatchEvent(new w.Event('input'))
      check(n, quiet, false)
      if (step % 30 === 0 || step === 119) {
        id('cursor').dispatchEvent(new w.Event('change'))
        assert.equal(
          w.location.hash,
          '#' + (quiet ? 'open' : 'return') + '/' + n + '/' + anchor,
        )
      }
    }
  }
  key(w.document, 's')
  check(71700, !quiet, false)
}
w.close()
for (const [hash, name] of [
  ['#return/300/gap', 'The first headland'],
  ['#open/67351/power', 'The crossing'],
  ['#open/1/poses', 'The Stillness'],
  ['#return/NaN/pose', 'The Stillness'],
]) {
  const win = show(hash)
  assert.equal(win.document.getElementById('name').textContent, name)
  win.close()
}
console.log('14 marked views, 720 measurements, both skies, camera links and bookmarks')
