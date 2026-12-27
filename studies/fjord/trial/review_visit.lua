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

local function visit(step)
    local now = mp.get_property_number('time-pos')
    if not now then return end
    local first = step > 0 and 1 or #passages
    local last = step > 0 and #passages or 1
    local goal = first
    for i = first, last, step do
        if (passages[i] - now) * step > 1 / 60 then
            goal = i
            break
        end
    end
    local t = passages[goal]
    mp.commandv('seek', t, 'absolute+exact')
    mp.osd_message(string.format('Quiet passage %d  ·  %02d:%02d', goal, math.floor(t / 60), t % 60), 1.6)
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
        mp.add_forced_key_binding('r', 'next-passage', function() visit(1) end)
        mp.add_forced_key_binding('R', 'previous-passage', function() visit(-1) end)
        keys = keys .. '  ·  R quiet passages'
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
