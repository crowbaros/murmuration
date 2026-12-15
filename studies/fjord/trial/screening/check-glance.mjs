import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { JSDOM } from 'jsdom'

const root = path.resolve(process.argv[2])
const file = path.join(root, 'The glance.html')
const source = fs.readFileSync(file, 'utf8')
const { tracks, turn, size } = JSON.parse(fs.readFileSync(path.join(root, 'profiles.json')))
for (const reduced of [false, true]) {
  const { window: w } = new JSDOM(source, {
    url: pathToFileURL(file).href,
    runScripts: 'outside-only',
    pretendToBeVisual: true,
  })
  const id = (key) => w.document.getElementById(key)
  w.matchMedia = () => ({ matches: reduced })
  w.eval(w.document.scripts[0].textContent)
  assert.equal(id(reduced ? 'sweep' : 'moon').getAttribute('aria-pressed'), 'true')
  for (const [key, { shot, positions }] of Object.entries(tracks)) {
    id(key).click()
    const frames = new Set()
    for (let i = 0; i < shot.frames; i++) {
      id('time').value = i
      id('time').dispatchEvent(new w.Event('input'))
      const frame = id('crops').getAttribute('src')
      assert.ok(frame.startsWith('data:image/webp;base64,'))
      frames.add(frame)
      assert.equal(id('where').value, String(i + 1).padStart(2, '0') + ' / 96')
    }
    assert.equal(frames.size, shot.frames)
    id('whole').click()
    assert.ok(id('detail').hidden && !id('wide').hidden)
    assert.equal(id('time').value, String(turn))
    assert.ok(id('location').hidden)
    id('find').click()
    assert.ok(!id('location').hidden)
    const style = id('location').style
    const box = [style.left, style.top, style.width, style.height]
    const pixels = box.map((percent, i) =>
      Math.round((parseFloat(percent) * [shot.width, shot.height][i % 2]) / 100)
    )
    assert.deepEqual(pixels, [...positions[turn], ...size])
    id('whole').click()
    id('strip').firstChild.click()
    assert.equal(id('time').value, '0')
    id('mark').click()
    assert.equal(id('time').value, String(turn))
    id('motion').click()
    assert.equal(id('time').value, '0')
    id('motion').click()
    assert.equal(id('motion').textContent, 'Play ¼×')
    for (const a of w.document.links) assert.ok(fs.statSync(fileURLToPath(a.href)).size > 0)
  }
  w.close()
}
console.log('Two profiles, both motion preferences, crops and full views checked')
