# `modules/minecraft-backup.nix`

*Back to the [reference index](../README.md). Written on 29 December 2026 from reading `modules/minecraft-backup.nix`, nixpkgs' `nixos/modules/services/backup/restic.nix` at the pinned revision and the units built for `hosts/nixos-desktop`, and from trying restic 0.18.1 on small repositories ([status](../../status.md#verified)). Updated on 2 January 2027 for the copy at every boot and `--keep-daily`, from the code, the units in use and a try of restic 0.20.0 on a small repository.*

## What it is for

At every boot, it sends an encrypted copy of a Minecraft server's folder to another computer, with [restic](https://restic.net) over SSH, unless the server is running.

## Why it exists

A copy on the same disk does not survive that disk. This is the other direction from [`server-backup.nix`](server-backup.nix.md), which brings the home server's backups to this machine.

nixpkgs already has a module for restic, `services.restic.backups`. This one fills it in with what a Minecraft server needs and what is easy to get wrong: not copying files that change, a key of its own, a lock left by a power cut, and paths that let restic see that nothing changed.

## What it reads and what it produces

**Options**, set in a host, under `services.minecraftBackup`:

| Option | Default | Meaning |
|---|---|---|
| `enable` | `false` | turns the copy at every boot on |
| `user` | required | account that owns the server, the key and the password file; the copy runs as this account |
| `folder` | required | full path of the server's folder |
| `host` | required | SSH name of the other computer, as in that account's `~/.ssh/config` |
| `remoteFolder` | required | folder of the copies there; without a leading `/`, it starts from the home folder of the account used there |
| `sshKey` | required | full path of the private key |
| `passwordFile` | required | full path of the file that holds the restic password |
| `keep` | 2 | how many days of copies to keep: the last copy of each of the last `keep` days that have one |
| `port` | 25565 | port of the server, to tell whether it is running |

An option without a default stops the build when it is missing. The module creates neither the key nor the password file, and does not check that they exist. The other computer's key must already be in the account's `~/.ssh/known_hosts`: SSH runs without questions (`BatchMode=yes`).

**The module sets** `services.restic.backups.minecraft`, from which nixpkgs makes:

- `restic-backups-minecraft.service`, and its timer, which starts it once, one minute after the machine boots (`OnBootSec=1min`; systemd may take up to a minute more, its default `AccuracySec`), and at no fixed hour;
- the command `restic-minecraft`: `restic` with the repository, the key and the password file already given (`restic-minecraft snapshots`, `restic-minecraft restore`...). Only the account that can read these files can use it.

**One run, step by step:**

1. `ExecCondition` tries to connect to `port` on this machine. If something answers, the run is skipped, which systemd does not count as a failure.
2. `restic unlock` removes a lock left by a power cut, which would otherwise block every later copy. nixpkgs' module also runs it, but only after the copy.
3. The repository is created if it does not exist.
4. The folder is copied, without `logs` and `crash-reports`, unless nothing changed since the last copy (`--skip-if-unchanged`).
5. `forget --prune --keep-daily <keep>` keeps the last copy of each of the last `keep` days that have one, and deletes the others. Days without a copy do not count: with 2, copies of 30 December and 2 January are both kept. Several copies made the same day count as one day, and only the last of them stays. As long as fewer than `keep` days have a copy, restic also keeps the oldest copy of all, even when it is not the last of its day.

**Why it copies `.` from a `WorkingDirectory`.** Given a full path, restic also records the dates of the parent folders. A home folder changes all the time, so an unchanged server would get a new copy at every boot, and these identical copies would push out the older ones. From inside the folder, only the server counts. Restoring also puts the server's files directly in the target folder, not under `home/<account>/...`.

## Who depends on it

[`hosts/nixos-desktop/default.nix`](../hosts/nixos-desktop/default.nix.md) imports it and sets the options. The [recipe of the user page](../../../user/minecraft-server.md#send-a-copy-to-another-computer-at-every-start) uses it, from the creation of the key to the restoration.

## How to change it safely

- Build first: `nixos-rebuild build --flake ".#<host>"`, then read `result/etc/systemd/system/restic-backups-minecraft.service`.
- Try it without restarting the machine, with the Minecraft server stopped: `sudo systemctl start restic-backups-minecraft`, then `restic-minecraft snapshots`.
- Keep `folder` a full path: it is also used for the exclusions.
- Keep the address of the other computer out of the options, in `~/.ssh/config`: this repository is public.
- The name `minecraft` gives the service, the command and the cache their names. Changing it means updating this page and the user page.

## Known traps

- **After the machine is renamed, the older copies are never deleted.** restic sorts copies by machine name and folder, and `--keep-daily` counts each group apart: the copies under the old name stop being counted with the new ones, and stay for ever. Once, after the rename and while no copy is running:

  ```bash
  restic-minecraft rewrite --new-host <new name> --forget
  ```

  It gives every copy the new name and deletes the versions under the old one. The dates do not change, and the next copy deletes what exceeds `keep`.
- **The same happens when `folder` changes**, since the folder is part of the group. `rewrite` does not change it: delete the older copies by hand with `restic-minecraft forget <id> --prune`, once the new ones are good.
- **With `keep = 2`, there is little time to notice a problem.** A damaged world that was played on two different days is in both copies.
- **A copy skipped (server running) or failed (other computer unreachable) is not tried again before the next boot**, and gives no notification: the timer fires once per boot, and the service has no `Restart=`. A machine left on for days makes no copy in the meantime. To make one without restarting: `sudo systemctl start restic-backups-minecraft`. `server-backup --check` does not look at this one.
- **The port is only checked before the copy, and only tells that a server accepts players.** A server still starting is not seen, one started during the copy does not stop it, and its files then change while they are read. Another server on the same port skips the copy.
- **One server per machine.** The options describe a single server.
- **`restic unlock` can end another program of the account**, in a rare case: it sends a signal to the process number noted in the lock, which another program may have taken since the power cut. [`server-backup`](server-backup.nix.md) avoids it with its own check.
- **A key limited to file transfers can still write everywhere in its account on the other computer**, `~/.ssh/authorized_keys` included, and delete the copies.
