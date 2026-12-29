-- Only a multi-programme Review kit loads this script. The launcher
-- verifies a new selection and starts its viewer with fresh settings.
local mp = require 'mp'
local utils = require 'mp.utils'
local ok, input = pcall(require, 'mp.input')
if not ok or not input.select then return end

local list = utils.parse_json(os.getenv('MURMURATION_PROGRAMMES') or '')
local name = os.getenv('MURMURATION_PROGRAMME')
if type(list) ~= 'table' or #list < 2 or #list > 13 or not name then return end
local items, current = {}
for i, film in ipairs(list) do
    -- Status 90 carries the position from a short film to Long evening.
    local code = i < 10 and 80 + i or 81 + i
    if type(film) ~= 'table' or type(film.name) ~= 'string' or
       type(film.title) ~= 'string' or film.code ~= code then return end
    items[i] = film.title
    if film.name == name then current = i end
end
if not current then return end

local function choose()
    local resume = not mp.get_property_bool('pause')
    mp.set_property_bool('pause', true)
    -- A help message can otherwise remain visible over the film list.
    mp.osd_message('', 0)
    input.select({
        prompt = 'Choose a film by name  ›  ',
        items = items,
        console_opt_overrides = {
            background_alpha = 52, padding = 14,
            focused_color = '#14232c', focused_back_color = '#d2ebef',
        },
        default_item = current,
        submit = function(i)
            if i ~= current and list[i] then
                resume = false
                mp.commandv('quit', list[i].code)
            end
        end,
        closed = function()
            if resume then mp.set_property_bool('pause', false) end
        end,
    })
end

mp.add_forced_key_binding('TAB', 'programmes', choose)
mp.set_property_bool('user-data/murmuration-programmes', true)
