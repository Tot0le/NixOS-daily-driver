# setup-minecraft-server: creates a Minecraft server folder (Vanilla, Paper,
# Fabric, Forge or NeoForge) in the current directory.
{ pkgs, ... }:

{
  home.packages = [
    (pkgs.writeShellApplication {
      name = "setup-minecraft-server";
      # nix-shell and nix-instantiate are deliberately taken from the system
      # rather than runtimeInputs, so they always match the running daemon.
      text = ''
        # The templates are store paths: the command uses the commit this
        # account locked, never whatever /etc/nixos holds at run time.
        export MC_KIT_SHELL="${../../templates/minecraft-server-kit.nix}"
        export MC_KIT_START="${../../templates/minecraft-server-start.sh}"
        export MC_KIT_BOT="${../../templates/minecraft-bot}"
        export SSL_CERT_FILE="${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt"
        exec ${pkgs.python3}/bin/python3 -I ${../../scripts/setup_minecraft_server.py} "$@"
      '';
    })
  ];
}
