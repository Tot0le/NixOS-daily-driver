# `templates/minecraft-bot/mc_playit.py`

*Back to the [reference index](../../README.md). Written from reading `templates/minecraft-bot/mc_playit.py`, [`mc_bot.py`](mc_bot.py.md), and the source code of the Playit agent, versions 1.0.10 and 2.1.1 (`packages/playit-ipc`, `packages/playitd`).*

## What it is for

It asks the Playit agent of the machine for the public address of the Minecraft server, so that the Discord bot can show it without anyone typing it.

## What it reads and what it produces

**The socket.** `candidate_sockets` gives the places to try: `playit_socket` of the bot's settings alone when it is set; otherwise `$XDG_RUNTIME_DIR/playit-<session>.sock`, where [`start.sh`](../minecraft-server-start.sh.md) puts it (`/tmp` without that variable), then `/tmp/playit.sock`, used by older launch scripts.

**Only this account's agent.** Every account can write in `/tmp`. `is_own_socket` wants a real socket, not a link, owned by the account; once connected, the kernel (`SO_PEERCRED`) must say that the program at the other end runs as that account too.

**The exchange.** One JSON object per line: the agent greets with its protocol version, the module sends `get_state`, and reads the answer. That request changes nothing in the agent, and its answer does not contain the agent's secret. Only the versions of `KNOWN_PROTOCOLS` are used: 2 (Playit 1.0.10) and 3 (2.1.1). Any other version, a slow agent, a broken answer or an agent that is not `running` raises `NoAnswer`.

**Time limits.** 2 seconds per agent, 5 for all of them, counted from the connection to the complete answer. The bot runs the search in a thread, so it is never blocked.

**The choice.** `look_up` keeps the tunnels whose destination is the wanted port on an address of this machine. It prefers one that Playit does not call disabled, then the address already known. It also says which agents answered: the bot removes a known address only when the agent that gave it answers and no longer has it.

## Who depends on it

[`mc_bot.py`](mc_bot.py.md), which searches when it starts, then every minute.

## How to change it safely

- A new Playit version may change the protocol. Compare `packages/playit-ipc` of both versions, try the new agent without an account in a sandbox, then add its number to `KNOWN_PROTOCOLS`.
- Never send another request: `reset_secret`, `set_secret` and `stop` exist too.
- Run the [tests](../../tests/minecraft-bot.md). They use a fake agent and never ask the real one.

## Known traps

- This is the interface of Playit's own tools, not a documented one.
- A listed tunnel is not a working tunnel: one disabled on Playit's website was still listed (seen by the maintainer on 24 December 2026).
- The answer does not say whether a tunnel is TCP or UDP: a voice chat set to the same port number as the game would look the same.
- An agent installed as a system service runs under another account: it is refused.
