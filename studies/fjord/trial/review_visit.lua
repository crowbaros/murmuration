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

local function describe()
    local camera = current % 2 == 1 and 'From shore' or 'Moving camera'
    local sky = current <= 2 and 'Natural flight' or 'With spectacles'
    mp.osd_message(sky .. '  ·  ' .. camera .. '  ·  ' .. mp.get_property_osd('time-pos', ''), 1.6)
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
    mp.commandv('seek', t, 'absolute+exact')
    mp.osd_message(string.format('%s %d  ·  %02d:%04.1f', title, goal, math.floor(t / 60), t % 60), 1.6)
end

local function bind(key, name, stops, title)
    mp.add_forced_key_binding(key, 'next-' .. name, function() visit(stops, title, 1) end)
    mp.add_forced_key_binding(key:upper(), 'previous-' .. name, function() visit(stops, title, -1) end)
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
    if math.abs(mp.get_property_number('duration', 0) - 1200) < 1 / 60 then
        bind('r', 'passage', passages, 'Quiet passage')
        bind('b', 'crossing', crossings, 'Busy crossing')
        keys = keys .. '\nR quiet passages  ·  B busy crossings  ·  Shift to go back'
    end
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
