# shell.nix of a Minecraft server folder, copied unchanged by
# setup-minecraft-server (scripts/setup_minecraft_server.py).
#
# The JDK is not written here: it comes from minecraft-kit.json, next to this
# file, so changing it means changing one number there instead of editing Nix.
# A bot or other extra brings its own environment (see start.d/ in
# docs/user/minecraft-server.md), so this shell stays the same for every server.
{ pkgs ? import <nixpkgs> {} }:

let
  kit = builtins.fromJSON (builtins.readFile ./minecraft-kit.json);
  jdkName = "jdk${toString kit.java}";
  targetJava =
    if builtins.hasAttr jdkName pkgs then pkgs.${jdkName}
    else throw "minecraft-kit.json asks for Java ${toString kit.java}, but this nixpkgs has no pkgs.${jdkName}";

  # Not packaged in nixpkgs (checked 17 December 2026), so fetched from the
  # project's GitHub releases with a fixed hash.
  playit = pkgs.stdenv.mkDerivation rec {
    pname = "playit";
    version = "1.0.10";
    src = pkgs.fetchurl {
      url = "https://github.com/playit-cloud/playit-agent/releases/download/v${version}/playit-linux-amd64";
      sha256 = "sha256-LffZ8QInqzErGtNBhT206KgkPfXPzbrlhxOkJxcRwzk=";
    };
    phases = [ "installPhase" ];
    installPhase = ''
      mkdir -p $out/bin
      cp $src $out/bin/playit
      chmod +x $out/bin/playit
    '';
  };
in
pkgs.mkShell {
  packages = [ targetJava playit pkgs.tmux pkgs.mcrcon ];

  shellHook = ''
    export JAVA_HOME="${targetJava.home}"
    echo ${pkgs.lib.escapeShellArg "--- Minecraft server shell: ${kit.loader or "unknown"} ${kit.minecraft or ""}, ${targetJava.name}, nixpkgs ${pkgs.lib.version} ---"}
  '';
}
