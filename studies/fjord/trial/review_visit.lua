-- All four takes have the same 30 Hz timeline. Start paused on the fixed,
-- natural flight. The chapter marks in the first file serve every view.
local mp = require 'mp'
local utils = require 'mp.utils'
local views = {}
local current = 1
local filenames = {
    'open-shore.mp4', 'open-moving.mp4',
    'evening-shore.mp4', 'evening-moving.mp4',
}

local function mark(now)
    local frame = math.max(0, math.min(35999, math.floor(now * 30 + 0.5)))
    return string.format('%d:%02d:%02d', math.floor(frame / 1800),
        math.floor(frame / 30) % 60, frame % 30)
end

local function describe(time)
    local camera = current % 2 == 1 and 'From shore' or 'Moving camera'
    local sky = current <= 2 and 'Natural flight' or 'With spectacles'
    mp.osd_message(sky .. '  ·  ' .. camera .. '  ·  ' .. mark(time or mp.get_property_number('time-pos', 0)), 1.6)
end

-- The same clock as Studio, limited to pictures in the uncut recording.
-- Round milliseconds in integers so a half frame always goes forward.
local function destination(text)
    text = text:match('^%s*(.-)%s*$'):gsub(',', '.')
    local m, s, f = text:match('^(%d%d?):([0-5]%d):([0-2]%d)$')
    if f then
        if tonumber(m) >= 20 then return end
        return (tonumber(m) * 60 + tonumber(s)) * 30 + tonumber(f)
    end

    local whole, fraction = text:match('^(.-)%.(%d%d?%d?)$')
    if not whole then whole, fraction = text, '' end
    m, s = whole:match('^(%d%d?):([0-5]%d)$')
    local seconds
    if m then
        seconds = tonumber(m) * 60 + tonumber(s)
    elseif whole:match('^%d%d?%d?%d?$') then
        seconds = tonumber(whole)
    elseif whole == '' and fraction ~= '' then
        seconds = 0
    end
    if not seconds or seconds >= 1200 then return end
    local ms = tonumber((fraction .. '000'):sub(1, 3))
    return math.min(35999, seconds * 30 + math.floor((ms * 30 + 500) / 1000))
end

local function jump(input)
    local resume = not mp.get_property_bool('pause')
    mp.set_property_bool('pause', true)
    input.get({
        prompt = 'Go to time  ›  ',
        keep_open = true,
        opened = function()
            input.set_log({'Try 13:36:10 or 816.333  ·  Enter to jump  ·  Esc to cancel'})
        end,
        submit = function(text)
            local frame = destination(text)
            if not frame then
                input.set_log({'Choose a time before 20:00. Use frames 00 to 29.',
                    'Try 13:36:10 or 816.333  ·  Esc to cancel'})
                return
            end
            resume = false
            input.terminate()
            mp.commandv('seek', frame / 30, 'absolute+exact')
            describe(frame / 30)
        end,
        closed = function()
            if resume then mp.set_property_bool('pause', false) end
        end,
    })
end

local function select(index)
    local time = mp.get_property_number('time-pos')
    if not time or not views[index] then return end
    current = index
    mp.set_property_number('vid', views[current])
    -- Changing an external track can land on a keyframe. Seek the next
    -- decoder to the picture we were actually looking at.
    mp.commandv('seek', time, 'absolute+exact')
    describe(time)
end

-- One quieter half-minute per four minutes, measured across all four
-- recordings. Keep the current view and pause state when changing places.
local passages = {180, 360, 540, 780, 960}
-- Compare the same wingbeat even when the other camera is much quieter.
local crossings = {56, 13816 / 30, 817, 945.3, 1060.3}
-- Frames of the uncut moving recording, checked against its Studio scene.
-- Use the same points on all four tracks for a direct comparison.
local figures = {1709 / 30, 7304 / 30, 13707 / 30, 20472 / 30, 24490 / 30, 34634 / 30}
local names = {'The Passage', 'The Feather', 'The Stillness', 'The Great Crow',
    'The Last Bird', 'The Inversion'}

local function figure(index)
    local name = names[index]
    if current <= 2 then return name .. '  ·  spectacles off' end
    if current == 3 and name == 'The Last Bird' then return 'Across the inlet' end
    return name
end

local function visit(stops, title, step)
    local now = mp.get_property_number('time-pos')
    if not now then return end
    local first = step > 0 and 1 or #stops
    local last = step > 0 and #stops or 1
    local goal = first
    for i = first, last, step do
        if (stops[i] - now) * step > 1 / 60 then
            goal = i
            break
        end
    end
    local t = stops[goal]
    if stops == figures then mp.set_property_bool('pause', true) end
    mp.commandv('seek', t, 'absolute+exact')
    if stops == figures then
        mp.osd_message(figure(goal) .. '  ·  ' .. mark(t), 1.8)
        return
    end
    mp.osd_message(string.format('%s %d  ·  %02d:%04.1f', title, goal, math.floor(t / 60), t % 60), 1.6)
end

local function bind(key, name, stops, title)
    mp.add_forced_key_binding(key, 'next-' .. name, function() visit(stops, title, 1) end)
    mp.add_forced_key_binding(key:upper(), 'previous-' .. name, function() visit(stops, title, -1) end)
end

local function editor(launcher, kind)
    local folder = utils.split_path(mp.get_property('path'))
    return function()
        local now = mp.get_property_number('time-pos')
        if not now then return end
        local vid = mp.get_property_number('vid')
        for index, track in pairs(views) do
            if track == vid then
                mp.set_property_bool('pause', true)
                local scene = filenames[index]:gsub('%.mp4$', '.json')
                mp.commandv('run', launcher, utils.join_path(folder, scene), '--' .. kind .. '-at', mark(now))
                return
            end
        end
    end
end

mp.register_event('file-loaded', function()
    for _, track in ipairs(mp.get_property_native('track-list')) do
        if track.type == 'video' then
            local _, name = utils.split_path(track['external-filename'] or mp.get_property('path'))
            for index, filename in ipairs(filenames) do
                if name == filename then views[index] = track.id end
            end
        end
    end
    for i = 1, 4 do
        if not views[i] then
            mp.msg.error('Expected four matching Fjord recordings')
            mp.commandv('quit', 1)
            return
        end
    end
    local keys = 'Space to play  ·  C camera  ·  S spectacles  ·  I view'
    local studio = os.getenv('MURMURATION_REVIEW_STUDIO')
    if math.abs(mp.get_property_number('duration', 0) - 1200) < 1 / 60 then
        local ok, input = pcall(require, 'mp.input')
        if ok and input.get and input.set_log and input.terminate then
            mp.add_forced_key_binding('j', 'jump', function() jump(input) end)
            keys = keys .. '  ·  J go to time'
        end
        bind('r', 'passage', passages, 'Quiet passage')
        bind('b', 'crossing', crossings, 'Busy crossing')
        bind('g', 'spectacle', figures)
        keys = keys .. '\nG spectacle times  ·  R quiet  ·  B crossings  ·  Shift to go back'
        if studio then
            mp.add_forced_key_binding('ENTER', 'edit', editor(studio, 'still'))
            mp.add_forced_key_binding('Ctrl+s', 'still', editor(studio, 'still'))
            mp.add_forced_key_binding('Ctrl+r', 'clip', editor(studio, 'clip'))
            mp.add_forced_key_binding('Ctrl+t', 'watch', editor(studio, 'watch'))
            keys = keys .. '\nStudio  ·  Enter still  ·  Ctrl+R clip  ·  Ctrl+T watch from here'
        end
    elseif studio then
        -- The excerpts start partway through the flight.
        mp.msg.error('To edit in Studio, use the four uncut twenty-minute recordings.')
        mp.commandv('quit', 1)
        return
    end
    if mp.get_property_bool('user-data/murmuration-programmes', false) then
        keys = keys .. '\nTab  ·  Choose a film'
    end
    mp.add_forced_key_binding('?', 'help', function() mp.osd_message(keys, 6) end)
    mp.osd_message(keys, 3)
end)

mp.add_forced_key_binding('c', 'camera', function()
    select(current + (current % 2 == 1 and 1 or -1))
end)
mp.add_forced_key_binding('s', 'spectacles', function()
    select(current + (current <= 2 and 2 or -2))
end)
mp.add_forced_key_binding('i', 'view', function() describe() end)
mp.add_forced_key_binding('PGUP', 'previous', function() mp.commandv('add', 'chapter', -1) end)
mp.add_forced_key_binding('PGDWN', 'next', function() mp.commandv('add', 'chapter', 1) end)
