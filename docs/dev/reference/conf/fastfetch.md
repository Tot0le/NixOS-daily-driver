# `conf/fastfetch/`

*Back to the [reference index](../README.md). Folder page for `fastfetch.jsonc` and `cat-logo.txt`. Written from reading them and `users/features/kitty-terminal.nix`.*

## What it is for

The system summary run when zsh starts (`programs.zsh.initContent` in `kitty-terminal.nix`): a four-line drawing (`cat-logo.txt`) on the left, six modules on the right.

## Why it exists

The file does not state a reason. `kitty-terminal.nix` runs `fastfetch -c ~/.config/fastfetch/config.jsonc` when zsh starts.

## What it reads and what it produces

**`fastfetch.jsonc`** (35 lines): the logo is read from `~/.config/fastfetch/cat-logo.txt`, with colour `1` set to green and padding of 1 on top, 2 on the left and 4 on the right; keys are green and the separator is two spaces; the modules are `title` (user, `@` and host in yellow), `os`, `host`, `kernel`, `uptime` and `memory`, each with a key of the same name. Its `$schema` value is written as a Markdown link (`[address](address)`) instead of a plain address.

**`cat-logo.txt`** (4 lines): the drawing. Each line starts with `$1`; the JSON sets logo colour `1` to green.

## Who depends on it

`kitty-terminal.nix` links them to `~/.config/fastfetch/config.jsonc` (note the name) and `~/.config/fastfetch/cat-logo.txt`; the layouts that import the feature get them. The zsh start-up line is in the same file.

## How to change it safely

Edit here, then update and apply in the account's flake ([updating](../../../user/updating.md#apply-a-change-made-in-this-repository)). If the logo file is renamed, change the `source` in the JSON and the link in `kitty-terminal.nix` together.

## Known traps

- Serpantinum's colour generation for fastfetch: see [status](../../status.md#not-verified).
- The `$schema` line as written: see [status](../../status.md#not-verified).
