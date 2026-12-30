import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { JSDOM, VirtualConsole } from 'jsdom'

const { transport } = await import(pathToFileURL(path.resolve('../../../worlds/fjord/source/river/transport.mjs')))
const root = process.argv[2]
const file = pathToFileURL(path.resolve(root, 'The Almanac.html'))
const html = fs.readFileSync(file, 'utf8')
const { schedule } = JSON.parse(fs.readFileSync(path.join(root, 'almanac', 'index.json')))
const live = fs.existsSync(path.join(root, 'The Fjord.html'))
let positions = 0

function open(hash, reduced) {
  const log = new VirtualConsole()
  log.on('jsdomError', (error) => {
    throw error
  })
  const { window } = new JSDOM(html, {
    url: file + hash,
    virtualConsole: log,
    runScripts: 'dangerously',
    beforeParse(win) {
      win.matchMedia = () => ({ matches: reduced })
    },
  })
  const el = (id) => window.document.getElementById(id)
  const click = (id) => el(id).click()
  const key = (name) => window.dispatchEvent(new window.KeyboardEvent('keydown', { key: name }))
  function check(n, mark, fixed) {
    window.dispatchEvent(new window.HashChangeEvent('hashchange'))
    const pair = schedule.pairs[n]
    const camera = fixed ? 'shore' : 'flight'
    const name = path.resolve(root, 'almanac', [pair.index, mark, camera].join('-'))
    for (const id of [camera, 'day-' + pair.index, mark]) {
      assert.equal(el(id).getAttribute('aria-pressed'), 'true')
    }
    assert.equal(window.document.querySelectorAll('[aria-pressed=true]').length, 3)
    assert.equal(fileURLToPath(el('png').href), name + '.png')
    assert.equal(el('png').href, el('plate').href)
    assert.equal(fileURLToPath(el('picture').src), name + '.webp')
    assert.ok(fs.statSync(name + '.png').size)
    assert.ok(fs.statSync(name + '.webp').size)
    assert.equal(el('watch').hidden, !live)
    if (live) {
      for (const [id, target] of [
        ['now', pair[mark] / schedule.rate],
        ['start', pair.start],
      ]) {
        const href = new URL(el(id).href)
        assert.equal(fileURLToPath(href), path.resolve(root, 'The Fjord.html'))
        const params = new URLSearchParams(href.hash.slice(1))
        const start = schedule.epoch + 38950123.75
        const player = transport(params, false, start)
        assert.equal(player.options.locked, fixed)
        assert.equal(player.options.cue.observe, fixed ? undefined : 'answer')
        assert.equal(!!player.options.cue.watch, fixed)
        assert.ok(Math.abs(player.current(start) - target) < 1e-7)
        assert.ok(Math.abs(player.current(start + 30) - target - 30) < 1e-7)
      }
    }
    positions++
  }
  return { click, key, check, window }
}

const book = open('', false)
book.check(0, 'look', false)
for (const [i, pair] of schedule.pairs.entries()) {
  book.click('day-' + pair.index)
  for (const mark of ['look', 'middle', 'answer']) {
    book.click(mark)
    book.check(i, mark, false)
    book.key('C')
    book.check(i, mark, true)
    book.click('flight')
    book.check(i, mark, false)
    assert.equal(book.window.location.hash, '#' + [pair.index, mark, 'flight'].join('/'))
  }
}
book.window.close()
const gentle = open('#invalid', true)
gentle.check(0, 'look', true)
gentle.key('ArrowLeft')
gentle.check(0, 'look', true)
gentle.key('ArrowRight')
gentle.check(0, 'middle', true)
gentle.key('ArrowDown')
const next = Math.min(schedule.pairs.length - 1, 1)
gentle.check(next, 'middle', true)
const again = open(gentle.window.location.hash, false)
again.check(next, 'middle', true)
gentle.window.close()
again.window.close()
console.log(positions, 'calendar positions checked')
