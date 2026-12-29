# Copies a Minecraft server to another computer once a day, with restic over SSH.
# Skipped while the server runs: its files change during the copy.
{ config, lib, pkgs, ... }:

let
  cfg = config.services.minecraftBackup;
  # Uses a key of its own instead of the account's usual one
  sftp = "sftp.command='ssh ${cfg.host} -i ${cfg.sshKey} -o IdentitiesOnly=yes -o BatchMode=yes -s sftp'";
in
{
  options.services.minecraftBackup = {
    enable = lib.mkEnableOption "the daily copy of a Minecraft server";
    user = lib.mkOption {
      type = lib.types.str;
      example = "alice";
      description = "Account that owns the server, the SSH key and the password file.";
    };
    folder = lib.mkOption {
      type = lib.types.str;
      example = "/home/alice/minecraft/my-server";
      description = "Folder of the Minecraft server to copy.";
    };
    host = lib.mkOption {
      type = lib.types.str;
      example = "server";
      description = "SSH name of the remote.";
    };
    remoteFolder = lib.mkOption {
      type = lib.types.str;
      example = "/home/alice/minecraft/my-server-backup";
      description = "Folder where the copy arrives.";
    };
    sshKey = lib.mkOption {
      type = lib.types.str;
      example = "/home/alice/.ssh/minecraft-backup";
      description = "Path of the private key.";
    };
    passwordFile = lib.mkOption {
      type = lib.types.str;
      example = "/home/alice/.config/restic/minecraft";
      description = "Path of the password file.";
    };
    keep = lib.mkOption {
      type = lib.types.ints.positive;
      default = 2;
      description = "How many copies to keep.";
    };
    port = lib.mkOption {
      type = lib.types.port;
      default = 25565;
      description = "Port of the server, used to tell whether it is running.";
    };
  };

  config = lib.mkIf cfg.enable {
    services.restic.backups.minecraft = {
      user = cfg.user;
      # The folder itself: see WorkingDirectory below
      paths = [ "." ];
      exclude = map (d: "${cfg.folder}/${d}") [ "logs" "crash-reports" ];
      repository = "sftp:${cfg.host}:${cfg.remoteFolder}";
      extraOptions = [ sftp ];
      passwordFile = cfg.passwordFile;
      initialize = true;
      # A power cut can leave a lock, which would block every later copy
      backupPrepareCommand = "${pkgs.restic}/bin/restic -o ${sftp} unlock || true";
      extraBackupArgs = [ "--skip-if-unchanged" ];
      pruneOpts = [ "--keep-last ${toString cfg.keep}" ];
      timerConfig = { OnCalendar = "12:30"; Persistent = true; };
    };
    systemd.services.restic-backups-minecraft.serviceConfig = {
      WorkingDirectory = cfg.folder;
      ExecCondition = pkgs.writeShellScript "minecraft-stopped"
        "! (exec 3<>/dev/tcp/127.0.0.1/${toString cfg.port}) 2>/dev/null";
    };
  };
}
