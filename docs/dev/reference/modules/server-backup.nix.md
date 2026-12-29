# `modules/server-backup.nix`

*Back to the [reference index](../README.md). Written on 28 December 2026, updated on 29 December, from reading `modules/server-backup.nix` and the script `modules/server-backup`, and from running that script, restic 0.18.1, against a stand-in server ([status](../../status.md#verified)).*

## What it is for

Every day at noon, it copies the restic repositories of the maintainer's home server to this machine, and warns when that stops working.

## Why it exists

The repositories are on the server's own disk. The machine fetches them, with an SSH key meant to be read-only, so the server has no access to this machine and cannot delete the copies. It can still send false snapshots, with any date. The script therefore decides what to delete by the time this machine received each snapshot, and deletes nothing when something looks wrong.

Both files come unchanged from the maintainer's project host-it-yourself (`deploy/pc/`), which keeps the originals: a correction goes in both places. The script also works without NixOS.

## What it reads and what it produces

**Options**, set in a host:

- `services.serverBackup.enable`;
- `services.serverBackup.user`, the account that owns the copies, the key and the settings. It has no default: without it, the build stops.

**Files**, in the home folder of that account. The module creates none of them:

- `~/.config/server-backup/config`, the settings (below);
- `~/.config/server-backup/password`, the restic password, the same for the server's repositories and the copies;
- `~/.ssh/server-backup`, the SSH key;
- `~/.ssh/known_hosts`, which must already hold the server's key: SSH runs without questions (`BatchMode=yes`).

**Settings**, one `name = value` per line, read and never executed. An unknown name stops the script.

| Name | Default | Meaning |
|---|---|---|
| `server` | required | SSH name of the server |
| `repositories` | required | repositories to copy, in this order: the first ones have priority when a limit is reached |
| `remote_dir` | `backups` | their folder on the server |
| `local_dir` | `~/server-backups` | folder of the copies |
| `ssh_key`, `password_file` | the paths above | |
| `max_gb` | 30 | limit for all the copies together, in GiB |
| `min_free_gb` | 20 | space to leave free on the disk, in GiB |
| `keep`, `keep.<repository>` | `14 8 24` | days, weeks and months to keep |
| `stale_days` | 3 | age of the last good copy that gives a warning |
| `tries`, `retry_minutes` | 16, 15 | attempts of the daily run, and minutes between them |

`SERVER_BACKUP_MAX_GB` and `SERVER_BACKUP_MIN_FREE_GB` replace the two limits for one run.

**The module sets:**

- the commands `server-backup` and `restic`, installed for every account;
- `server-backup.service` and its timer, at 12:00, `Persistent` (a run missed while the machine was off starts at the next boot). It runs `server-backup --retry`, which tries again by itself, then notifies;
- `server-backup-check.service` and its timer, 10 minutes after boot, then every hour. It runs `server-backup --check`, which warns about copies that are too old and shows the notifications that no desktop session could show before.

A new configuration does not interrupt a copy in progress (`restartIfChanged = false`).

**Commands:**

| Command | What it does |
|---|---|
| `server-backup` | copies from the server, once; a failure is only shown in the terminal |
| `server-backup <disk>` | copies `local_dir` into `<disk>/server-backups` |
| `server-backup status [<disk>]` | lists what is kept, and why deletions are suspended |
| `server-backup confirm <repository> [<disk>]` | resumes deletions, after a question |
| `server-backup drop-anchor <repository> <id> [<disk>]` | gives up an anchor, after a question |

Exit status: 0 copied, 1 failed, 2 wrong settings or command, 3 everything copied except what reached a limit.

**One repository, step by step:** remove a lock left by a power cut; note what is there; delete what is too old; copy the snapshots that never came here; run `restic check`. A repository that fails does not stop the others.

**A lock left by a power cut** needs no `restic unlock` by hand: the script removes it at the start of the next copy, once it has checked that no restic uses it.

- Lock of this machine: it looks at the process named in the lock. If that is a running restic, the lock stays and the repository fails for this attempt; otherwise the lock is removed.
- Lock of another machine, or of this one under an older name: it cannot look at the process, so it waits until the lock is 30 minutes old. A running restic renews its lock every 5 minutes.
- Damaged lock, which names nobody: it is removed only if no restic at all runs on this machine.

It does not call `restic unlock`, which sends a signal to the process number noted in the lock, and so can end another program that has this number now.

**When a limit is reached**, the repository being copied is given up for this run: the copy is interrupted, what it left is removed, and the copies made before are kept. The script goes on with the next ones, in the order of `repositories`. At the end, one notification starting with `LIMIT REACHED` names every repository that was not copied, and why. They are tried again the next day, not in the same run.

**What is kept.** In a day, a week or a month, the first snapshot received wins, so a later one cannot replace it. A snapshot starts to age when a newer one arrives. The latest one is always kept, and so is one per quarter, the *anchor*, until `drop-anchor`.

**When deletions are suspended**, with a notification: copies disappeared, a snapshot is dated in the future, an old date appears after the fact, a snapshot comes from another machine or folder, `restic check` failed, the clock went back, or the last copy is more than 30 days old. Copies go on. Look at `server-backup status`, and use `confirm` only once the reason is understood.

A failed `restic check` is the one doubt that can go away by itself: when a later check passes, the script reads all the data of that repository once (`check --read-data`), and deletions resume if that passes too. The notification only comes if the check still fails at the last attempt of the run.

The script keeps its notes in `<local_dir>/.server-backup`, and the notifications not shown yet in `~/.local/state/server-backup`.

## Who depends on it

[`hosts/nixos-desktop/default.nix`](../hosts/nixos-desktop/default.nix.md) imports it and sets the two options.

## How to change it safely

- For the limits, the folder or what is kept, edit `~/.config/server-backup/config`: nothing to rebuild. After a change of `local_dir`, move the old folder there, `.server-backup` included; otherwise everything is copied again and the notes start from zero.
- Put the biggest repository last in `repositories`: if it reaches a limit, the others are already done.
- Never delete `.server-backup`: it holds the times of arrival and the anchors.
- Build first: `nixos-rebuild build --flake ".#<host>"`. The build also runs ShellCheck on the script.

## Known traps

- **`restic check` does not read everything.** It checks the structure of the copies, not the content of every file: damage that leaves a file's size unchanged goes unseen. `restic -r <local_dir>/<repository> --password-file ~/.config/server-backup/password check --read-data` reads it all.
- **The limits are shared by all the repositories.** Giving one up only lets the next ones through if removing its unfinished copy brings the total back under the limit. If the copies already made reach the limit, every repository with something new is refused, whatever its place, until space is freed or the limit raised. Those with nothing new pass.
- **A copy can go a little over a limit.** The script looks every 2 seconds: a copy that ends between two looks is kept, and it is the next repository that is refused.
- **After more than 30 days without a copy, deletions wait for `confirm`**, even if the machine was only off.
- **After this machine is renamed, a lock left just before under the old name blocks its repository for up to 30 minutes.** The daily run tries again by itself for longer than that.
