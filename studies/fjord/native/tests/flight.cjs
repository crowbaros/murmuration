// Run the offline flight viewer with a local H.264-capable Chromium.
const assert = require('node:assert/strict')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require('playwright-core')

async function check(page) {
  const url = pathToFileURL(path.resolve(__dirname, '../evidence/flight/index.html')).href
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('request', request => {
    if (!request.url().startsWith('file:')) errors.push(request.url())
  })
  // Inspect decoded frames. currentTime alone can agree one frame too early.
  await page.addInitScript(() => {
    document.addEventListener('DOMContentLoaded', () => {
      const video = document.querySelector('video')
      function shown(_, picture) {
        window.lastPicture = [video.currentSrc, Math.round(picture.mediaTime * 30)]
        video.requestVideoFrameCallback(shown)
      }
      video.requestVideoFrameCallback(shown)
    })
  })
  const click = name => page.getByRole('button', { name, exact: true }).click()
  const key = name => page.keyboard.press(name)
  async function expect(file, frame) {
    await page.waitForFunction(([file, frame]) => {
      const video = document.querySelector('video')
      const [src, n] = window.lastPicture || []
      return video.paused && !video.seeking && src === video.currentSrc &&
        src.endsWith('/' + file + '.mp4') && frame === n
    }, [file, frame])
    assert.equal(await page.getByRole('slider').inputValue(), String(frame))
  }

  const turns = '2026-12-19-return/'
  const span = '2026-12-20-span/'
  const night = '2026-12-20/'
  await page.goto(url)
  await expect(turns + 'west', 0)
  for (const [title, folder, shore, moving, at] of [
    ['Headland', turns, 'west', 'headland', 255],
    ['The split', turns, 'shore', 'turn', 690],
    ['The Great Crow', turns, 'great-shore', 'great', 450],
    ['Moonlight', night, 'shore', 'moon', 420],
    ['Before dawn', night, 'dawn-shore', 'dawn', 540],
  ]) {
    await click(title)
    await page.locator('#cue').click()
    await expect(folder + shore, at)
    await key('ArrowRight')
    await expect(folder + shore, at + 1)
    await key('c')
    await expect(folder + moving, at + 1)
    await key('ArrowLeft')
    await page.reload()
    await expect(folder + moving, at)
    await key('c')
    await expect(folder + shore, at)
  }
  // The two panoramas start one and eight seconds after the regular cuts.
  for (const [title, shore, moving, at, single, original] of [
    ['Headland', 'shore', 'turn', 225, 'west', 255],
    ['The split', 'split-shore', 'split', 450, 'shore', 690],
  ]) {
    await click(title)
    await page.locator('#cue').click()
    await key('a')
    await expect(span + shore, at)
    await key('c')
    await expect(span + moving, at)
    await key('c')
    await key('a')
    await expect(turns + single, original)
  }
  // Re-seeking the last decoded picture can move the media clock past it.
  await key('a')
  await expect(span + 'split-shore', 450)
  await page.getByRole('slider').focus()
  await key('End')
  await expect(span + 'split-shore', 539)
  await key('ArrowRight')
  await page.waitForFunction(() => !document.querySelector('video').seeking)
  assert.ok(await page.locator('video').evaluate(v => v.currentTime < v.duration))
  await key('a')
  await expect(turns + 'shore', 779)
  assert.deepEqual(errors, [])
  console.log('Fourteen views reached the expected frames, including both panoramic cuts.')
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.argv[2] })
  try {
    await check(await browser.newPage({ offline: true, viewport: { width: 1280, height: 720 } }))
  } finally {
    await browser.close()
  }
}

main().catch(error => {
  console.error(error)
  process.exitCode = 1
})
