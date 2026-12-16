# Change your own environment

*Before: [add software](add-software.md). This page is for an account that is already installed and working. Everything here only affects your own account and needs no `sudo`.*

Your account's environment (its applications, its shell, its settings) comes from two places:

- **your own file**, `~/.config/home-manager/flake.nix`. It is yours: nobody else reads it, and nothing ever overwrites it;
- **the shared features** in `/etc/nixos/users/features/`, which your file lists one line each. They belong to the administrator and are the same for every account that lists them.

## Your file or a shared feature?

Put a change in **your own file** when it is for you alone: an application you want, an alias you like, a setting you prefer. You can do it right away, without asking anyone.

A change belongs in **a shared feature**, in `/etc/nixos`, when several accounts should have it, or when a feature itself is wrong (a broken alias, a missing package that a feature's own command needs). That is the administrator's work: it reaches your account only once the administrator has committed it and you have fetched and applied it ([pick up a change](updating.md#apply-a-change-made-in-this-repository)).

Do not do both for the same thing: see [one setting, one place](#one-setting-one-place).

## Add software for yourself

Add its name to the list of applications in your file: [add software](add-software.md#a-package-from-nixpkgs) explains how to find the exact name, and what to do for an application that is not in nixpkgs. Then [apply the change](#apply-a-change).

## Add an alias for yourself

An alias is a short name for a longer command. This works if your shell is zsh, that is, if your file lists `zsh-shell.nix` among its features.

Open your file (`micro ~/.config/home-manager/flake.nix`) and find the line `Personal additions go below this line`. Just below it, add one line per alias:

```nix
          { programs.zsh.shellAliases.ll = "ls -l"; }
```

Here `ll` is the alias and `ls -l` the command it runs; put yours instead. Keep the `;` before the closing `}`. Before choosing a name, check that no feature already defines it: `grep -rn shellAliases -A5 /etc/nixos/users/features/` lists the aliases the features set. Reusing one of those names with another command stops the build ([one setting, one place](#one-setting-one-place)).

Then [apply the change](#apply-a-change), and open a new terminal: a terminal that was already open keeps its old aliases.

## Apply a change

After any change to your file, or after fetching a change made in `/etc/nixos`, run these commands from your configuration folder. Each one is explained below.

```bash
cd ~/.config/home-manager
home-manager build --flake .
nix store diff-closures ~/.local/state/nix/profiles/home-manager ./result
home-manager switch --flake . -b bak
rm -f result
```

1. `home-manager build --flake .` prepares the new environment without changing anything on your account. If your file has a mistake, it stops here with an error, and nothing has changed.
2. `nix store diff-closures …` compares what you have now with what you just prepared: the software that appears, disappears or changes version, one line each. Read it before going further. It usually prints nothing when only settings changed, such as an alias.
3. `home-manager switch --flake . -b bak` applies it. The `-b bak` keeps any file it would overwrite under the same name with `.bak` added, instead of stopping.
4. `rm -f result` deletes the `result` link the build left in the folder.

If you want to stop after step 2, run `rm -f result` and nothing has changed. If the new environment misbehaves once applied, you can go back: [undoing a change](troubleshooting.md#rollback-ladder).

## Pick up a change made in `/etc/nixos`

A change the administrator makes in a shared feature reaches your account only once it is committed, then fetched with `nix flake update etc-nixos` and applied: [updating](updating.md#apply-a-change-made-in-this-repository) gives the steps and the reason.

## One setting, one place

Never set the same thing both in your own file and in a feature you list: the same alias, or the same option of a configured program. For most settings (an alias, a file, a single value), when the two values differ, the build stops.

This happened on 16 December 2026. An account's own file defined an alias `gittree`, `git ls-files | tree --fromfile`. The administrator then added an alias with the same name to `zsh-shell.nix`, with a slightly different command (a `.` at the end). After `nix flake update etc-nixos`, `home-manager build` stopped with:

```text
error: The option `programs.zsh.shellAliases.gittree' has conflicting definition values:
- In `<unknown-file>': "git ls-files | tree --fromfile"
- In `/nix/store/…-source/users/features/zsh-shell.nix': "git ls-files | tree --fromfile ."
Use `lib.mkForce value` or `lib.mkDefault value` to change the priority on any of these definitions.
```

Nothing had been applied: the account kept working as before. `<unknown-file>` is your own `flake.nix`; the other line names the feature. To fix it:

- **usually, delete your own line** and keep the feature's version. That is what was done here;
- **if you really want your own version**, keep your line but mark it as the one that wins, with `lib.mkForce`. The block needs `lib` for that:

  ```nix
            ({ lib, ... }: { programs.zsh.shellAliases.gittree = lib.mkForce "git ls-files | tree --fromfile"; })
  ```

Then [apply the change](#apply-a-change). Two definitions with exactly the same value do not conflict, but they are still worth removing: the day the feature changes its value, yours conflicts again.

Lists and blocks of shell lines are different: both are combined instead. A package that appears both in your list of applications and in a feature is simply installed once, without any error.
