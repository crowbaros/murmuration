-- The films play at 60 fps. A half frame in Studio is one film step.
local mp = require 'mp'
local utils = require 'mp.utils'
local plan = utils.parse_json(os.getenv('MURMURATION_MINUTE'))
local cuts = plan.cuts
local last = cuts[#cuts]['end'] - 1
local ids, camera, repeating = {}

local function frame()
    local n = math.floor(mp.get_property_number('time-pos', 0) * 60 + 0.5)
    return math.max(0, math.min(last, n))
end

local function shot(n)
    for _, cut in ipairs(cuts) do
        if n < cut['end'] then return cut end
    end
end

local function loop(cut)
    repeating = cut
    mp.set_property('ab-loop-a', 'no')
    mp.set_property('ab-loop-b', 'no')
    if cut then
        mp.set_property_number('ab-loop-a', cut.start / 60)
        mp.set_property_number('ab-loop-b', cut['end'] / 60)
    end
end

local function seek(n)
    mp.commandv('seek', n / 60, 'absolute+exact')
end

local function hold(n)
    mp.set_property_bool('pause', true)
    n = math.max(0, math.min(last, n))
    if repeating and repeating ~= shot(n) then loop(shot(n)) end
    seek(n)
end

local function change()
    local n = frame()
    camera = camera == 'Moving' and 'Shore' or 'Moving'
    mp.set_property_number('vid', ids[camera])
    seek(n)
end

local function mark(cut, n)
    local offset = n - cut.start
    local k = cut.first * 30 + math.floor(offset / 2)
    local stamp = string.format('%d:%02d:%02d', math.floor(k/1800), math.floor(k/30)%60, k%30)
    if plan.exact and offset % 2 == 1 then return stamp .. '.50' end
    return stamp
end

local function edit(kind)
    return function()
        local n = frame()
        local cut = shot(n)
        local file = utils.join_path(plan.scenes, cut.scene .. '-' .. camera .. '.json')
        mp.set_property_bool('pause', true)
        mp.commandv('run', plan.studio, file, '--' .. kind .. '-at', mark(cut, n))
    end
end

local function describe()
    local n = frame()
    local cut = shot(n)
    if plan.exact then
        mp.osd_message(cut.title .. '  ·  ' .. camera .. '  ·  ' .. mark(cut, n), 2.5)
        return
    end
    local t = cut.first + (n - cut.start) / 60
    mp.osd_message(string.format('%s  ·  %s  ·  %d:%06.3f',
        cut.title, camera, math.floor(t/60), t%60), 2.5)
end

local function help()
    local lines = {
        'One minute on the inlet',
        '1   Inlet      2   The Divide      3   Dark water',
        '4   White ribbon      5   Sunset      6   Low sun',
        'C   Shore / flight      L   Loop shot      I   Time',
        'R   Start of shot      P   Picture      ,  .   Step',
        'Space   Play / pause      F   Full screen      Q   Leave',
    }
    if plan.studio then
        table.insert(lines, 'Studio    Ctrl+T   Watch    Enter   Still    Ctrl+R   Clip')
    end
    mp.osd_message(table.concat(lines, '\n'), 5)
end

mp.register_event('file-loaded', function()
    for _, track in ipairs(mp.get_property_native('track-list')) do
        if track.type == 'video' then
            local _, name = utils.split_path(track['external-filename'] or mp.get_property('path'))
            local view = name:match('^(.+)%.mp4$')
            ids[view] = track.id
            if track.selected then camera = view end
        end
    end
    if not camera or not ids.Moving or not ids.Shore then
        mp.msg.error('Expected both cameras')
        mp.commandv('quit', 1)
        return
    end
    local bind = mp.add_forced_key_binding
    bind('c', 'camera', change)
    for i, cut in ipairs(cuts) do
        local mark = cut.mark
        bind(tostring(i), 'shot-' .. i, function() hold(mark) end)
    end
    bind('r', 'restart', function() seek(shot(frame()).start) end)
    bind('p', 'picture', function() hold(shot(frame()).mark) end)
    bind('.', 'next-picture', function() hold(frame() + 1) end, {repeatable=true})
    bind(',', 'previous-picture', function() hold(frame() - 1) end, {repeatable=true})
    bind('l', 'loop-shot', function()
        if repeating then loop(nil) else loop(shot(frame())) end
        mp.osd_message(repeating and ('Repeat  ·  ' .. repeating.title) or 'Repeat off', 1.2)
    end)
    bind('i', 'describe', describe)
    bind('?', 'keys', help)
    if plan.studio then
        bind('Ctrl+t', 'watch', edit('watch'))
        bind('ENTER', 'edit', edit('still'))
        bind('Ctrl+s', 'still', edit('still'))
        bind('Ctrl+r', 'clip', edit('clip'))
    end
end)
