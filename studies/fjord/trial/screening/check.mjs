import fs from 'node:fs'
import { JSDOM } from 'jsdom'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'
const root = path.resolve(process.argv[2])
const file = path.join(root, 'Murmuration.html')
const input = fs.readFileSync(file, 'utf8')
const meta = JSON.parse(fs.readFileSync(path.join(root, 'catalog.json')))
if (meta.player) {
  for (const name of ['Watch', 'fjord']) fs.accessSync(path.join(root, name), fs.constants.X_OK)
  assert.ok(fs.statSync(path.join(root, 'Fjord.pack')).isFile())
}
const known = new Map()
for (const f of meta.film) {
  for (const ver of Object.values(f.versions))
    for (const obj of Object.values(ver)) known.set(obj.src, f.frames / 60)
}
const sizes = new Map()
for (const s of [...meta.plate, ...meta.wall])
  for (const f of Object.values(s.images)) sizes.set(f, s.size)
for (const f of [...known.keys(), ...sizes.keys()])
  assert.ok(fs.statSync(path.join(root, f)).size > 0)
let steps = 0
function open(hash, reduced = false) {
  const dom = new JSDOM(input, {
    url: pathToFileURL(file).href + '#' + hash,
    runScripts: 'outside-only',
    pretendToBeVisual: true,
  })
  const w = dom.window,
    d = w.document,
    $ = (id) => d.getElementById(id)
  const movie = $('film')
  w.matchMedia = () => ({ matches: reduced })
  w.scrollTo = () => {}
  for (const [key, val] of Object.entries({ clientWidth: 900, clientHeight: 506 }))
    Object.defineProperty($('scope'), key, { value: val })
  w.HTMLImageElement.prototype.decode = async function () {
    const filename = this.getAttribute('src')
    assert.ok(sizes.has(filename), filename)
    Object.defineProperties(this, {
      naturalWidth: { value: sizes.get(filename)[0], configurable: true },
      naturalHeight: { value: sizes.get(filename)[1], configurable: true },
    })
  }
  let ready = 0,
    paused = true,
    position = 0
  for (const [name, get] of Object.entries({
    paused: () => paused,
    readyState: () => ready,
    seeking: () => false,
    duration: () => known.get(movie.getAttribute('src')) ?? NaN,
  }))
    Object.defineProperty(movie, name, { get })
  Object.defineProperty(movie, 'currentTime', {
    get: () => position,
    set: (t) => {
      position = t
    },
  })
  const dispatch = (e) => movie.dispatchEvent(new w.Event(e))
  const load = () => {
    ready = 0
    position = 0
    if (!movie.hasAttribute('src') || movie.preload === 'none') return
    assert.ok(known.has(movie.getAttribute('src')))
    ready = 1
    dispatch('loadedmetadata')
    ready = 4
    dispatch('loadeddata')
  }
  movie.load = load
  movie.play = async () => {
    if (ready === 0) {
      movie.preload = 'auto'
      load()
    }
    paused = false
    dispatch('play')
    dispatch('playing')
  }
  movie.pause = () => {
    if (!paused) {
      paused = true
      dispatch('pause')
    }
  }
  w.eval(d.scripts[1].textContent)
  function choose(file) {
    return [...$('shelf').children].find((b) => b.textContent === file.title).click()
  }
  function select(id, value) {
    $(id).value = value
    $(id).dispatchEvent(new w.Event('change'))
  }
  const click = (id) => $(id).click()
  const where = () => new URLSearchParams($('resume').hash.slice(1))
  const close = (a, b) => {
    assert.ok(Math.abs(a - b) < 0.0002, a + ' != ' + b)
    steps++
  }
  const go = (t) => {
    position = t
    dispatch('timeupdate')
  }
  return { w, d, $, movie, choose, select, click, where, close, go }
}
async function pacing() {
  const { w, $, movie, choose, click, where, close } = open('film/encounter')
  for (const item of meta.film) {
    choose(item)
    assert.equal($('pacing').hidden, !item.pacing)
    if (!item.pacing) {
      assert.equal($('lanes').children.length, 0)
      continue
    }
    $('pacing').open = true
    const rows = [...$('lanes').children]
    assert.equal(rows.length, Object.keys(item.pacing).length)
    for (const [i, [key, sample]] of Object.entries(item.pacing).entries()) {
      const targets = [...rows[i].querySelectorAll('.ribbon button')]
      const active = sample.bars.filter(Boolean)
      const peak = active.reduce((a, b) => (a[1] >= b[1] ? a : b))
      assert.equal(targets.length, active.length)
      assert.equal(targets.filter((t) => t.tabIndex === 0).length, 1)
      click('locked')
      click('screen')
      assert.ok(!movie.paused)
      rows[i].lastElementChild.click()
      assert.ok(movie.paused && movie.src.endsWith(item.versions[key].moving.src))
      assert.ok(!where().has('locked'))
      close(movie.currentTime, peak[0] / 60)
      assert.ok($('gap').textContent.includes(peak[1].toFixed(2) + ' ms'))
      const first = targets[0]
      first.focus()
      first.dispatchEvent(new w.KeyboardEvent('keydown', { key: 'End', bubbles: true }))
      assert.equal(w.document.activeElement, targets.at(-1))
      targets.at(-1).click()
      close(movie.currentTime, active.at(-1)[0] / 60)
      close(where().get('from'), item.moment + item.at + active.at(-1)[0] / 60)
    }
  }
  click('plateTab')
  assert.ok($('pacing').hidden)
  await new Promise((ok) => setImmediate(ok))
  w.close()
}
async function details() {
  const plate = meta.plate.find((p) => p.id === 'landing')
  if (!plate) return
  const { w, $, click, select, close } = open('plate/landing/godot')
  const loaded = () => new Promise((ok) => setImmediate(ok))
  await loaded()
  const mark = (label) => [...$('marks').children].find((b) => b.textContent === label)
  mark('Actual pixels').click()
  const [x, y] = plate.focus.map((v, i) => Math.round(v * plate.size[i]))
  assert.equal(w.location.hash, '#plate/landing/godot/pixels/' + x + '/' + y)
  $('scope').dispatchEvent(new w.KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true }))
  const px = Math.round((plate.focus[0] + 0.03) * plate.size[0])
  const engine = plate.images.unreal ? 'unreal' : 'godot'
  select('engine', engine)
  await loaded()
  $('split').value = 36.7
  $('split').dispatchEvent(new w.Event('input'))
  $('split').dispatchEvent(new w.Event('change'))
  click('dim')
  const key = 'plate/landing/' + engine + '/pixels/' + px + '/' + y + '/wipe-36.7/dim'
  assert.equal(w.location.hash, '#' + key)
  const again = open(key)
  await loaded()
  assert.equal(again.$('split').value, '36.7')
  assert.equal(again.$('engine').value, engine)
  assert.equal(again.$('dim').getAttribute('aria-pressed'), 'true')
  assert.equal(again.$('left').style.width, '3840px')
  close(parseFloat(again.$('left').style.left), 450 - px)
  close(parseFloat(again.$('right').style.top), 253 - y)
  again.click('aOnly')
  assert.ok(again.w.location.hash.endsWith('/wipe-100/dim'))
  again.w.close()
  mark('Fit').click()
  click('bOnly')
  assert.equal(w.location.hash, '#plate/landing/' + engine + '/wipe-0/dim')
  mark('Half & half').click()
  click('dim')
  assert.equal(w.location.hash, '#plate/landing/' + engine)
  mark('Detail').click()
  assert.ok(w.location.hash.includes('/detail/'))
  w.close()
  const bad = open('plate/landing/godot/pixels/100000/-1/wipe-NaN')
  await loaded()
  assert.equal(bad.w.location.hash, '#plate/landing/godot')
  assert.equal(bad.$('split').value, '50')
  bad.w.close()
  if (!meta.wall.some((v) => v.id === 'triple')) return
  const wall = open('wall/triple')
  await loaded()
  wall.$('marks').children[2].click()
  assert.equal(wall.w.location.hash, '#wall/triple/pixels/7680/1080')
  const joined = open(wall.w.location.hash.slice(1))
  await loaded()
  close(parseFloat(joined.$('left').style.left), 450 - 7680)
  assert.equal(joined.$('marks').children[2].getAttribute('aria-pressed'), 'true')
  wall.w.close()
  joined.w.close()
}
async function stillToFilm() {
  const { w, $, movie, choose, select, click, where, close } = open('plate/witness/godot')
  const loaded = () => new Promise((ok) => setImmediate(ok))
  for (const shot of meta.plate) {
    choose(shot)
    await loaded()
    const film = meta.film.find((f) => f.id === (shot.cue || shot.id) && f.moment === shot.moment)
    assert.equal($('match').hidden, !film)
    if (!film) continue
    const frame = Math.round((shot.at - film.at) * 60)
    for (const [engine, files] of Object.entries(film.versions)) {
      if (engine === 'native') click('aOnly')
      else {
        select('engine', engine)
        await loaded()
        click('bOnly')
      }
      click('match')
      assert.ok(movie.paused)
      assert.equal(movie.getAttribute('src'), files.moving.src)
      close(movie.currentTime, frame / 60)
      close(where().get('from'), shot.moment + film.at + frame / 60)
      if (engine !== 'cycles') {
        click('locked')
        assert.equal($('match').hidden, true)
        click('locked')
      }
      assert.equal($('match').hidden, false)
      click('match')
      await loaded()
      assert.equal($('title').textContent, shot.title)
      assert.equal($('split').value, engine === 'native' ? '100' : '0')
      assert.ok($('direct').href.endsWith(shot.images[engine]))
    }
  }
  click('filmTab')
  for (const item of meta.film.filter((f) => f.cue && f.id !== f.cue)) {
    choose(item)
    assert.equal($('match').hidden, true)
  }
  w.close()
  const glance = open('film/encounter/1128/godot/eyes/dim')
  glance.click('match')
  await loaded()
  assert.ok(glance.w.location.hash.startsWith('#plate/great-crow/godot/pixels/'))
  assert.ok(glance.w.location.hash.endsWith('/wipe-0/dim'))
  glance.click('match')
  assert.equal(glance.w.location.hash, '#film/encounter/1128/godot/dim')
  glance.w.close()
}
function commands() {
  if (!meta.player) return
  const { w, $, click, select, choose } = open('film/encounter/2058/native/shore/dim')
  const flags = ' --cue encounter --moment 691 --at 34.3 --locked --dim'
  assert.equal($('command').textContent, './Watch' + flags)
  assert.equal($('player').parentElement.hidden, !meta.launchers)
  click('hold')
  assert.equal($('command').textContent, './Watch' + flags + ' --paused')
  click('fill')
  assert.equal($('command').textContent, './Watch' + flags + ' --fullscreen --paused')
  for (const [name, file] of Object.entries(meta.launchers || {})) {
    fs.accessSync(path.join(root, file), fs.constants.X_OK)
    select('player', file)
    assert.ok(!$('launchNote').hidden)
    assert.equal($('player').selectedOptions[0].textContent, name)
    assert.equal($('command').textContent, file + flags + ' --fullscreen --paused')
  }
  const panorama = meta.film.find((f) => f.windows)
  if (panorama) {
    choose(panorama)
    assert.ok($('player').parentElement.hidden)
    assert.ok($('command').textContent.startsWith('./Watch '))
    assert.ok($('command').textContent.includes(' --span'))
    assert.ok($('fill').parentElement.hidden)
    assert.ok(!$('command').textContent.includes('--fullscreen'))
    assert.ok($('command').textContent.endsWith(' --paused'))
  }
  if (meta.clock) {
    click('clockTab')
    const file = Object.values(meta.launchers || {}).at(-1) || './Watch'
    assert.ok($('command').textContent.startsWith(file + ' --moment'))
    assert.ok(!$('fill').parentElement.hidden)
    assert.ok($('command').textContent.endsWith('--fullscreen --paused'))
    assert.equal($('natural').textContent, $('command').textContent + ' --natural')
    click('hold')
    assert.ok(!$('natural').textContent.includes('--paused'))
  }
  w.close()
}
function changeLens() {
  const standard = open('film/encounter/1128')
  assert.ok(standard.$('lens').hidden)
  standard.w.close()
  for (const shot of meta.film.filter((f) => f.lens)) {
    const other = meta.film.find((f) => f.id === shot.lens)
    const fixed = open('film/' + shot.id + '/840', true)
    assert.ok(fixed.$('lens').hidden && fixed.movie.src.endsWith('-shore.mp4'))
    fixed.w.close()
    for (const engine of Object.keys(shot.versions)) {
      const { w, $, movie, click, close, where } = open(
        'film/' + shot.id + '/922/' + engine + '/dim',
      )
      assert.equal($('lens').hidden, !other)
      if (other) {
        assert.ok($('lens').textContent.includes(other.title))
        click('lens')
        assert.ok(movie.paused && movie.src.endsWith(other.versions[engine].moving.src))
        assert.ok(where().has('dim') && where().has(other.cue))
        close(movie.currentTime, 922 / 60)
        close(where().get('from'), shot.moment + 922 / 60)
        if (meta.player)
          assert.equal(
            $('command').textContent,
            `./Watch --cue ${other.cue} --moment ${shot.moment} --at 15.36666667 --dim`,
          )
        click('lens')
        assert.ok(movie.src.endsWith(shot.versions[engine].moving.src))
        close(movie.currentTime, 922 / 60)
        click('locked')
        assert.ok($('lens').hidden)
        click('locked')
        assert.ok(!$('lens').hidden)
        click('plateTab')
        assert.ok($('lens').hidden)
      }
      w.close()
    }
  }
}
function repeatVisit() {
  for (const item of meta.film) {
    const { w, $, movie, click, select, close } = open('film/' + item.id + '/720/godot/dim')
    assert.equal($('take').parentElement.hidden, !item.repeats)
    if (item.repeats) {
      assert.equal($('take').options.length, item.repeats.length + 1)
      const selected = [item.pacing, ...item.repeats.map((r) => r.pacing)]
      for (const [i, set] of selected.entries()) {
        const held = movie.currentTime
        select('take', String(i))
        close(movie.currentTime, held)
        const rows = [...$('lanes').children]
        for (const [j, sample] of Object.values(set).entries()) {
          const peak = sample.bars.filter(Boolean).reduce((a, b) => (a[1] >= b[1] ? a : b))
          assert.ok(rows[j].lastElementChild.textContent.includes(peak[1].toFixed(2) + ' ms'))
          rows[j].lastElementChild.click()
          close(movie.currentTime, peak[0] / 60)
        }
      }
      const mark = w.location.hash.slice(1)
      assert.ok(mark.includes('/visit-' + selected.length))
      const again = open(mark)
      assert.equal(again.$('take').selectedIndex, selected.length - 1)
      close(again.movie.currentTime, movie.currentTime)
      again.w.close()
      if (!$('lens').hidden) {
        click('lens')
        assert.equal($('take').selectedIndex, selected.length - 1)
      }
      select('take', '0')
      assert.ok(!w.location.hash.includes('/visit-'))
    }
    w.close()
  }
}
async function test() {
  repeatVisit()
  changeLens()
  commands()
  await details()
  await stillToFilm()
  await pacing()
  const { w, $, movie, choose, select, click, where, close, go } = open('film/encounter')
  assert.equal($('title').textContent, 'Blue hour')
  assert.equal($('native').hidden, !meta.player)
  if (meta.player) {
    assert.equal($('command').textContent, './Watch --cue encounter --moment 691 --at 0')
    assert.ok($('quietCommand').hidden)
  }
  const live = () => new URLSearchParams($('live').hash.slice(1))
  const quiet = () => new URLSearchParams($('ordinary').hash.slice(1))
  assert.ok(quiet().has('natural'))
  assert.ok(!quiet().has('from') && !quiet().has('locked') && !quiet().has('dim'))
  assert.equal(live().has('from'), false)
  assert.equal(live().has('moment'), false)
  assert.equal(live().has('locked'), false)
  assert.equal(movie.preload, 'none')
  assert.equal(movie.paused, true)
  click('screen')
  assert.equal(movie.paused, false)
  assert.ok($('native').hidden)
  go(34.3)
  close(where().get('from'), 725.3)
  click('locked')
  close(movie.currentTime, 34.3)
  assert.equal(movie.paused, false)
  assert.ok(where().has('locked'))
  assert.ok(live().has('locked') && quiet().has('locked') && quiet().has('natural'))
  for (const name of ['visit', 'plain'])
    assert.ok(new URLSearchParams($(name).hash.slice(1)).has('locked'))
  assert.ok(movie.src.endsWith('encounter-shore.mp4'))
  select('engine', 'godot')
  close(movie.currentTime, 34.3)
  assert.ok(movie.src.endsWith('godot-encounter-shore.mp4'))
  if (meta.film.some((item) => item.id === 'encounter' && item.versions.unreal)) {
    select('engine', 'unreal')
    close(movie.currentTime, 34.3)
    assert.ok(movie.src.endsWith('unreal-encounter-shore.mp4'))
    assert.ok(where().has('locked'))
    assert.equal(movie.paused, false)
  }
  if (meta.film.some((item) => item.id === 'encounter' && item.versions.cycles)) {
    select('engine', 'cycles')
    close(movie.currentTime, 34.3)
    assert.ok(!where().has('locked'))
    assert.ok($('locked').disabled)
    assert.ok($('native').hidden)
    assert.ok(movie.paused, 'do not start a moving reference from a fixed camera')
  } else click('screen')
  select('engine', 'native')
  close(movie.currentTime, 34.3)
  assert.ok(movie.paused)
  assert.ok(where().has('locked'), 'the fixed camera should survive reference comparison')
  if (meta.player)
    assert.equal(
      $('command').textContent,
      './Watch --cue encounter --moment 691 --at 34.3 --locked',
    )
  assert.ok(movie.src.endsWith('encounter-shore.mp4'))
  click('locked')
  click('screen')
  movie.currentTime = 34.4
  click('next')
  close(movie.currentTime, 34.4 + 1 / 60)
  assert.equal($('now').textContent, '0:34.42')
  assert.ok(movie.paused)
  click('previous')
  close(movie.currentTime, 34.4)
  assert.equal($('now').textContent, '0:34.40')
  click('dim')
  assert.ok(where().has('dim'))
  for (const name of ['visit', 'plain'])
    assert.ok(new URLSearchParams($(name).hash.slice(1)).has('dim'))
  assert.ok(live().has('dim') && quiet().has('dim') && quiet().has('natural'))
  click('dim')
  for (const name of ['visit', 'plain']) {
    const link = new URLSearchParams($(name).hash.slice(1))
    assert.equal(link.get('from'), '4880')
    assert.equal(link.has('natural'), name === 'plain')
    assert.equal(link.has('encounter'), false)
    assert.equal(link.has('moment'), false)
  }
  for (const f of meta.film) {
    choose(f)
    assert.ok(movie.paused)
    assert.equal($('eye').hidden, !f.turn)
    if (f.turn) {
      click('eye')
      close(movie.currentTime, f.turn.peak / 60)
      assert.ok(movie.style.transform.includes('scale('))
      assert.equal($('eye').textContent, 'Full frame')
      const previous = movie.style.transform
      click('locked')
      close(movie.currentTime, f.turn.peak / 60)
      assert.notEqual(movie.style.transform, previous)
      click('locked')
      assert.equal(movie.style.transform, previous)
      select('engine', 'godot')
      assert.equal(movie.style.transform, previous)
      if (f.versions.unreal) {
        select('engine', 'unreal')
        assert.equal(movie.style.transform, previous)
      }
      if (f.versions.cycles) {
        select('engine', 'cycles')
        assert.equal(movie.style.transform, '')
        assert.equal($('eye').hidden, true)
      } else click('eye')
      select('engine', 'native')
    }
    const markers = $('marks').children
    assert.equal(markers.length, f.marks.length)
    for (const [index, mark] of f.marks.entries()) {
      select('engine', 'native')
      markers[index].click()
      const offset =
        f.centre && mark[0] === 'Centre' ? f.centre[0] / 60 : Math.round((mark[1] - f.at) * 60) / 60
      close(movie.currentTime, offset)
      close(where().get('from'), f.moment + f.at + offset)
      if (f.cue) {
        close(where().get('moment'), f.moment)
        assert.ok(where().has(f.cue))
        assert.equal(where().get('seed'), '9801')
      } else assert.deepEqual([...where().keys()], ['from'])
      if (meta.player) {
        assert.ok(!$('native').hidden)
        const command = $('command').textContent.split(' ')
        const start = [
          './Watch',
          ...(f.cue ? ['--cue', f.cue] : []),
          '--moment',
          String(f.moment),
          '--at',
        ]
        assert.deepEqual(command.slice(0, start.length), start)
        close(Number(command[start.length]), f.at + offset)
        assert.deepEqual(command.slice(start.length + 1), f.windows ? ['--span'] : [])
      }
      if (f.wall) assert.equal(where().get('wall'), f.wall.join(','))
      for (const engine of Object.keys(f.versions)) {
        select('engine', engine)
        assert.equal($('native').hidden, !meta.player || engine === 'cycles')
        close(movie.currentTime, offset)
        assert.ok(movie.paused)
        assert.equal($('message').hidden, true)
        if (f.windows) {
          const crop = f.windows[engine]
          const extent = f.windows.native.slice(2)
          assert.equal(where().get('wall'), [...crop, ...extent].join(','))
          assert.equal($('screen').classList.contains('panorama'), engine === 'native')
          const ratio = crop[2] / crop[3]
          close($('screen').style.getPropertyValue('--aspect'), ratio)
          assert.equal($('screen').classList.contains('tall'), ratio < 1)
          if (engine !== 'native') {
            const style = $('cover').style
            close(parseFloat(style.width) / 100, extent[0] / crop[2])
            close(parseFloat(style.height) / 100, extent[1] / crop[3])
            close(parseFloat(style.left) / 100, -crop[0] / crop[2])
            close(parseFloat(style.top) / 100, -crop[1] / crop[3])
            if (ratio < 1) assert.ok($('engine').selectedOptions[0].text.includes('1440 × 2560'))
          }
          if (f.layout === 'stacked')
            assert.ok($('panelKeys').textContent.includes('top to bottom'))
          assert.equal($('direct').getAttribute('href'), f.versions[engine].moving.src)
          assert.ok(!$('engine').textContent.includes('undefined'))
        }
      }
    }
    select('engine', 'native')
    if (f.windows) {
      assert.ok(!$('panelKeys').hidden)
      assert.ok(!$('spanHelp').hidden)
      const press = (key) =>
        w.document.body.dispatchEvent(new w.KeyboardEvent('keydown', { key, bubbles: true }))
      const offset = movie.currentTime
      const ids = Object.keys(f.windows)
      click('screen')
      for (const [index, key] of ids.entries()) {
        press(String(index))
        assert.equal($('engine').value, key)
        close(movie.currentTime, offset)
        assert.ok(!movie.paused)
      }
      click('screen')
      click('locked')
      assert.equal($('direct').getAttribute('href'), f.versions[ids.at(-1)].fixed.src)
      const repeat = open(w.location.hash.slice(1))
      repeat.close(repeat.movie.currentTime, offset)
      assert.equal(repeat.$('engine').value, ids.at(-1))
      assert.equal(repeat.$('direct').getAttribute('href'), f.versions[ids.at(-1)].fixed.src)
      repeat.w.close()
      press('0')
      assert.equal($('engine').value, 'native')
      click('locked')
      const paired = meta.film.find((item) => item.id === f.cue)
      if (paired) {
        choose(paired)
        const renderer = paired.versions.unreal ? 'unreal' : 'godot'
        select('engine', renderer)
        assert.ok($('panelKeys').hidden && $('spanHelp').hidden)
        assert.ok(!$('panorama').hidden)
        click('panorama')
        close(movie.currentTime, 0)
        click('dim')
        click('locked')
        $('marks').children[1].click()
        select('engine', ids.at(-1))
        const time = where().get('from')
        click('panorama')
        assert.ok(movie.paused && movie.src.endsWith(paired.versions[renderer].fixed.src))
        assert.equal(where().get('from'), time)
        assert.ok(where().has('dim') && where().has('locked'))
        click('panorama')
        assert.equal(where().get('from'), time)
        assert.ok(movie.paused && movie.src.endsWith(f.versions.native.fixed.src))
        click('dim')
        click('locked')
      }
    }
    if (f.id === 'watch') {
      const before = movie.currentTime
      click('locked')
      close(movie.currentTime, before)
      assert.ok(movie.src.endsWith('watch-shore.mp4'))
      assert.equal(markers.length, f.shoreMarks.length)
      for (const [i, [label, at]] of f.shoreMarks.entries()) {
        assert.ok(markers[i].textContent.endsWith(label))
        markers[i].click()
        close(movie.currentTime, at)
        close(where().get('from'), f.moment + at)
      }
      const last = movie.currentTime
      click('locked')
      close(movie.currentTime, last)
      assert.ok(markers[0].textContent.endsWith(f.marks[0][0]))
    }
    if (f.centre) {
      click('locked')
      $('marks').children[1].click()
      close(movie.currentTime, f.centre[1] / 60)
      click('locked')
    }
  }
  for (const mode of ['plate', 'wall']) {
    click(mode + 'Tab')
    for (const shot of meta[mode]) {
      choose(shot)
      await new Promise((ok) => setImmediate(ok))
      assert.equal($('message').hidden, true, $('message').textContent)
      assert.equal($('left').hidden, false)
      assert.ok($('scope').style.aspectRatio)
      click('aOnly')
      assert.equal($('split').value, '100')
      assert.equal($('direct').href, $('left').src)
      click('bOnly')
      assert.equal($('split').value, '0')
      assert.equal($('direct').href, $('right').src)
      for (const b of $('marks').children) b.click()
      assert.equal($('split').value, '50')
      if (mode === 'plate') {
        for (const id of Object.keys(shot.images).filter((key) => key !== 'native')) {
          select('engine', id)
          await new Promise((ok) => setImmediate(ok))
          assert.equal($('right').getAttribute('src'), shot.images[id])
          click('bOnly')
          assert.equal($('direct').href, $('right').src)
          assert.ok(w.location.hash.startsWith('#plate/' + shot.id + '/' + id + '/pixels/'))
          assert.ok(w.location.hash.includes('/wipe-0'))
        }
      }
      await new Promise((ok) => setImmediate(ok))
      close(where().get('from'), shot.moment + shot.at)
      if (meta.player)
        assert.equal(
          $('command').textContent,
          './Watch' +
            (shot.cue ? ' --cue ' + shot.cue : '') +
            ' --moment ' +
            shot.moment +
            ' --at ' +
            Math.round(shot.at * 1e8) / 1e8,
        )
      if (mode === 'wall') assert.ok(where().has('wall'))
      assert.ok(fs.existsSync(fileURLToPath($('direct').href)))
    }
  }
  if (meta.film.some((f) => f.id === 'crossing')) {
    click('crossing')
    assert.equal($('title').textContent, 'Across the join')
    assert.ok(movie.paused)
    if (meta.film.some((f) => f.id === 'wide-pass')) {
      $('marks').children[1].click()
      const exact = where().get('from')
      assert.ok(!$('panorama').hidden)
      click('panorama')
      assert.ok(movie.paused && movie.src.endsWith('wide-pass.mp4'))
      assert.equal(where().get('from'), exact)
    }
  }
  for (const shot of meta.film.filter((f) => f.windows)) {
    const wall = meta.wall.find((w) => w.id === shot.layout && w.cue === shot.cue)
    if (!wall) continue
    click('wallTab')
    choose(wall)
    const exact = Math.round((wall.at - shot.at) * 60) / 60
    assert.ok(!$('panorama').hidden)
    click('panorama')
    close(where().get('from'), shot.moment + shot.at + exact)
    assert.ok(movie.paused && movie.src.endsWith(shot.id + '.mp4'))
  }
  w.close()
  const at = meta.film.find((f) => f.id === 'encounter').turn.peak
  if (meta.film.find((f) => f.id === 'encounter').versions.unreal) {
    const scene = open('film/encounter/' + at + '/unreal/shore/eyes')
    scene.close(scene.movie.currentTime, at / 60)
    assert.ok(scene.movie.src.endsWith('unreal-encounter-shore.mp4'))
    assert.ok(scene.movie.style.transform.includes('scale('))
    scene.w.close()
    const still = open('plate/landing/unreal')
    await new Promise((ok) => setImmediate(ok))
    assert.ok(still.$('right').src.endsWith('landing-unreal.png'))
    assert.equal(still.$('engine').value, 'unreal')
    still.w.close()
  }
  const place = open('film/encounter/' + at + '/godot/shore/eyes/dim')
  place.close(place.movie.currentTime, at / 60)
  assert.ok(place.movie.paused && place.movie.src.endsWith('godot-encounter-shore.mp4'))
  assert.equal(place.$('cover').hidden, true)
  assert.equal(place.$('eye').getAttribute('aria-pressed'), 'true')
  assert.ok(place.where().has('locked') && place.where().has('dim'))
  if (meta.player) assert.ok(place.$('command').textContent.endsWith(' --locked --dim'))
  place.click('next')
  place.click('eye')
  place.click('dim')
  assert.equal(place.w.location.hash, '#film/encounter/' + (at + 1) + '/godot/shore')
  place.click('screen')
  place.go(34.315)
  place.click('screen')
  assert.equal(place.w.location.hash, '#film/encounter/2058/godot/shore')
  place.select('engine', 'native')
  assert.equal(place.w.location.hash, '#film/encounter/2058/shore')
  const again = open(place.w.location.hash.slice(1))
  again.close(again.movie.currentTime, 34.3)
  assert.ok(again.movie.paused && again.where().has('locked'))
  place.w.close()
  again.w.close()
  const zero = open('film/encounter/0')
  assert.ok(zero.movie.paused && zero.movie.readyState >= 2)
  zero.w.close()
  const outside = open('film/encounter/2304/godot')
  assert.equal(outside.movie.preload, 'none')
  assert.equal(outside.w.location.hash, '#film/encounter')
  outside.w.close()
  const fixed = open('film/encounter/213', true)
  fixed.close(fixed.movie.currentTime, 213 / 60)
  assert.ok(fixed.where().has('locked'))
  assert.equal(fixed.movie.paused, true)
  fixed.w.close()
  const moonlit = meta.film.find((f) => f.id === 'moonlit')
  const day = meta.clock?.returns?.day
  if (moonlit) {
    const viewer = open('film/moonlit/1440/godot/shore/dim')
    const { $, w, movie, click, close, where } = viewer
    assert.equal($('toClock').hidden, !day)
    if (day) {
      for (const fixed of [true, false]) {
        if (!fixed) click('locked')
        for (const t of [812, 989, 1011, 788]) {
          viewer.go(t - moonlit.at + 59 / 60)
          click('toClock')
          assert.equal(w.location.hash, '#clock/' + t + '/day' + (fixed ? '/shore' : '') + '/dim')
          assert.equal($('inFilm').hidden, false)
          assert.ok($('inFilm').textContent.includes('4K'))
          click('inFilm')
          assert.ok(movie.paused)
          assert.equal($('engine').value, 'godot')
          close(movie.currentTime, t - moonlit.at)
          assert.equal(where().has('locked'), fixed)
          assert.equal(where().has('dim'), true)
          assert.equal(where().has('moment'), false)
          close(where().get('from'), day.start + t)
        }
      }
      for (const second of [787, 1012]) {
        click('toClock')
        $('second').value = second
        $('second').dispatchEvent(new w.Event('input'))
        assert.ok($('inFilm').textContent.includes('13:08'))
        click('inFilm')
        close(movie.currentTime, 0)
      }
    }
    w.close()
  }
  const morning = open('clock/84')
  if (meta.clock) {
    const { w, $, click, movie } = morning
    const where = (id) => new URLSearchParams($(id).hash.slice(1))
    const visit = (time) => {
      $('second').value = time
      $('second').dispatchEvent(new w.Event('input'))
      $('second').dispatchEvent(new w.Event('change'))
    }
    assert.equal($('clockTab').hidden, false)
    assert.ok($('inFilm').hidden)
    assert.equal($('journey').hidden, false)
    assert.equal($('stage').hidden, true)
    assert.equal($('elapsed').value, '1:24')
    assert.ok(movie.paused)
    assert.equal($('directed').getAttribute('src'), 'clock/' + meta.clock.sheets.open[5] + '.webp')
    assert.equal(
      $('ordinarySky').getAttribute('src'),
      'clock/' + meta.clock.sheets.quiet[5] + '.webp',
    )
    for (const t of [0, 4, 5, 14, 15, 60, 84, 660, 922, 1199]) {
      visit(t)
      assert.equal(where('into').get('from'), String(4880 + t))
      assert.equal(where('without').get('from'), String(4880 + t))
      assert.ok(!where('into').has('natural') && where('without').has('natural'))
      if (meta.player) {
        assert.ok(!$('native').hidden && !$('quietCommand').hidden)
        assert.equal($('command').textContent, './Watch --moment ' + (4880 + t))
        assert.equal($('natural').textContent, './Watch --moment ' + (4880 + t) + ' --natural')
      }
      assert.equal(w.location.hash, '#clock/' + t)
      for (const id of ['directed', 'ordinarySky']) {
        const view = $(id)
        assert.ok(fs.existsSync(fileURLToPath(view.src)))
        assert.equal(view.style.left, -(t % 5) * 100 + '%')
        assert.equal(view.style.top, -(Math.floor(t / 5) % 3) * 100 + '%')
      }
    }
    click('locked')
    click('dim')
    assert.equal(w.location.hash, '#clock/1199/shore/dim')
    for (const id of ['into', 'without']) assert.ok(where(id).has('locked') && where(id).has('dim'))
    assert.equal(
      $('directed').getAttribute('src'),
      'clock/' + meta.clock.sheets.shore[79] + '.webp',
    )
    assert.equal(
      $('ordinarySky').getAttribute('src'),
      'clock/' + meta.clock.sheets.still[79] + '.webp',
    )
    const later = open(w.location.hash.slice(1))
    if (meta.player)
      assert.equal(later.$('natural').textContent, './Watch --moment 6079 --locked --dim --natural')
    assert.equal(later.$('elapsed').value, '19:59')
    assert.equal(later.$('dim').getAttribute('aria-pressed'), 'true')
    assert.equal(later.$('locked').getAttribute('aria-pressed'), 'true')
    later.w.close()
    for (const b of $('moments').children) {
      b.click()
      assert.equal(where('into').get('from'), String(4880 + Number(b.value)))
    }
    const returns = Object.entries(meta.clock.returns || {})
    const visitMenu = $('period')
    assert.equal(visitMenu.parentElement.hidden, returns.length === 0)
    assert.deepEqual(
      [...visitMenu.options].map((o) => o.value),
      ['first', ...returns.map(([day]) => day)],
    )
    for (const [day, scene] of returns) {
      visit(989)
      morning.select('period', day)
      assert.equal($('inFilm').hidden, !moonlit || day !== 'day')
      const moment = scene.start + 989
      assert.equal($('second').value, '989')
      assert.equal(w.location.hash, '#clock/989/' + day + '/shore/dim')
      for (const id of ['into', 'without', 'visit', 'plain']) {
        const t = ['visit', 'plain'].includes(id) ? scene.start : moment
        assert.equal(where(id).get('from'), String(t))
        assert.ok(where(id).has('locked') && where(id).has('dim'))
        assert.equal(where(id).has('natural'), ['without', 'plain'].includes(id))
      }
      if (meta.player) {
        const command = './Watch --moment ' + moment + ' --locked --dim'
        assert.equal($('command').textContent, command)
        assert.equal($('natural').textContent, command + ' --natural')
      }
      const restored = open(w.location.hash.slice(1))
      assert.equal(restored.$('period').value, day)
      assert.equal(restored.$('title').textContent, $('title').textContent)
      restored.w.close()
      for (const [camera, id] of [
        ['shore', 'directed'],
        ['still', 'ordinarySky'],
        ['open', 'directed'],
        ['quiet', 'ordinarySky'],
      ]) {
        if (camera === 'open') click('locked')
        const image = 'clock/' + day + '/' + scene.sheets[camera][65] + '.webp'
        assert.equal($(id).getAttribute('src'), image)
        assert.ok(fs.existsSync(fileURLToPath($(id).src)))
      }
      click('locked')
      for (const b of $('moments').children) {
        b.click()
        assert.equal(where('into').get('from'), String(scene.start + Number(b.value)))
      }
      morning.select('period', 'first')
      assert.equal(where('into').get('from'), String(4880 + Number($('second').value)))
    }
    const unknown = open('clock/84/unavailable/shore')
    assert.equal(unknown.w.location.hash, '#clock/84/shore')
    unknown.w.close()
    click('filmTab')
    assert.ok(visitMenu.parentElement.hidden)
    click('screen')
    assert.equal($('stage').hidden, false)
    assert.equal($('journey').hidden, true)
    assert.ok(!movie.paused && movie.src.endsWith('encounter-shore.mp4'))
    click('clockTab')
    assert.ok(movie.paused && !movie.hasAttribute('src'))
    click('wallTab')
    await new Promise((ok) => setImmediate(ok))
    assert.equal($('proof').hidden, false)
    assert.equal($('message').hidden, true)
    const reduced = open('clock/922', true)
    assert.equal(reduced.$('locked').getAttribute('aria-pressed'), 'true')
    reduced.w.close()
  } else {
    assert.ok(morning.$('clockTab').hidden && morning.$('journey').hidden)
    assert.equal(morning.$('title').textContent, 'Blue hour')
  }
  morning.w.close()
  const bad = open('xx/no')
  assert.equal(bad.$('title').textContent, 'Blue hour')
  bad.w.close()
  console.log(
    steps,
    'playhead and world-clock assertions,',
    known.size,
    'movies,',
    sizes.size,
    'full-size stills, fixed and moving starts checked',
  )
}
await test()
