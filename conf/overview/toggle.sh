# Opens or closes the overview, and starts it when it is not running: nothing
# runs before the first use, and a crash is repaired by the next key press.
# The shell's folder is given as $1 by users/features/hyprland-overview.nix.
shell=$1
# Hyprland's own folder: one per session, removed when it ends
run=$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE

# Two quick key presses must not start two of them
exec 9> "$run/overview.lock"
flock --timeout 10 9

call() {
  timeout 2 quickshell ipc --path "$shell" call overview "$1" > /dev/null 2>&1 9>&-
}

if call toggle; then
  exit 0
fi

# What is left may be stuck, with the keyboard, or come from an older version
# that no longer answers under this path
old=$(cat "$run/overview.pid" 2> /dev/null || true)
if [ -n "$old" ] && tr '\0' ' ' < "/proc/$old/cmdline" 2> /dev/null | grep -q 'quickshell.*hyprland-overview'; then
  kill -KILL "$old"
fi

# Without Quickshell's crash handler: it would open a report window and restart
# the program under a command line that the check above does not recognise
QS_DISABLE_CRASH_HANDLER=1 setsid quickshell --path "$shell" > /dev/null 2>&1 9>&- &
new=$!
echo "$new" > "$run/overview.pid"

for _ in $(seq 50); do
  if call open; then
    exit 0
  fi
  kill -0 "$new" 2> /dev/null || break
  sleep 0.1
done
hyprctl notify 3 5000 0 "La vue d'ensemble ne démarre pas" > /dev/null
exit 1
