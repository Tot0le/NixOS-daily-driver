# `conf/micro/`

*Back to the [reference index](../README.md). Folder page for `micro-nix.yaml`. Written from reading it and searching the repository for references.*

## What it is for

A file with `filetype: nix`, `detect` with `match: "\\.nix$"`, and highlighting `rules`.

## Why it exists

`configuration.nix` installs `micro` for everyone, and the `git.nix` feature makes it the editor of the accounts that list it. The file does not state a reason.

## What it contains

Rules for `#` and `/* */` comments, a list of keywords (`if`, `then`, `else`, `with`, `let`, `in`, `inherit`, `rec`, `import`, `assert`, `or`), `true` and `false`, `null`, double-quoted strings (with a `skip` pattern), `''` strings, and three groups of symbols. Its comments are in French.

## Who depends on it

No `.nix`, `.sh` or `.lua` file of the repository references it ([status](../../status.md#known-gaps)).

## How to change it safely

No `.nix`, `.sh` or `.lua` file references it, so editing it changes nothing in any build.

## Known traps

The file is installed nowhere (see the known gap in [status](../../status.md#known-gaps)): editing it changes nothing.
