import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'
import { JSDOM } from 'jsdom'

const root = path.resolve(process.argv[2])
const file = path.join(root, 'One and Many.html')
const source = fs.readFileSync(file, 'utf8')
const proof = JSON.parse(fs.readFileSync(path.join(root, 'checks/one-and-many.json')))
const { frames, midpoint, fps, views } = proof
assert.equal(frames, 480)
assert.equal(midpoint, 240)
assert.equal(fps, 60)
assert.equal(Object.keys(views).length, 4)

for (const reduced of [false, true]) {
  const { window: w } = new JSDOM(source, {
    url: pathToFileURL(file).href,
    runScripts: 'outside-only',
    pretendToBeVisual: true,
  })
  const id = (key) => w.document.getElementById(key)
  const pressed = (key) => id(key).getAttribute('aria-pressed') === 'true'
  const video = id('source')
  let paused = true
  let onFrame
  let draws = []
  w.HTMLCanvasElement.prototype.getContext = function () {
    return {
      canvas: this,
      drawImage: (media, x, y, width, height) => draws.push([this.id, x, y, width, height]),
    }
  }
  w.matchMedia = () => ({ matches: reduced })
  Object.defineProperties(video, {
    videoWidth: { value: 2560 },
    videoHeight: { value: 1440 },
    readyState: { value: 4 },
    duration: { value: frames / fps },
  })
  video.play = async () => {
    paused = false
  }
  video.pause = () => {
    paused = true
  }
  video.requestVideoFrameCallback = (fn) => {
    onFrame = fn
  }
  w.eval(w.document.scripts[0].textContent)
  video.onloadedmetadata()
  const key = (k) => w.document.dispatchEvent(new w.KeyboardEvent('keydown', { key: k }))
  function check(n, shore) {
    const camera = shore ? 'shore' : 'flight'
    const stem = shore ? 'long-return-shore' : 'long-return'
    const a = views[stem + '-one'].first + n
    const b = views[stem + '-many'].first + n
    assert.equal(+id('scrub').value, n)
    assert.equal(pressed('fixed'), shore)
    assert.equal(pressed('moving'), !shore)
    assert.equal(id('earlier').hash, '#return/' + a + '/' + camera)
    assert.equal(id('later').hash, '#return/' + b + '/' + camera)
    assert.equal(id('open').hash, '#open/' + b + '/' + camera)
  }
  check(midpoint, reduced)
  assert(paused)
  id('start').click()
  assert(!paused)
  for (let n = 0; n < frames; n++) {
    draws = []
    onFrame(0, { mediaTime: n / fps })
    check(n, reduced)
    assert.deepEqual(draws, [
      ['crow', 0, 720 * +reduced, 1280, 720],
      ['flight', 1280, 720 * +reduced, 1280, 720],
    ])
    key('c')
    check(n, !reduced)
    assert(!paused)
    key('c')
    check(n, reduced)
  }
  video.onended()
  assert(paused)
  assert.equal(id('word').textContent, 'Replay')
  id('start').click()
  check(0, reduced)
  id('slow').click()
  assert.equal(video.playbackRate, 0.5)
  id('centre').click()
  assert(paused)
  check(midpoint, reduced)
  assert.equal(id('solo').textContent, '00:25.25')
  assert.equal(id('group').textContent, '02:16.23')
  key('ArrowRight')
  check(midpoint + 1, reduced)
  key('ArrowLeft')
  check(midpoint, reduced)
  video.onerror()
  assert(id('start').disabled && !id('issue').hidden)
  key('c')
  check(midpoint, !reduced)
  w.close()
}
console.log('Both rows and three panorama links match all 480 frames with each motion preference')
