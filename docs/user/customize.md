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

## Choose your file manager

Two file managers are available: Nautilus, GNOME's own ("Files"), and Ski, which comes with Serpantinum. An account with Hyprland starts with Ski, any other with Nautilus. To choose, add this line under `Personal additions go below this line`, with `"nautilus"` or `"ski"`:

```nix
          { my.fileManager = "nautilus"; }
```

The choice holds under GNOME as under Hyprland. It sets what `SUPER + E` opens, what opens a folder from another application ("Show in folder" in a browser, for example), and whether Ski is installed at all. Nautilus is part of the system, so it stays in the launcher either way. The windows in which an application asks you to open or save a file do not change.

[Apply the change](#apply-a-change), then log out and back in: the session only reads some of these settings when it starts. While Nautilus is running, "Show in folder" may still go to it, even if you see no window: it can also be started in the background, for a few seconds.

If the build prints a warning saying that your flake provides no Ski, your file is in an older format or your Serpantinum is too old: see [Ski as the file manager](updating.md#ski-as-the-file-manager). Without `hyprland-custom.nix`, the line `extraSpecialArgs` shown there is enough.

## Set your Git name and e-mail

*For an account whose flake lists `git.nix`.*

Git takes the name and e-mail it writes in your commits from `~/.config/git/identity`, a file of your own that nothing in this configuration creates or overwrites. Until it exists, Git refuses to commit (`user.useConfigOnly`) rather than invent an identity. Set both, with your own name and address instead of the examples:

```bash
git config --file ~/.config/git/identity user.name "Alex Example"
git config --file ~/.config/git/identity user.email "alex@example.com"
```

Check with `git config user.email`, which prints the address. To change one later, run the same command with the new value.

`git config --global user.email "…"` does not work here: it writes to `~/.config/git/config`, which Home Manager generates from `git.nix` as a read-only link into the Nix store, so Git stops with `could not lock config file`. Nothing needs to be applied afterwards: Git reads `identity` each time it runs.

The file belongs to this account on this machine only: it is not in `/etc/nixos`, and nothing copies it between machines. On each PC where you use Git, set it once.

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

Never set the same option, with a single value (an alias, a file, a setting), both in your own file and in a feature your file lists. For example, if your file has

```nix
          { programs.zsh.shellAliases.ll = "ls -l"; }
```

and one of your features sets `ll` to `ls -la`, the build stops, and nothing is applied:

```text
error: The option `programs.zsh.shellAliases.ll' has conflicting definition values:
- In `/nix/store/…-source/users/features/<feature>.nix': "ls -la"
- In `<unknown-file>': "ls -l"
Use `lib.mkForce value` or `lib.mkDefault value` to change the priority on any of these definitions.
```

`<unknown-file>` is your own `flake.nix`; the other line names the feature (the two may come in either order). This often shows up just after `nix flake update etc-nixos`, when a feature starts setting something your file already set. To fix it, either:

- **delete your own line**, and keep the feature's value;
- or **keep your value**, marked with `lib.mkForce` so that it wins. The block then needs `lib`:

  ```nix
            ({ lib, ... }: { programs.zsh.shellAliases.ll = lib.mkForce "ls -l"; })
  ```

Then [apply the change](#apply-a-change). Lists, such as the list of applications, are combined instead: a package listed both in your file and in a feature is installed once, without error.
