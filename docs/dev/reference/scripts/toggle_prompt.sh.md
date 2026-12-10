# `scripts/toggle_prompt.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/toggle_prompt.sh`, `users/features/zsh-shell.nix` and `conf/shortcuts.list.nix`.*

## What it is for

It switches the zsh prompt between Starship and Oh-My-Zsh.

## Why it exists

The file does not state a reason.

## What it reads and what it produces

It reads `~/.config/prompt-state`. If it contains `starship` it writes `omz`; in every other case, including a missing file, it writes `starship`. It then sends `SIGUSR2` to every process `pgrep zsh` finds.

## Who depends on it

`zsh-shell.nix` installs it as the command `toggle_prompt`, creates `prompt-state` with `starship` if missing, sets a `TRAPUSR2` in zsh that prints which prompt was chosen and runs `exec zsh`, and starts Starship at shell start only if the file says `starship`. `conf/shortcuts.list.nix` binds `toggle_prompt` as `togglePrompt` with `<Super>t` in `terminalTools`.

## How to change it safely

The state names (`starship`, `omz`) are written in this script and in `zsh-shell.nix`; change them together.

## Known traps

- Whether running zsh sessions switch prompt when they receive the signal is in [status](../../status.md#not-verified).
- The signal goes to every process `pgrep zsh` finds; each zsh session that handles it runs `exec zsh`, per `TRAPUSR2` in `zsh-shell.nix`.
- The shortcut comes with the feature: `zsh-shell.nix` adds `togglePrompt` to the account's shortcuts, which GNOME reads and, when the account has it, `hyprland-custom.nix`.
