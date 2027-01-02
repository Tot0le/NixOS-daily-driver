# Main desktop. Anything specific to this machine lives here; what every
# machine shares is in configuration.nix and modules/.
{ ... }:
let
  # the account this machine belongs to
  owner = "anatole";
in
{
  imports = [
    ./hardware-configuration.nix
    ./users.nix
    ../../modules/syncthing.nix
    ../../modules/avahi.nix
    ../../modules/memory-safety.nix
    ../../modules/server-backup.nix
    ../../modules/minecraft-backup.nix
  ];

  # The copies, the SSH key and the password file belong to this account
  services.serverBackup = { enable = true; user = owner; };

  # The Minecraft server, copied to the home server at every boot
  services.minecraftBackup = {
    enable = true;
    user = owner;
    folder = "/home/${owner}/serveurs/embrouilleTown2";
    host = "serveur";
    remoteFolder = "backups/embrouilleTown2";
    sshKey = "/home/${owner}/.ssh/minecraft-backup";
    passwordFile = "/home/${owner}/.config/restic/embrouilleTown2";
  };

  # Syncthing runs under the maintainer's own account, not a dedicated user,
  # so that synced folders belong to that account
  services.syncthing = {
    user = owner;
    # Without it the module creates a "syncthing" group and runs under it
    group = "users";
    dataDir = "/home/${owner}";
  };

  # GRUB on UEFI, with os-prober so that the Windows entry shows up (dual boot)
  boot.loader.grub.enable = true;
  boot.loader.grub.device = "nodev";
  boot.loader.grub.efiSupport = true;
  boot.loader.efi.canTouchEfiVariables = true;
  # The 96 MB ESP is shared with Windows and cannot hold two kernel sets.
  # Mounting it on /boot/efi keeps /boot (kernels, grub.cfg) on the root
  # partition, so the ESP only holds the GRUB EFI binary.
  boot.loader.efi.efiSysMountPoint = "/boot/efi";
  boot.loader.grub.useOSProber = true;

  environment.etc."systemd/system-sleep/xhci-fix" = {
    mode = "0755";
    text = ''
      #!/bin/sh
      # Works around a known AMD A520 chipset XHCI resume bug: after S3
      # suspend, the controller comes back in an error state (USBSTS 0x401)
      # unless it's fully unbound before sleep and rebound after wake.
      # Confirmed fix — resume errors disappeared in testing after this.
      case "$1" in
        pre)
          echo 0000:04:00.0 > /sys/bus/pci/drivers/xhci_hcd/unbind
          ;;
        post)
          echo 0000:04:00.0 > /sys/bus/pci/drivers/xhci_hcd/bind
          ;;
      esac
    '';
  };

  # On trial since 28 December 2026, not a confirmed fix: the RX 6600 hangs after
  # a page fault raised by Firefox, kitty or Hyprland, and the reset that follows
  # ends the Hyprland session. This turns off Mesa's color compression (DCC), a
  # suspect. Remove it if a "[gfxhub] page fault" comes back in the kernel log.
  environment.sessionVariables.AMD_DEBUG = "nodcc";

  # Time zone, locale and keyboard
  time.timeZone = "Europe/Paris";
  i18n.defaultLocale = "en_US.UTF-8";
  i18n.extraLocaleSettings = {
    LC_ADDRESS = "fr_FR.UTF-8";
    LC_IDENTIFICATION = "fr_FR.UTF-8";
    LC_MEASUREMENT = "fr_FR.UTF-8";
    LC_MONETARY = "fr_FR.UTF-8";
    LC_NAME = "fr_FR.UTF-8";
    LC_NUMERIC = "fr_FR.UTF-8";
    LC_PAPER = "fr_FR.UTF-8";
    LC_TELEPHONE = "fr_FR.UTF-8";
    LC_TIME = "fr_FR.UTF-8";
  };
  services.xserver.xkb = {
    layout = "fr";
    variant = "";
  };
  console.keyMap = "fr";

  # Release this machine was first installed with: never change it
  system.stateVersion = "25.11";
}
