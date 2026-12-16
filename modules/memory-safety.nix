# /etc/nixos/modules/memory-safety.nix
# What keeps a machine usable when its memory runs out. With no swap and only
# the kernel's OOM killer, which acts too late (systemd-oomd is on by default
# but manages no unit), the desktop froze completely on 12 December 2026 with
# two Java processes running and its 31 GiB filling up (docs/dev/status.md).
{ ... }:

{
  # Compressed swap in RAM: time to react before memory is exhausted, not room
  # to work in. Kept at a quarter of RAM rather than nixpkgs' half: earlyoom
  # only acts once swap is nearly full too, and swapping pages that compress
  # poorly to zram frees little RAM, so the larger the device, the longer the
  # machine thrashes before earlyoom acts.
  zramSwap = {
    enable = true;
    memoryPercent = 25;
  };

  # earlyoom rather than systemd-oomd: oomd kills a whole cgroup, and under
  # Hyprland everything the compositor starts shares its session scope, so it
  # would end the whole session. earlyoom sends SIGTERM to one process, the
  # one with the highest oom_score (the Java process in the case above),
  # which gives a Minecraft server a chance to save before it stops.
  # Notifications stay off: nixpkgs warns that they let any local account
  # flood the sessions.
  services.earlyoom = {
    enable = true;
    # The compositor, the desktop shell and keyd are made less likely to be
    # chosen (--avoid lowers their oom_score by 300), not exempt: --ignore
    # would leave nothing to kill if one of them were the leak. keyd because
    # it carries every keystroke, Magic SysRq included.
    # Names as /proc/<pid>/comm gives them: wrapped NixOS binaries appear
    # under a leading dot, cut at 15 characters (.Hyprland-wrapp,
    # .quickshell-wra, .gnome-shell-wr). [.] rather than \. because systemd
    # drops one level of backslashes when it splits $EARLYOOM_ARGS.
    extraArgs = [
      "--avoid"
      "^([.]?gnome-shell.*|[.]?Hyprland.*|[.]?quickshell.*|Xwayland|keyd)$"
    ];
  };

  # Magic SysRq keys. systemd's 50-default.conf sets 16 (sync only); 244 adds
  # 4 (keyboard control, the R of R-E-I-S-U-B), 32 (remount read-only),
  # 64 (signals, including F, which calls the kernel's OOM killer once) and
  # 128 (reboot and power off). Console log level (2), debug dumps (8) and
  # real-time nice (256) stay closed.
  boot.kernel.sysctl."kernel.sysrq" = 244;
}
