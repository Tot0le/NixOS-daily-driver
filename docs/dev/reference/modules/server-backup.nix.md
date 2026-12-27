# `modules/server-backup.nix`

*Back to the [reference index](../README.md). Written on 27 December 2026 from reading `modules/server-backup.nix`, and from running its script, restic 0.18.1, against a stand-in server in a scratch folder ([status](../../status.md#verified)).*

## What it is for

Every day at noon, it copies three restic repositories (`hiy-ca`, `mondes`, `hiy-mondes`) from the maintainer's home server into `~/server-backups` of one account.

## Why it exists

The repositories are on the server's own disk. The machine fetches them, with an SSH key meant to be read-only, so that the server has no access to this machine. The module comes from the maintainer's project host-it-yourself (`deploy/pc/server-backup.nix`), which keeps the original: a correction goes in both places.

## What it reads and what it produces

It reads, in the home folder of the account that the service runs as, none of which the module creates:

- `~/.ssh/server-backup`, the SSH key;
- `~/.config/server-backup/password`, the restic password, the same for the server's repositories and the copies;
- `~/.ssh/known_hosts`, which must already hold the server's key: SSH runs without questions (`BatchMode=yes`).

The server is the SSH host `serveur`, or the one in the variable `SERVER_BACKUP_HOST`. The machine must be able to find that name: the module does not define it.

It sets:

- **The command `server-backup`** and `restic`, for every account. Without an argument, it copies the server's repositories. With a folder (an external disk), it copies `~/server-backups` into `<folder>/server-backups`. For each repository: creation if needed, `restic copy`, `restic forget --prune`, then `restic check`. A repository that fails does not stop the others; a limit reached ends the whole run.
- **`server-backup.service`**, which runs the command. After a failure it starts again 15 minutes later, up to 16 starts in 5 hours, the first included, except when a limit was reached (exit status 3).
- **`server-backup.timer`**, at 12:00, `Persistent`: a run missed while the machine was off starts at the next boot.

What is kept: 14 days, 8 weeks and 24 months; for `hiy-mondes`, 7 days, 4 weeks and 3 months.

Two limits are checked before and during each copy: 30 GiB for all the copies together (`SERVER_BACKUP_MAX_GB`), and 20 GiB left free on the disk (`SERVER_BACKUP_MIN_FREE_GB`). When one is reached, the copy stops, the earlier copies stay, and a desktop notification says so.

## Who depends on it

[`hosts/nixos/default.nix`](../hosts/nixos/default.nix.md) imports it and sets the account.

## How to change it safely

- Import it from a host with `../../modules/server-backup.nix`, and set `systemd.services.server-backup.serviceConfig.User` there. Without it, the service runs as root, systemd gives it no `HOME`, and the script, which stops on an undefined variable, should fail at once.
- To change a limit for one machine, set `systemd.services.server-backup.environment.SERVER_BACKUP_MAX_GB` in the host. A `server-backup` typed by hand does not see it.
- Never keep less here than the server keeps: what is forgotten here but still there would be copied again every day. `hiy-ca` already breaks this rule (below).
- Build first: `nixos-rebuild build --flake ".#<host>"`.

## Known traps

- **A power cut during a run makes that repository fail until `restic unlock` is run by hand.** restic leaves a lock. If the cut came during the copy, the later runs still copy new snapshots, but no longer remove old ones nor check, so the repository grows. If it came during the clean-up or the check, nothing is copied any more. A normal shutdown leaves no lock.
- **Once a limit is reached, nothing is copied any more, the two small repositories included.** The limit is checked before each copy, and old snapshots are only removed after a successful one. It stays so until space is freed or the limit raised.
- **Only a limit gives a notification.** Any other failure, the server being unreachable included, shows in the journal, and in `systemctl --failed` once the retries are over.
- **The retries may never end** when each failing run lasts about 4 minutes or more: 16 starts then no longer fit in the 5 hours, so the unit never becomes failed.
- **`hiy-ca` is copied again in part every day**, once the server holds more snapshots than are kept here: according to host-it-yourself, the server keeps them all. The repository is tiny.
- **A server under someone else's control can push the real copies out.** The comment at the top of the module says that it cannot delete them. It cannot do so directly, but it can add snapshots with dates in the future: they are copied, and `forget` then removes the real ones as the oldest.
- **`restic check` runs without `--read-data`**: it checks the structure of the copies, not the content of every file.
