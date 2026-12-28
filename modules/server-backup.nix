# Runs the script "server-backup", which sits next to this file, every day.
# The script copies the restic repositories of a server to this machine, and can be
# used without NixOS. Its settings are in ~/.config/server-backup/config of the user
# below: see config.example and docs/SAUVEGARDES.md in host-it-yourself.
#
# This machine pulls: the server has no access to it, and cannot delete the copies.
# It can still send false snapshots with any date. The script therefore decides what
# to delete by the time this machine received each snapshot, and deletes nothing when
# something looks wrong. What arrives after a break-in cannot be trusted, even so.
{ config, lib, pkgs, ... }:

let
  cfg = config.services.serverBackup;

  server-backup = pkgs.writeShellApplication {
    name = "server-backup";
    runtimeInputs = with pkgs; [ restic openssh jq libnotify coreutils util-linux gnugrep gnused ];
    text = builtins.readFile ./server-backup;
  };

  # Same as systemd/*.service, for the other distributions
  common = {
    wants = [ "network-online.target" ];
    after = [ "network-online.target" ];
    # A new configuration must not interrupt a copy, nor wait for it
    restartIfChanged = false;
    serviceConfig = {
      Type = "oneshot";
      User = cfg.user;
      Nice = 10;
      IOSchedulingClass = "idle";
    };
  };
in
{
  options.services.serverBackup = {
    enable = lib.mkEnableOption "the daily copy of the restic repositories of a server";
    user = lib.mkOption {
      type = lib.types.str;
      example = "alice";
      description = "Account that owns the copies, the SSH key and the settings. Required.";
    };
  };

  config = lib.mkIf cfg.enable {
    environment.systemPackages = [ server-backup pkgs.restic ];

    systemd.services.server-backup = lib.recursiveUpdate common {
      description = "Copy of the server backups";
      # It tries again by itself, and notifies when it gives up
      serviceConfig.ExecStart = "${lib.getExe server-backup} --retry";
    };
    systemd.timers.server-backup = {
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnCalendar = "12:00";
        # Machine off at noon: catch up at the next boot
        Persistent = true;
      };
    };

    systemd.services.server-backup-check = lib.recursiveUpdate common {
      description = "Warning when the server backups are too old";
      serviceConfig.ExecStart = "${lib.getExe server-backup} --check";
    };
    systemd.timers.server-backup-check = {
      wantedBy = [ "timers.target" ];
      timerConfig = {
        OnBootSec = "10min";
        OnUnitActiveSec = "1h";
      };
    };
  };
}
