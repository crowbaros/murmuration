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
local mix = 1
local repeating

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

local function repeat_part(part)
    -- End the old interval first. Otherwise a jump backwards can leave
    -- both points active with the new start and the previous end.
    mp.set_property('ab-loop-b', 'no')
    if part then
        mp.set_property_number('ab-loop-a', part * length / fps)
        mp.set_property_number('ab-loop-b', (part + 1) * length / fps)
    else
        mp.set_property('ab-loop-a', 'no')
    end
    repeating = part
end

local function toggle_repeat()
    local _, _, part, cut = current()
    if not cut then return end
    if repeating then
        repeat_part(nil)
        mp.osd_message('Play through', 1.2)
    else
        repeat_part(part)
        mp.osd_message('Repeat  ·  ' .. cut.title, 1.2)
    end
end

local function seek(n, pause)
    if pause then mp.set_property_bool('pause', true) end
    n = clamp(n)
    local part = math.floor(n / length)
    if repeating and part ~= repeating then repeat_part(part) end
    mp.commandv('seek', n / fps, 'absolute+exact')
end

local function sound_label()
    local prefix = mp.get_property_number('aid') and '' or 'Silent  ·  M for '
    return prefix .. plan.mixes[mix]
end

local function listen(choice)
    return function()
        local n, view = current()
        if not n then return end
        local playing = mp.get_property_number('aid')
        if choice then mix = choice end
        if not choice and playing then
            mp.set_property('aid', 'no')
            seek(n)
        elseif not choice or playing then
            mp.set_property_number('aid', view.audio[mix])
            seek(n)
        end
        mp.osd_message(sound_label(), 1.2)
    end
end

local function switch(key)
    return function()
        local n, view = current()
        if not n then return end
        local next_id = ids[view.switches[key]]
        local listening = plan.mixes and mp.get_property_number('aid')
        mp.set_property_number('vid', next_id)
        if listening then
            mp.set_property_number('aid', views[next_id].audio[mix])
        end
        -- Each external track can have different keyframes.
        seek(n)
    end
end

local function step(delta)
    return function()
        local n = current()
        if not n then return end
        if repeating then
            seek(repeating * length + (n + delta) % length, true)
        else
            seek(n + delta, true)
        end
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

local menu_ok, input = pcall(require, 'mp.input')
local function choose_picture()
    local _, view, part = current()
    if not view then return end
    local items = {}
    for i, cut in ipairs(view.cuts) do
        local stamp = timecode(cut.picture, cut):gsub('^(%d:)', '0%1')
        items[i] = string.format('%d    %s    %s', i % 10, stamp, cut.title)
    end
    local resume = not mp.get_property_bool('pause')
    mp.set_property_bool('pause', true)
    mp.osd_message('', 0)
    input.select({
        prompt = 'Find a picture by name  ›  ',
        items = items,
        console_opt_overrides = {
            background_alpha = 52, padding = 14,
            focused_color = '#14232c', focused_back_color = '#d2ebef',
        },
        default_item = part + 1,
        submit = function(i)
            local cut = view.cuts[i]
            if cut then
                resume = false
                seek((i - 1) * length + cut.picture, true)
            end
        end,
        closed = function()
            if resume then mp.set_property_bool('pause', false) end
        end,
    })
end

local function identify()
    local n, view, _, cut = current()
    if cut then
        local info = cut.title .. '  ·  ' .. view.label .. '  ·  ' .. timecode(n, cut)
        if plan.mixes then info = info .. '\n' .. sound_label() end
        if repeating then info = info .. '  ·  Repeat' end
        if cut.uncut then info = info .. '\nU to continue in Long evening' end
        mp.osd_message(info, 1.8)
    end
end

local function uncut()
    local n, view, part, cut = current()
    if not cut then return end
    mp.set_property_bool('pause', true)
    if not cut.uncut then
        local other = plan.views[view.switches.c].cuts[part + 1]
        local hint = other.uncut and 'C for the matching camera' or 'Ctrl+T to fly on in Studio'
        mp.osd_message('This view isn’t in Long evening  ·  ' .. hint, 2.4)
        return
    end
    -- Review checks the new film before opening this view and flight frame.
    local file = io.open(plan.uncut, 'w')
    local saved = file and file:write(string.format('%d:%05d\n', cut.uncut, cut.first + n % length))
    if file and file:close() and saved then
        mp.commandv('quit', 90)
    else
        mp.osd_message('Could not open Long evening', 2)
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
    ids, views, mix, repeating = {}, {}, 1, nil
    for _, view in pairs(plan.views) do view.audio = {} end
    for _, track in ipairs(mp.get_property_native('track-list')) do
        local _, file = utils.split_path(track['external-filename'] or mp.get_property('path'))
        local name = file:match('^(.+)%.mp4$')
        if track.type == 'video' and plan.views[name] and not ids[name] then
            ids[name] = track.id
            views[track.id] = plan.views[name]
        elseif plan.mixes and track.type == 'audio' and plan.views[name] then
            -- ff-index is local to each verified movie. mpv track IDs are global.
            local index = track['ff-index']
            if index then plan.views[name].audio[index] = track.id end
        end
    end
    for name, view in pairs(plan.views) do
        if not ids[name] then
            mp.msg.error('Expected a video track for ' .. name)
            mp.commandv('quit', 1)
            return
        end
        for index, label in ipairs(plan.mixes or {}) do
            if not view.audio[index] then
                mp.msg.error('Missing ' .. label .. ' track for ' .. name)
                mp.commandv('quit', 1)
                return
            end
        end
    end
    local bind = mp.add_forced_key_binding
    local keys = 'Space plays  ·  C camera  ·  I scene time  ·  , . step  ·  Q quit'
    if plan.light then
        keys = keys .. '\nE Eclipse  ·  P Passage  ·  L lighting  ·  A illustration'
    elseif plan.mixes then
        keys = keys .. '\nP pause at the wingbeat  ·  R restart  ·  M sound\n'
        for i, name in ipairs(plan.mixes) do
            keys = keys .. i .. ' ' .. name .. '   '
            bind(tostring(i), 'mix' .. i, listen(i))
        end
        bind('m', 'sound', listen())
        -- mpv's normal track list spans both files. Keep these keys paired too.
        bind('SHARP', 'next-mix', function() listen(mix % #plan.mixes + 1)() end)
        bind('_', 'next-camera', switch('c'))
    elseif count == 1 then
        keys = keys .. '\nP pause at takeoff  ·  R restart'
    else
        keys = keys .. '\nNumbers choose a chapter  ·  R restart  ·  P illustration  ·  L repeat'
        if menu_ok and input.select then
            keys = keys .. '\nG choose a picture by name'
            bind('g', 'choose-picture', choose_picture)
        end
        if plan.weather then keys = keys .. '\nW weather in chapters 1 to 3' end
    end
    if plan.studio then
        keys = keys .. '\nStudio  ·  Enter still  ·  Ctrl+R clip  ·  Ctrl+T watch from here'
    end
    if plan.uncut then
        keys = keys .. '\nU continue in Long evening where the view matches'
        bind('u', 'uncut', uncut)
    end
    if mp.get_property_bool('user-data/murmuration-programmes', false) then
        keys = keys .. '\nTab  ·  Choose a film'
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
        bind('l', 'repeat-shot', toggle_repeat)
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
