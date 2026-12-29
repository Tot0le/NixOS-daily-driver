# Reference

One page per file in the repository: what it is for, what it reads and
produces, who depends on it, how to change it safely, known traps. Written
strictly from reading each file — anything uncertain goes to
[status](../status.md), not into the page.

`users/layouts/` and `users/features/` have one folder page each instead of
a page per file: the files are many, short and alike.

Pages land in batches; unchecked items below don't exist yet.

## Root

- [x] `flake.nix` → [`flake.nix.md`](flake.nix.md)
- [x] `configuration.nix` → [`configuration.nix.md`](configuration.nix.md)
- [x] `install.sh` → [`install.sh.md`](install.sh.md)
- [x] `add_user.sh` → [`add_user.sh.md`](add_user.sh.md)

## `hosts/nixos-desktop/`

- [x] `default.nix` → [`hosts/nixos-desktop/default.nix.md`](hosts/nixos-desktop/default.nix.md)
- [x] `hardware-configuration.nix` → [`hosts/nixos-desktop/hardware-configuration.nix.md`](hosts/nixos-desktop/hardware-configuration.nix.md) (no UUIDs or partition identifiers quoted — this file is public)
- [x] `users.nix` → [`hosts/nixos-desktop/users.nix.md`](hosts/nixos-desktop/users.nix.md)

## `hosts/nixos-victus/`

- [x] `default.nix` → [`hosts/nixos-victus/default.nix.md`](hosts/nixos-victus/default.nix.md)
- [x] `hardware-configuration.nix` → [`hosts/nixos-victus/hardware-configuration.nix.md`](hosts/nixos-victus/hardware-configuration.nix.md) (no UUIDs or partition identifiers quoted — this file is public)
- [x] `users.nix` → [`hosts/nixos-victus/users.nix.md`](hosts/nixos-victus/users.nix.md)

## `modules/`

- [x] `avahi.nix` → [`modules/avahi.nix.md`](modules/avahi.nix.md)
- [x] `cooling.nix` → [`modules/cooling.nix.md`](modules/cooling.nix.md)
- [x] `corsair.nix` → [`modules/corsair.nix.md`](modules/corsair.nix.md)
- [x] `docker.nix` → [`modules/docker.nix.md`](modules/docker.nix.md)
- [x] `keyd.nix` → [`modules/keyd.nix.md`](modules/keyd.nix.md)
- [x] `memory-safety.nix` → [`modules/memory-safety.nix.md`](modules/memory-safety.nix.md)
- [x] `minecraft-backup.nix` → [`modules/minecraft-backup.nix.md`](modules/minecraft-backup.nix.md)
- [x] `monitoring.nix` → [`modules/monitoring.nix.md`](modules/monitoring.nix.md)
- [x] `server-backup.nix` and its script `server-backup` → [`modules/server-backup.nix.md`](modules/server-backup.nix.md)
- [x] `syncthing.nix` → [`modules/syncthing.nix.md`](modules/syncthing.nix.md)
- [x] `users.nix` → [`modules/users.nix.md`](modules/users.nix.md)
- [x] `virtualization.nix` → [`modules/virtualization.nix.md`](modules/virtualization.nix.md)

## `conf/`

- [x] `shortcuts.list.nix` → [`conf/shortcuts.list.nix.md`](conf/shortcuts.list.nix.md)
- [x] `hyprland-shortcuts.nix` → [`conf/hyprland-shortcuts.nix.md`](conf/hyprland-shortcuts.nix.md)
- [x] `hypr/` (drawers.lua) → [`conf/hypr.md`](conf/hypr.md)
- [x] `overview/` (overview.patch, Appearance.colors.qml, toggle.sh) → [`conf/overview.md`](conf/overview.md)
- [x] `kitty/` (kitty.conf + 4 catppuccin-*.conf) → [`conf/kitty.md`](conf/kitty.md)
- [x] `theme/` (wallpaper.jpg) → [`conf/theme.md`](conf/theme.md)
- [x] `fastfetch/` (fastfetch.jsonc + cat-logo.txt) → [`conf/fastfetch.md`](conf/fastfetch.md)
- [x] `nbfc/` (hp-victus-custom.json) → [`conf/nbfc.md`](conf/nbfc.md)
- [x] `micro/` (micro-nix.yaml) → [`conf/micro.md`](conf/micro.md)

## `users/templates/`

- [x] `home-flake.nix` → [`users/templates/home-flake.nix.md`](users/templates/home-flake.nix.md)
- [x] `hypr-local.lua` → [`users/templates/hypr-local.lua.md`](users/templates/hypr-local.lua.md)

## `users/`

- [x] `render.nix` → [`users/render.nix.md`](users/render.nix.md)

## `users/layouts/`, `users/features/` (folder pages — see above)

- [x] [`users/layouts/README.md`](users/layouts/README.md)
- [x] [`users/features/README.md`](users/features/README.md)

## `scripts/`

- [x] `copy_git_token.sh` → [`scripts/copy_git_token.sh.md`](scripts/copy_git_token.sh.md)
- [x] `lunar_azerty.py` → [`scripts/lunar_azerty.py.md`](scripts/lunar_azerty.py.md)
- [x] `pick_color.sh` → [`scripts/pick_color.sh.md`](scripts/pick_color.sh.md)
- [x] `set_opacity.sh` → [`scripts/set_opacity.sh.md`](scripts/set_opacity.sh.md)
- [x] `setup_db.sh` → [`scripts/setup_db.sh.md`](scripts/setup_db.sh.md)
- [x] `setup_java.sh` → [`scripts/setup_java.sh.md`](scripts/setup_java.sh.md)
- [x] `setup_minecraft_server.py` → [`scripts/setup_minecraft_server.py.md`](scripts/setup_minecraft_server.py.md)
- [x] `setup_php.sh` → [`scripts/setup_php.sh.md`](scripts/setup_php.sh.md)
- [x] `switch_theme.sh` → [`scripts/switch_theme.sh.md`](scripts/switch_theme.sh.md)
- [x] `toggle_prompt.sh` → [`scripts/toggle_prompt.sh.md`](scripts/toggle_prompt.sh.md)

## `templates/`

- [x] `java-kit.nix` → [`templates/java-kit.nix.md`](templates/java-kit.nix.md)
- [x] `minecraft-bot/mc_bot.py`, `locales/` and `bot_config.example.json` → [`templates/minecraft-bot/mc_bot.py.md`](templates/minecraft-bot/mc_bot.py.md)
- [x] `minecraft-bot/mc_backup.py` → [`templates/minecraft-bot/mc_backup.py.md`](templates/minecraft-bot/mc_backup.py.md)
- [x] `minecraft-bot/mc_playit.py` → [`templates/minecraft-bot/mc_playit.py.md`](templates/minecraft-bot/mc_playit.py.md)
- [x] `minecraft-bot/bot.sh` → [`templates/minecraft-bot/bot.sh.md`](templates/minecraft-bot/bot.sh.md)
- [x] `minecraft-server-kit.nix` → [`templates/minecraft-server-kit.nix.md`](templates/minecraft-server-kit.nix.md)
- [x] `minecraft-server-start.sh` → [`templates/minecraft-server-start.sh.md`](templates/minecraft-server-start.sh.md)
- [x] `php-kit.nix` → [`templates/php-kit.nix.md`](templates/php-kit.nix.md)
- [x] `postgres-kit.nix` → [`templates/postgres-kit.nix.md`](templates/postgres-kit.nix.md)

## `tests/`

- [x] `lunar-azerty/` → [`tests/lunar-azerty.md`](tests/lunar-azerty.md)
- [x] `minecraft-bot/` → [`tests/minecraft-bot.md`](tests/minecraft-bot.md)
- [x] `setup-minecraft-server/` → [`tests/setup-minecraft-server.md`](tests/setup-minecraft-server.md)

## `tools/`

- [x] `check-docs.py` → [`tools/check-docs.py.md`](tools/check-docs.py.md)
- [x] `migrate-home-flake.sh` → [`tools/migrate-home-flake.sh.md`](tools/migrate-home-flake.sh.md)

## Not covered here

`flake.lock` (described inside `flake.nix.md`, machine-written, never
hand-edited), `.gitignore` (two lines, mentioned in `configuration.nix.md`),
`docs/**`, `README.md`, `CONTRIBUTING.md`, `CLAUDE.md` (documentation about the
project, not files it describes), and `.claude/settings.local.json` (local
tooling config, not part of the NixOS project, and not tracked by Git).
