-- Review only. The Python launcher checks every timeline and supplies the edit.
local mp = require 'mp'
local utils = require 'mp.utils'
local plan = utils.parse_json(os.getenv('MURMURATION_EDIT') or '')
if not plan then
    mp.msg.error('Start with review_selections.py')
    mp.commandv('quit', 1)
    return
end

local fps, length, count = plan.fps, plan.length, plan.count
local ids, views = {}, {}

local function clamp(n)
    return math.max(0, math.min(count * length - 1, n))
end

local function current()
    local t = mp.get_property_number('time-pos')
    local view = views[mp.get_property_number('vid')]
    if not t or not view then return end
    local n = clamp(math.floor(t * fps + 0.5))
    local part = math.floor(n / length)
    return n, view, part, view.cuts[part + 1]
end

local function timecode(n, cut)
    local frame = cut.first + n % length
    return string.format('%d:%02d:%02d', math.floor(frame / (60 * fps)),
        math.floor(frame / fps) % 60, frame % fps)
end

local function seek(n, pause)
    if pause then mp.set_property_bool('pause', true) end
    mp.commandv('seek', clamp(n) / fps, 'absolute+exact')
end

local function switch(key)
    return function()
        local n, view = current()
        if not n then return end
        mp.set_property_number('vid', ids[view.switches[key]])
        -- Each external track can have different keyframes.
        seek(n)
    end
end

local function step(delta)
    return function()
        local n = current()
        if n then seek(n + delta, true) end
    end
end

local function chapter(delta)
    return function()
        local _, _, part = current()
        if part then seek((part + delta) % count * length) end
    end
end

local function jump(part)
    return function() seek(part * length) end
end

local function weather()
    local n, _, part = current()
    -- The first three chapters share the same light, lens and flight clock.
    -- Match the exact frame within each visit, including when playing.
    if n and part < plan.weather then
        seek((part + 1) % plan.weather * length + n % length)
    end
end

local function picture()
    local _, _, part, cut = current()
    if cut then seek(part * length + cut.picture, true) end
end

local function identify()
    local n, view, _, cut = current()
    if cut then
        mp.osd_message(cut.title .. '  ·  ' .. view.label .. '  ·  ' .. timecode(n, cut), 1.8)
    end
end

local function edit(kind)
    return function()
        local n, _, _, cut = current()
        if not cut then return end
        mp.set_property_bool('pause', true)
        mp.commandv('run', plan.studio, cut.scene, '--' .. kind .. '-at', timecode(n, cut))
    end
end

mp.register_event('file-loaded', function()
    ids, views = {}, {}
    for _, track in ipairs(mp.get_property_native('track-list')) do
        local _, file = utils.split_path(track['external-filename'] or mp.get_property('path'))
        local name = file:match('^(.+)%.mp4$')
        if track.type == 'video' and plan.views[name] and not ids[name] then
            ids[name] = track.id
            views[track.id] = plan.views[name]
        end
    end
    for name in pairs(plan.views) do
        if not ids[name] then
            mp.msg.error('Expected a video track for ' .. name)
            mp.commandv('quit', 1)
            return
        end
    end
    local bind = mp.add_forced_key_binding
    local keys = 'Space plays  ·  C camera  ·  I scene time  ·  , . step  ·  Q quit'
    if plan.light then
        keys = keys .. '\nE Eclipse  ·  P Passage  ·  L lighting  ·  A illustration'
    elseif count == 1 then
        keys = keys .. '\nP pause at takeoff  ·  R restart'
    else
        keys = keys .. '\nNumbers choose a chapter  ·  R restart  ·  P illustration'
        if plan.weather then keys = keys .. '\nW weather in chapters 1 to 3' end
    end
    if plan.studio then
        keys = keys .. '\nStudio  ·  Enter still  ·  Ctrl+R clip  ·  Ctrl+T watch from here'
    end
    bind('?', 'help', function() mp.osd_message(keys, 6) end)
    bind('c', 'camera', switch('c'))
    bind('i', 'identify', identify)
    if plan.weather then bind('w', 'weather', weather) end
    bind('r', 'restart', chapter(0))
    bind('.', 'forward', step(1), {repeatable = true})
    bind(',', 'back', step(-1), {repeatable = true})
    if plan.light then
        bind('a', 'artwork', picture)
        bind('e', 'eclipse', switch('e'))
        bind('p', 'passage', switch('p'))
        bind('l', 'light', switch('l'))
    else
        bind('p', 'picture', picture)
    end
    if count > 1 then
        bind('PGUP', 'previous', chapter(-1))
        bind('PGDWN', 'next', chapter(1))
        for i = 1, count do
            bind(tostring(i % 10), 'part' .. i, jump(i - 1))
        end
    end
    if plan.studio then
        bind('ENTER', 'edit', edit('still'))
        bind('Ctrl+s', 'still', edit('still'))
        bind('Ctrl+r', 'clip', edit('clip'))
        bind('Ctrl+t', 'watch', edit('watch'))
    end
end)
