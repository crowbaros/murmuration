// Run the offline flight viewer with a local H.264-capable Chromium.
const assert = require('node:assert/strict')
const path = require('node:path')
const { pathToFileURL } = require('node:url')
const { chromium } = require('playwright-core')

async function check(page) {
  const url = pathToFileURL(path.resolve(__dirname, '../../studies/fjord/native/evidence/flight/index.html')).href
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
  const moment = name => page.getByRole('group', { name: 'Moments since launch' })
    .getByRole('button', { name: new RegExp('^' + name + ' · ') })
  async function expect(file, frame) {
    await page.waitForFunction(([file, frame]) => {
      const video = document.querySelector('video')
      const [src, n] = window.lastPicture || []
      return video.paused && !video.seeking && src === video.currentSrc &&
        src.endsWith('/' + file + '.mp4') && frame === n
    }, [file, frame])
    const slider = page.getByRole('slider')
    assert.equal(await slider.inputValue(), String(frame))
    const count = await page.locator('video').evaluate(v => Math.round(v.duration * 30))
    assert.equal(Number(await slider.getAttribute('max')), count - 1)
  }

  const turns = '2026-12-19-return/'
  const span = '2026-12-20-span/'
  const night = '2026-12-20/'
  const inlet = '2026-12-20-waterfall/'
  const rain = '2026-12-20-squall/'
  await page.goto(url)
  assert.equal(await page.locator('nav [aria-pressed=true]').innerText(), 'Waterfall')
  await expect(inlet + 'waterfall-shore', 0)
  assert.ok(page.url().endsWith('#waterfall/2160/shore'))
  for (const [title, folder, shore, moving, at, cue] of [
    ['Waterfall', inlet, 'waterfall-shore', 'waterfall', 450, 'The low turn'],
    ['Climb', inlet, 'climb-shore', 'climb', 360, 'In the clear'],
    ['Overlook', inlet, 'overlook-shore', 'overlook', 150, 'Across the Moon'],
    ['The ledge', inlet, 'ledge-shore', 'ledge', 450, 'Above the ridge'],
    ['Gathering', inlet, 'gathering-shore', 'gathering', 210, 'The arch'],
    ['Squall', rain, 'squall-shore', 'squall', 1320, 'The low arch'],
    ['High pass', rain, 'high-shore', 'high', 510, 'Over the Moon'],
    ['Headland', turns, 'west', 'headland', 255, 'The crest'],
    ['The split', turns, 'shore', 'turn', 690, 'Two streams'],
    ['The Great Crow', turns, 'great-shore', 'great', 450, 'The eye'],
    ['Moonlight', night, 'shore', 'moon', 420, 'In the gap'],
    ['Before dawn', night, 'dawn-shore', 'dawn', 540, 'The column'],
  ]) {
    await click(title)
    await moment(cue).click()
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
    if (title === 'Squall') {
      await moment('Below the cloud').click()
      await expect(folder + shore, 480)
      await key('c')
      await expect(folder + moving, 480)
      assert.ok(await moment('In the cloud').isVisible())
      await moment('The close pass').click()
      await expect(folder + moving, 1320)
      await key('c')
    }
    if (title === 'Overlook') {
      await moment('The return').click()
      await expect(folder + shore, 1980)
      await key('c')
      await expect(folder + moving, 1980)
      assert.ok(await moment('The glide').isVisible())
      await key('c')
    }
    if (title === 'Waterfall') {
      await page.getByRole('button', { name: /Up the pass/ }).click()
      await expect(folder + shore, 270)
      await key('c')
      await expect(folder + moving, 270)
      await key('c')
      await expect(folder + shore, 270)
    }
    if (title === 'The ledge') {
      assert.equal(await page.getByRole('button', { name: /At rest|Departure/ }).count(), 0)
      assert.ok(await moment('Above the ridge').isVisible())
      await key('c')
      assert.ok(await moment('The glance').isVisible())
      await page.getByRole('button', { name: /At rest/ }).click()
      await expect(folder + moving, 150)
      await page.getByRole('button', { name: /Departure/ }).click()
      await expect(folder + moving, 705)
      await key('c')
      await expect(folder + shore, 705)
    }
  }
  // The earlier panoramas start one and eight seconds after the regular cuts.
  for (const [title, panorama, shore, moving, at, standard, single, original, cue] of [
    ['Waterfall', inlet, 'wide-shore', 'wide', 450, inlet, 'waterfall-shore', 450, 'The low turn'],
    ['Headland', span, 'shore', 'turn', 225, turns, 'west', 255, 'The crest'],
    ['The split', span, 'split-shore', 'split', 450, turns, 'shore', 690, 'Two streams'],
  ]) {
    await click(title)
    await moment(cue).click()
    await key('a')
    await expect(panorama + shore, at)
    await key('c')
    await expect(panorama + moving, at)
    await key('c')
    await key('a')
    await expect(standard + single, original)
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
  for (const [width, height] of [[320, 640], [390, 844], [480, 320], [526, 381], [800, 360], [1024, 768], [3200, 900]]) {
    await page.setViewportSize({ width, height })
    await page.goto(url)
    await expect(inlet + (width / height >= 3 ? 'wide-shore' : 'waterfall-shore'), 0)
    const fits = await page.evaluate(() => {
      const controls = [...document.querySelectorAll('header button, header select')]
      const visible = controls.filter(control => control.offsetHeight)
      const tools = document.querySelector('.transport').getBoundingClientRect()
      return document.body.scrollWidth <= innerWidth && tools.bottom <= innerHeight &&
        visible.length >= 4 && visible.every(control => {
          const { left, right } = control.getBoundingClientRect()
          return left >= 0 && right <= innerWidth
        })
    })
    assert.ok(fits, `Controls at ${width} × ${height}`)
    if (height === 360 || width <= 390) {
      await page.getByRole('combobox', { name: 'Flight' }).selectOption('ledge')
      await expect(inlet + 'ledge-shore', 0)
      await page.locator('#picture').focus()
      await key('c')
      await expect(inlet + 'ledge', 0)
    }
  }
  assert.deepEqual(errors, [])
  console.log('Thirty views reached the expected frames, including all three panoramic cuts.')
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
