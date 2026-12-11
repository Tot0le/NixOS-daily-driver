# /etc/nixos/modules/syncthing.nix
# Which account Syncthing runs as (user, group, dataDir) is set by the host
# that imports this module: a user name does not belong in a shared module.
{ ... }:

{
  services.syncthing = {
    enable = true;
    # 22000 TCP/UDP for transfers, 21027 UDP for local discovery
    openDefaultPorts = true;
    # Same as the nixpkgs default, written out because the web interface must
    # stay reachable from this machine only; the firewall never opens 8384
    guiAddress = "127.0.0.1:8384";
    # Devices and folders are managed in the web interface: Nix must not
    # overwrite them at each activation
    overrideDevices = false;
    overrideFolders = false;
  };
}
