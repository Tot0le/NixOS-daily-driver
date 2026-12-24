#!/usr/bin/env bash

# ============================================================
#  bot.sh — Starts the Discord bot of this Minecraft server
#
#  start.sh runs it with the server, because it is in start.d/.
#  By hand: ./start.d/bot.sh
#
#  "start_with_server": false in bot/bot_config.json only stops the first
#  way: by hand, the bot always starts.
# ============================================================

set -u

SERVER_DIR="$(cd "$(dirname "$0")/.." && pwd -P)"
BOT_DIR="$SERVER_DIR/bot"

# start.sh runs each program of start.d/ through a small bash called "held",
# which keeps the window open once the program has ended.
parent=()
mapfile -d '' -t parent < "/proc/$PPID/cmdline" 2>/dev/null || true
if [[ "${parent[3]:-}" == "held" ]] \
    && tr '\n' ' ' 2>/dev/null < "$BOT_DIR/bot_config.json" | grep -qE '"start_with_server"[[:space:]]*:[[:space:]]*false'
then
    # Ends that bash too: a window about a bot nobody asked for would only
    # be in the way. tmux closes it with its last program.
    kill "$PPID"
    exit 0
fi

cd "$SERVER_DIR" || exit 1
# Only servers with a bot download Python and discord.py.
exec nix-shell -p 'python3.withPackages (ps: [ ps.discordpy ])' \
    --run "exec python3 $(printf '%q' "$BOT_DIR/mc_bot.py")"
