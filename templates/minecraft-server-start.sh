#!/usr/bin/env bash

# ============================================================
#  start.sh — Server launcher (tmux + optional Playit + start.d/)
#
#  Usage : ./start.sh
#
#  Runs the server in a tmux session, "mc" unless MC_SESSION says otherwise:
#    - Window "minecraft" : interactive server console (the first window)
#    - Window "playit"    : Playit tunnel, unless PLAYIT=0
#    - One window per executable file in ./start.d/ (a bot, for example)
#
#  If the session already exists, start.sh attaches to it instead of
#  starting a second server.
#
#  Switch windows          : Ctrl+B then the window number (or n / p)
#  Detach without stopping : Ctrl+B then D
#  Reattach                : ./start.sh  (or tmux attach -t mc)
# ============================================================

set -u

# -P: the physical path, so that a folder reached through a symbolic link
# still matches the folder its tmux session records.
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
SELF="$SCRIPT_DIR/$(basename "$0")"
RUNNING_MARKER="$SCRIPT_DIR/.server_running"

# ------------------------------------------------------------
#  Inside the session: the server loop (window "minecraft").
#  The session name and tmux's path are passed as arguments, not read
#  from the environment, because tmux does not pass the caller's on.
# ------------------------------------------------------------
if [[ "${1:-}" == "--server-loop" ]]
then
    SESSION="$2"
    TMUX_BIN="$3"
    # Only this process owns the marker: detaching from tmux must not
    # remove it while the server is still running.
    trap 'rm -f "$RUNNING_MARKER"' EXIT
    # A handler, not an ignore: Ctrl+C still reaches Java, and the loop asks
    # whether to restart once Java has exited. The flag lets a Ctrl+C typed
    # at that question mean "stop", not an empty answer, which would restart.
    interrupted=0
    trap 'interrupted=1' INT

    cd "$SCRIPT_DIR" || exit 1
    inhibit=()
    if command -v systemd-inhibit >/dev/null
    then
        inhibit=(systemd-inhibit --what=idle:sleep:handle-lid-switch --who="Minecraft" --why="Server active")
    fi

    while true
    do
        echo "--- Starting the server ---"
        touch "$RUNNING_MARKER"
        started=$SECONDS
        # nix-shell puts the JDK of minecraft-kit.json on PATH, whatever
        # environment the tmux server was started with.
        "${inhibit[@]}" nix-shell "$SCRIPT_DIR/shell.nix" --run './run.sh nogui'
        rm -f "$RUNNING_MARKER"
        ran=$(( SECONDS - started ))
        echo "Server stopped or crashed."

        # sleep_mode.sh (run by hand, never by start.sh) asks for no restart
        if [[ -f "$SCRIPT_DIR/.sleep_stop" ]]
        then
            rm -f "$SCRIPT_DIR/.sleep_stop"
            echo "Stop requested by sleep mode — not restarting."
            break
        fi

        # A bot (!restart) asks for an immediate restart
        if [[ -f "$SCRIPT_DIR/.auto_restart" ]]
        then
            rm -f "$SCRIPT_DIR/.auto_restart"
            echo "Automatic restart requested — restarting now."
            continue
        fi

        restartChoice=""
        interrupted=0
        if (( ran < 30 ))
        then
            # A server that stops this fast is failing (a port in use, a
            # wrong option...): restarting it unattended every 10 seconds
            # would only repeat the failure, so this question has no timeout.
            read -r -p "The server stopped after ${ran}s. Restart it? (y/N): " restartChoice
            if [[ "$restartChoice" != "y" && "$restartChoice" != "Y" ]]
            then
                echo "Stopping for good."
                break
            fi
        else
            read -r -t 10 -p "Restart the server? (Y/n) (Auto-restart in 10s): " restartChoice
            if (( interrupted )) || [[ "$restartChoice" == "n" || "$restartChoice" == "N" ]]
            then
                echo "Stopping for good."
                break
            fi
        fi
        echo "Restarting..."
    done
    rm -f "$RUNNING_MARKER"
    # Ends the extras (start.d/, Playit) together with the server.
    "$TMUX_BIN" kill-session -t "=$SESSION" 2>/dev/null
    exit 0
fi

# ------------------------------------------------------------
#  Outside the session: create it, or attach to it.
# ------------------------------------------------------------
SESSION="${MC_SESSION:-mc}"
# tmux silently turns "." and ":" in a session name into "_", after which
# the name given here would no longer find the session.
if [[ ! "$SESSION" =~ ^[A-Za-z0-9_-]+$ ]]
then
    echo "start.sh: MC_SESSION may only use letters, digits, '_' and '-' (got '$SESSION')." >&2
    exit 1
fi

for required in shell.nix run.sh
do
    if [[ ! -f "$SCRIPT_DIR/$required" ]]
    then
        echo "start.sh: $SCRIPT_DIR/$required is missing (see setup-minecraft-server)." >&2
        exit 1
    fi
done

# tmux is not installed system-wide: it comes from shell.nix. Only its path
# is taken from there; tmux itself runs from this environment, because a
# tmux server started inside nix-shell keeps nix-shell's TMPDIR, a folder
# deleted as soon as that nix-shell exits, and every nix-shell later started
# in the session then fails.
TMUX_BIN="$(command -v tmux || true)"
if [[ -z "$TMUX_BIN" ]]
then
    TMUX_BIN="$(nix-shell "$SCRIPT_DIR/shell.nix" --run 'command -v tmux' 2>/dev/null | tail -n 1)"
fi
if [[ ! -x "$TMUX_BIN" ]]
then
    echo "start.sh: tmux not found, neither on PATH nor in $SCRIPT_DIR/shell.nix." >&2
    exit 1
fi
tmux() {
    "$TMUX_BIN" "$@"
}

attach() {
    if [[ -n "${TMUX:-}" ]]
    then
        tmux switch-client -t "=$SESSION"
    else
        tmux attach-session -t "=$SESSION"
    fi
}

# "=" asks tmux for this exact name: without it, "mc" would also match a
# session called "mctest".
if tmux has-session -t "=$SESSION" 2>/dev/null
then
    # list-sessions, not display-message: without an attached client the
    # latter does not give the session's folder.
    owner="$(tmux list-sessions -F '#{session_name}	#{session_path}' | awk -F '\t' -v name="$SESSION" '$1 == name { print $2 }')"
    if [[ "$owner" != "$SCRIPT_DIR" ]]
    then
        echo "start.sh: the session '$SESSION' belongs to the server in $owner." >&2
        echo "To run this one next to it: MC_SESSION=<another name> ./start.sh" >&2
        exit 1
    fi
    echo "Session '$SESSION' already exists: attaching to it (the server is not restarted)."
    attach
    exit $?
fi

# Java stops at once while the EULA is not accepted, and the loop below would
# then restart it every 10 seconds.
if ! tr -d '\r' 2>/dev/null < "$SCRIPT_DIR/eula.txt" | grep -qix 'eula=true'
then
    echo "start.sh: the Minecraft EULA is not accepted. Read https://aka.ms/MinecraftEULA, then write eula=true in $SCRIPT_DIR/eula.txt." >&2
    exit 1
fi

# nix-shell registers nothing with Nix's garbage collector, and nix.gc runs
# every week. Files a running process uses are protected anyway, but the
# rest of shell.nix's environment (Playit, mcrcon, parts of the JDK) would be
# deleted, and the next start would download it again, or fail offline.
# This link in the folder keeps all of it.
if ! nix-build "$SCRIPT_DIR/shell.nix" -A inputDerivation --out-link "$SCRIPT_DIR/.nix-gc-root" >/dev/null
then
    echo "start.sh: $SCRIPT_DIR/shell.nix does not build (see above)." >&2
    exit 1
fi

# The session gets this environment's TMPDIR: a tmux server already running
# may have been started inside a nix-shell long gone, whose TMPDIR no longer
# exists, and every nix-shell in the session would then fail.
server_window=$(tmux new-session -d -P -F '#{window_id}' -e "TMPDIR=${TMPDIR:-/tmp}" -s "$SESSION" -n "minecraft" -c "$SCRIPT_DIR" \
    "$(printf '%q ' bash "$SELF" --server-loop "$SESSION" "$TMUX_BIN")") || exit 1

# The command line for a window that stays open once its program ends, with
# the exit status, so an error can be read. Done in the command itself:
# setting remain-on-exit after creating the window can come too late for a
# program that fails at once.
held() {
    # shellcheck disable=SC2016  # expanded by the inner bash, not here
    printf '%q ' bash -c '"$@"; status=$?; echo; echo "[$1 exited with status $status; press Enter to close this window]"; read -r _' held "$@"
}

# One socket per session, in the account's own runtime folder: /tmp is shared
# by every account of the machine.
if [[ "${PLAYIT:-1}" != "0" ]]
then
    playit_socket="${XDG_RUNTIME_DIR:-/tmp}/playit-$SESSION.sock"
    tmux new-window -d -t "=$SESSION:" -n "playit" -c "$SCRIPT_DIR" \
        "$(held nix-shell "$SCRIPT_DIR/shell.nix" --run "playit --socket-path $(printf '%q' "$playit_socket")")"
fi

# Each executable file of start.d/ gets its own window, started once next to
# the server and ended with the session. A non-executable file is skipped, so
# chmod -x disables an extra without deleting it.
for extra in "$SCRIPT_DIR"/start.d/*
do
    name="$(basename "$extra")"
    [[ -f "$extra" && -x "$extra" ]] || continue
    [[ "$name" == *~ ]] && continue
    tmux new-window -d -t "=$SESSION:" -n "$name" -c "$SCRIPT_DIR" "$(held "$extra")"
done

# Back on the console: tools that type into the session without naming a
# window (tmux send-keys -t mc) reach the active window.
tmux select-window -t "$server_window"
attach
echo "Left the tmux session '$SESSION' (if the server is still running, ./start.sh reattaches)."
