# `templates/java-kit.nix`

*Back to the [reference index](../README.md). Written from reading `templates/java-kit.nix`, `scripts/setup_java.sh`, `users/features/setup-java.nix` and `users/layouts/all-Feature.nix`.*

## What it is for

A `shell.nix` for Java work. It builds an FHS-style environment named `java-media-dev-env` (`buildFHSEnv`), entered through `nix-shell`.

## Why it exists

The file does not state a reason. Its banner says the environment is "a simulated standard Linux environment", and tells the person to type `eclipse &`.

## What it reads and what it produces

It takes `pkgs` (default `import <nixpkgs> {}`). It sets the JDK to `pkgs.jdk21`, and the environment contains that JDK, `maven`, `libGL`, `gtk3`, `glib`, the X libraries `libx11`, `libxtst`, `libxxf86vm`, `libxi`, `libxext` and `libxrender` (names that nixpkgs 26.05 has too; the older `xorg.libX11` form prints a warning), `fontconfig`, `freetype`, `alsa-lib`, `libpulseaudio`, `ffmpeg_4`, and the GStreamer core with the `base`, `good`, `bad` and `ugly` plug-in sets. On entering, it exports `JAVA_HOME` to the JDK's home, prints the JDK version, then a line `Maven: $(mvn -v | head -n 1)` in which the `$` is escaped in the template (`\$(`), so that this text is shown instead of the version, and runs `bash`.

## Who depends on it

[`scripts/setup_java.sh`](../scripts/setup_java.sh.md) copies it to `./shell.nix` and runs `nix-shell`. The command is `setup-java`, installed by the feature `setup-java.nix`; the `all-Feature` layout also installs `eclipses.eclipse-java`.

## How to change it safely

Edit the list in `targetPkgs` or the JDK in the `let` block. The copy in a project folder is independent of this one: changing the template does not change a `shell.nix` that already exists there.

## Known traps

- The JDK is fixed at 21 here, unlike the Minecraft template, which reads it from a `minecraft-kit.json` written by its script.
- What was tried of this environment is in [status](../../status.md#verified).
