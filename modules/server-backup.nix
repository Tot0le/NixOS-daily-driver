# /etc/nixos/modules/server-backup.nix
# Copies the restic repositories of the home server to this machine every day.
# The machine pulls: the server has no access to it, so a compromised or broken
# server cannot delete these copies. The host that imports this module sets the
# account: systemd.services.server-backup.serviceConfig.User
{ pkgs, ... }:

let
  server-backup = pkgs.writeShellApplication {
    name = "server-backup";
    runtimeInputs = [ pkgs.restic pkgs.openssh pkgs.coreutils pkgs.libnotify ];
    text = ''
      # server-backup              server -> ~/server-backups
      # server-backup /some/disk   ~/server-backups -> /some/disk/server-backups
      #
      # Stops, keeping the existing copies, when they exceed SERVER_BACKUP_MAX_GB
      # or when the disk has less than SERVER_BACKUP_MIN_FREE_GB left.

      # The one that can grow comes last: if it hits a limit, the others are done
      repositories=(hiy-ca mondes hiy-mondes)
      max_gb=''${SERVER_BACKUP_MAX_GB:-30}
      min_free_gb=''${SERVER_BACKUP_MIN_FREE_GB:-20}
      here="$HOME/server-backups"
      export RESTIC_PASSWORD_FILE="$HOME/.config/server-backup/password"
      export RESTIC_FROM_PASSWORD_FILE="$RESTIC_PASSWORD_FILE"
      options=(--quiet)

      if [ $# -eq 0 ]; then
        target="$here"
        # The server gives this key read-only access: it cannot take a lock there
        ssh="ssh -i $HOME/.ssh/server-backup -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=15"
        options+=(--no-lock -o "sftp.command=$ssh ''${SERVER_BACKUP_HOST:-serveur} -s sftp")
        source_of() { echo "sftp:server:backups/$1"; }
      else
        [ -d "$1" ] || { echo "$1: no such directory (is the disk plugged in?)" >&2; exit 1; }
        target="$1/server-backups"
        source_of() { echo "$here/$1"; }
      fi

      # Never below the retention on the server: what is forgotten here but still
      # there would be copied again every day.
      retention_of() {
        case "$1" in
          # Each snapshot already holds a week of history, and a played world is
          # almost entirely rewritten within weeks
          hiy-mondes) echo "--keep-daily 7 --keep-weekly 4 --keep-monthly 3" ;;
          *) echo "--keep-daily 14 --keep-weekly 8 --keep-monthly 24" ;;
        esac
      }

      reason=
      limit_reached() {
        local used free
        # restic renames files meanwhile: du may complain about one that is gone
        used=$({ du -s --block-size=1M "$target" 2>/dev/null || true; } | cut -f1)
        free=$(df --output=avail --block-size=1M "$target" | tail -n 1)
        if [ "$used" -ge $((max_gb * 1024)) ]; then
          reason="the copies take $((used / 1024)) GB, the limit is $max_gb GB"
        elif [ "$free" -lt $((min_free_gb * 1024)) ]; then
          reason="only $((free / 1024)) GB free on the disk, the minimum is $min_free_gb GB"
        else
          return 1
        fi
      }

      # Runs a command, and interrupts it as soon as a limit is reached
      guarded() {
        limit_reached && return 1
        "$@" &
        local pid=$!
        while kill -0 "$pid" 2>/dev/null; do
          if limit_reached; then
            kill -TERM "$pid" 2>/dev/null || true
            wait "$pid" || true
            return 1
          fi
          sleep 2
        done
        wait "$pid"
      }

      # From the system service, the desktop session has to be found by hand. At
      # boot it may not be open yet: wait up to 10 minutes.
      notify() {
        export DBUS_SESSION_BUS_ADDRESS="''${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}"
        for _ in $(seq 60); do
          notify-send -u critical -a server-backup "Server backup stopped" "$1" 2>/dev/null && return
          sleep 10
        done
        echo "no desktop session to show the notification" >&2
      }

      umask 077
      mkdir -p "$target"
      failed=0
      for name in "''${repositories[@]}"; do
        from=$(source_of "$name")
        repo="$target/$name"
        read -ra retention <<< "$(retention_of "$name")"
        # One broken repository must not prevent copying the others. Retention is
        # longer than on the server, so that nothing is copied again after being
        # forgotten here.
        if { [ -e "$repo/config" ] || restic -r "$repo" "''${options[@]}" init --from-repo "$from" --copy-chunker-params; } &&
           guarded restic -r "$repo" "''${options[@]}" copy --from-repo "$from" &&
           restic -r "$repo" --quiet forget "''${retention[@]}" --prune &&
           restic -r "$repo" --quiet check; then
          echo "$name: up to date in $target ($(du -sh "$repo" | cut -f1))"
        elif [ -n "$reason" ]; then
          # Removes what the interrupted copy left, not the previous copies
          restic -r "$repo" --quiet prune || true
          message="$name not copied: $reason. Previous copies are kept."
          echo "STOPPED: $message" >&2
          notify "$message"
          exit 3
        else
          echo "$name: FAILED" >&2
          failed=1
        fi
      done
      exit "$failed"
    '';
  };
in
{
  environment.systemPackages = [ server-backup pkgs.restic ];

  systemd.services.server-backup = {
    description = "Copy of the home server backups";
    wants = [ "network-online.target" ];
    after = [ "network-online.target" ];
    # Retries for about 4 hours, then stays failed (see systemctl --failed)
    startLimitIntervalSec = 5 * 3600;
    startLimitBurst = 16;
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${server-backup}/bin/server-backup";
      # Server off, or network not ready yet
      Restart = "on-failure";
      RestartSec = "15min";
      # A limit was reached: trying again would not help
      RestartPreventExitStatus = 3;
      Nice = 10;
    };
  };

  systemd.timers.server-backup = {
    wantedBy = [ "timers.target" ];
    timerConfig = {
      OnCalendar = "12:00";
      # Machine off at noon: catch up at the next boot
      Persistent = true;
    };
  };
}
