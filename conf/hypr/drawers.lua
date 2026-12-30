-- Drawers: Hyprland's special workspaces, one per workspace and one shared by
-- all. Installed as ~/.config/hypr/drawers.lua by
-- users/features/hyprland-drawers.nix, which also binds the keys.

local M = {}

local PREFIX = "special:"
local COMMON = { name = "drawer-common", label = "Shared drawer" }

-- A named workspace has no number since Hyprland 0.57, and a negative one before
local function is_numbered(workspace)
  return workspace.id ~= nil and workspace.id > 0
end

-- The drawer of a workspace, named after its number. Not for a workspace that
-- has a name instead: Hyprland gives its (negative) number to another one once
-- it is gone, and its windows would end up behind the wrong key.
local function drawer_of(workspace)
  if not is_numbered(workspace) then
    return { name = "drawer-name-" .. workspace.name, label = "Drawer " .. workspace.name }
  end
  local id = string.format("%d", workspace.id)
  return { name = "drawer-" .. id, label = "Drawer " .. id }
end

local function window_count(drawer)
  for _, workspace in ipairs(hl.get_workspaces()) do
    if workspace.name == PREFIX .. drawer.name then
      return workspace.windows
    end
  end
  return 0
end

-- One message at a time: going through several workspaces must not pile them up
local last_message = nil
local function show(text)
  if last_message and last_message:is_alive() then
    last_message:dismiss()
  end
  last_message = hl.notification.create({ text = text, duration = 2000, icon = "info" })
end

local function show_content(drawer)
  local count = window_count(drawer)
  if count == 0 then
    show(drawer.label .. " is empty")
  else
    show(string.format("%s: %d window%s", drawer.label, count, count > 1 and "s" or ""))
  end
end

local function close_open_drawer()
  local open = hl.get_active_special_workspace()
  if open then
    hl.dispatch(hl.dsp.workspace.toggle_special((open.name:gsub("^" .. PREFIX, ""))))
  end
end

local function toggle(drawer)
  local open = hl.get_active_special_workspace()
  local is_open = open and open.name == PREFIX .. drawer.name
  -- Hyprland would open an empty drawer, which only darkens the screen
  if not is_open and window_count(drawer) == 0 then
    show_content(drawer)
    return
  end
  hl.dispatch(hl.dsp.workspace.toggle_special(drawer.name))
end

local function move_active_window(drawer)
  local window = hl.get_active_window()
  local workspace = hl.get_active_workspace()
  if not window or not workspace then
    return
  end
  if window.pinned then
    -- Hyprland refuses to move it to a special workspace, without a word
    show("Pinned window: it cannot go in a drawer")
    return
  end
  if window.workspace and window.workspace.name == PREFIX .. drawer.name then
    -- Named workspaces go by name: Hyprland reads a negative number as relative
    local target = is_numbered(workspace) and string.format("%d", workspace.id) or "name:" .. workspace.name
    hl.dispatch(hl.dsp.window.move({ workspace = target }))
  else
    local monitor = hl.get_active_monitor()
    hl.dispatch(hl.dsp.window.move({ workspace = PREFIX .. drawer.name, follow = false }))
    -- Hyprland may have given the focus to the screen that showed this drawer
    -- last, or to the pointer's: the drawer opens on the screen in use
    local focused = hl.get_active_monitor()
    if monitor and (not focused or focused.id ~= monitor.id) then
      hl.dispatch(hl.dsp.focus({ monitor = monitor.name }))
    end
    -- Opening it also replaces the other drawer, when the window comes from it
    local open = hl.get_active_special_workspace()
    if not open or open.name ~= PREFIX .. drawer.name then
      hl.dispatch(hl.dsp.workspace.toggle_special(drawer.name))
    end
    hl.dispatch(hl.dsp.focus({ window = "address:" .. window.address }))
  end
end

-- The pointer may have drifted to another screen, an empty one: that screen is
-- then the active one, although the window still has the keyboard
local function on_its_screen(action)
  return function()
    local window, monitor = hl.get_active_window(), hl.get_active_monitor()
    if window and window.monitor and (not monitor or monitor.id ~= window.monitor.id) then
      hl.dispatch(hl.dsp.focus({ monitor = window.monitor.name }))
      hl.dispatch(hl.dsp.focus({ window = "address:" .. window.address }))
    end
    action()
  end
end

local function with_own_drawer(action)
  return function()
    local workspace = hl.get_active_workspace()
    if workspace then
      action(drawer_of(workspace))
    end
  end
end

-- For the overview: shows a drawer by its name, on the workspace it belongs to,
-- since elsewhere the shortcuts would act on another drawer. With a window, goes
-- to that window; without, a drawer already open is hidden.
function M.reveal(name, address)
  local drawer = COMMON
  local number, title = name:match("^drawer%-(%d+)$"), name:match("^drawer%-name%-(.+)$")
  if number or title then
    drawer = { name = name, label = "Drawer " .. (number or title) }
    local current = hl.get_active_workspace()
    if not current or drawer_of(current).name ~= name then
      hl.dispatch(hl.dsp.focus({ workspace = number or "name:" .. title }))
    end
  end
  local open = hl.get_active_special_workspace()
  if not address or not open or open.name ~= PREFIX .. drawer.name then
    toggle(drawer)
  end
  if address then
    hl.dispatch(hl.dsp.focus({ window = "address:" .. address }))
  end
end

M.toggle = with_own_drawer(toggle)
M.move = on_its_screen(with_own_drawer(move_active_window))
M.toggle_common = function() toggle(COMMON) end
M.move_common = on_its_screen(function() move_active_window(COMMON) end)

hl.config({ binds = { hide_special_on_workspace_change = true } })

hl.on("workspace.active", function(workspace)
  local monitor = hl.get_active_monitor()
  if not monitor or not workspace.monitor or workspace.monitor.id ~= monitor.id then
    return
  end
  -- The setting above covers the shortcuts, not the touchpad swipe
  close_open_drawer()
  local drawer = drawer_of(workspace)
  if window_count(drawer) > 0 then
    show_content(drawer)
  end
end)

return M
