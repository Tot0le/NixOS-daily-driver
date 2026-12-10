# `scripts/copy_git_token.sh`

*Back to the [reference index](../README.md). Written from reading `scripts/copy_git_token.sh` and `users/features/git-token.nix`.*

## What it is for

It stores a GitHub token and a local access code in two files of the account, and, once they exist, copies the token to the clipboard when the right access code is typed.

## Why it exists

The file does not state a reason.

## What it reads and what it produces

- **Files:** `~/.config/git-secret` (the token) and `~/.config/git-pass` (the access code).
- **First run, or either file missing:** it asks for the token and the access code with `read -s`, writes them with `echo -n`, sets mode 600 on both, and stops.
- **Later runs:** it asks for the access code, compares it with the content of `git-pass`, and on a match runs `cat "$secretFile" | wl-copy` and `notify-send "GitHub" "Token copied securely."`. Otherwise it prints `Access denied. Invalid code.`
- **`-r` or `--reset`:** deletes both files first, then runs the first-run steps.

## Who depends on it

The feature `users/features/git-token.nix` packages it as the command `copyGitToken`. No other file calls it. It calls `wl-copy` and `notify-send`; `configuration.nix` installs the packages `wl-clipboard` and `libnotify` system-wide.

## How to change it safely

It deletes or overwrites `~/.config/git-secret` and `~/.config/git-pass` (with `-r`, or when either is missing), so run it with care in an account that already has them. A change reaches the accounts that have the feature once it is committed, after `nix flake update etc-nixos` ([updating](../../../user/updating.md#apply-a-change-made-in-this-repository)).

## Known traps

- If only one of the two files exists, the script takes the first-run branch and overwrites both.
- Whether the clipboard and the notification work from the shell that runs it is in [status](../../status.md#not-verified).
- The token and the access code are written as plain text to the two files, with mode 600. The script compares the typed code with the stored text.
