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

local function describe()
    local camera = current % 2 == 1 and 'From shore' or 'Moving camera'
    local sky = current <= 2 and 'Natural flight' or 'With spectacles'
    mp.osd_message(sky .. '  ·  ' .. camera .. '  ·  ' .. mark(mp.get_property_number('time-pos', 0)), 1.6)
end

local function select(index)
    local time = mp.get_property_number('time-pos')
    if not time or not views[index] then return end
    current = index
    mp.set_property_number('vid', views[current])
    -- Changing an external track can land on a keyframe. Seek the next
    -- decoder to the picture we were actually looking at.
    mp.commandv('seek', time, 'absolute+exact')
    describe()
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
    mp.add_forced_key_binding('?', 'help', function() mp.osd_message(keys, 6) end)
    mp.osd_message(keys, 3)
end)

mp.add_forced_key_binding('c', 'camera', function()
    select(current + (current % 2 == 1 and 1 or -1))
end)
mp.add_forced_key_binding('s', 'spectacles', function()
    select(current + (current <= 2 and 2 or -2))
end)
mp.add_forced_key_binding('i', 'view', describe)
mp.add_forced_key_binding('PGUP', 'previous', function() mp.commandv('add', 'chapter', -1) end)
mp.add_forced_key_binding('PGDWN', 'next', function() mp.commandv('add', 'chapter', 1) end)
