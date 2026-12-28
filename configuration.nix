
# Edit this configuration file to define what should be installed on
# your system.  Help is available in the configuration.nix(5) man page
# and in the NixOS manual (accessible by running ‘nixos-help’).

# TODO : steam, gérer compatibilité traduction programme windows en linux (epic games), feather client (minecraft)
# TODO : gérer les fichiers pour serveur minecraft
# TODO : gérer tout les autres fichiers personnels pour transférer les fichiers entre les deux OS

# /etc/nixos/configuration.nix
{ config, pkgs, lib, inputs, ... }:

let
  # The accounts of this machine, declared in hosts/<host>/users.nix
  usersConfigs = config.my.users;
  
  # Extract names for module propagation
  userList = builtins.attrNames usersConfigs;

  # Each account's flake as it is written at creation, from its layout.
  # Rendered here rather than in the activation script so that a mistake in a
  # layout fails the build (see the assertions below) instead of a first login.
  render = import ./users/render.nix;
  layoutFile = name: ./users/layouts + "/${name}.nix";
  homeFlakes = lib.mapAttrs (userName: userInfo: pkgs.writeText "home-flake-${userName}.nix" (render.flake {
    template = builtins.readFile ./users/templates/home-flake.nix;
    username = userName;
    nixpkgsRev = inputs.nixpkgs.rev;
    layout = import (layoutFile userInfo.layout);
  })) usersConfigs;

  # What is wrong with a layout, as messages: an older layout written as a
  # module, a missing base, names that do not exist
  layoutProblems = layoutName:
    let layout = import (layoutFile layoutName);
    in if !(builtins.isAttrs layout && layout ? features && layout ? packages)
    then [ "format: expected { features = [ ... ]; packages = [ ... ]; }" ]
    else lib.optional (!builtins.elem "base" layout.features) "feature list: 'base' is missing, and the other features need it"
      ++ map (f: "feature '${f}' (no users/features/${f}.nix)")
         (builtins.filter (f: !builtins.pathExists (./users/features + "/${f}.nix")) layout.features)
      ++ map (p: "package '${p}' (not in nixpkgs)")
         (builtins.filter (p: !lib.hasAttrByPath (lib.splitString "." p) pkgs) layout.packages);
in
{
  imports = [
    ./modules/users.nix

    # System-level modules shared by every machine. Optional modules live in
    # modules/ and are imported from hosts/<host>/default.nix by the machines
    # that need them; see docs/dev/reference/README.md for the list.
    ./modules/monitoring.nix
    ./modules/docker.nix
    ./modules/keyd.nix
  ];
  
  # Global arguments for modules
  _module.args = { inherit userList usersConfigs; };

  # Layouts are only read when an account is created, so check the ones this
  # machine's accounts use at every build rather than let a typo surface on
  # someone's first login. A layout no account uses is not checked.
  assertions = lib.concatLists (lib.mapAttrsToList (userName: userInfo:
    if !builtins.pathExists (layoutFile userInfo.layout) then [ {
      assertion = false;
      message = "Account '${userName}': layout '${userInfo.layout}' does not exist (no users/layouts/${userInfo.layout}.nix).";
    } ] else map (problem: {
      assertion = false;
      message = "Layout '${userInfo.layout}' (account '${userName}'), wrong ${problem}.";
    }) (layoutProblems userInfo.layout)
  ) usersConfigs);


  services.flatpak.enable = true;
  

  # networking.wireless.enable = true;  # Enables wireless support via wpa_supplicant. conflict with networking.networkmanager.enable = true;

  # Configure network proxy if necessary
  # networking.proxy.default = "http://user:password@proxy:port/";
  # networking.proxy.noProxy = "127.0.0.1,localhost,internal.domain";

  # Enable networking
  networking.networkmanager.enable = true;

  # Time zone, locale and keyboard are machine settings: see hosts/<host>/default.nix

  # Enable the X11 windowing system.
  services.xserver.enable = true;
  # Enable the GNOME Desktop Environment.
  services.displayManager.gdm.enable = true;
  services.desktopManager.gnome.enable = true;

  # Enable Hyprland Wayland compositor globally.
  programs.hyprland.enable = true;

  

  # Enable CUPS to print documents.
  services.printing.enable = true;

  # Enable sound with pipewire.
  services.pulseaudio.enable = false;
  security.rtkit.enable = true;
  services.pipewire = {
    enable = true;
    alsa.enable = true;
    alsa.support32Bit = true;
    pulse.enable = true;
    # If you want to use JACK applications, uncomment this
    #jack.enable = true;

    # use the example session manager (no others are packaged yet so this is enabled by default,
    # no need to redefine it in your config for now)
    #media-session.enable = true;
  };

  # Enable touchpad support (enabled default in most desktopManager).
  # services.xserver.libinput.enable = true;

  # Generate user accounts with conditional admin rights
  users.users = pkgs.lib.mapAttrs (name: info: {
    isNormalUser = true;
    description = info.fullName;
    
    # Base groups for everyone
    # Add 'wheel' only if isAdmin is true
    extraGroups = [ "networkmanager" ] ++ lib.optional info.isAdmin "wheel";
  }) usersConfigs;

  # Install firefox.
  programs.firefox.enable = true;

  # Allow unfree packages
  nixpkgs.config.allowUnfree = true;

  # Unlock GNOME Keyring automatically upon TTY console login using PAM session credentials.
  # This exposes the SSH agent and stored secrets without prompting for passwords post-login.
  security.pam.services.login.enableGnomeKeyring = true;

  # Controllers need no group. Steam turns on hardware.steam-hardware, whose
  # udev rules load uinput and tag /dev/uinput and supported pads "uaccess",
  # so the user of the active session gets an ACL on them; evdev pads get the
  # same from systemd. The "uinput" group comes from keyd (hardware.uinput).
  # "input" is left out on purpose: it would let an account read every keyboard.
  programs.steam = {
    enable = true;
    remotePlay.openFirewall = true; # Open ports in the firewall for Steam Remote Play
    dedicatedServer.openFirewall = true; # Open ports in the firewall for Source Dedicated Server
    localNetworkGameTransfers.openFirewall = true; # Open ports in the firewall for Steam Local Network Game Transfers
  };

  # List packages installed in system profile.
  environment.systemPackages = with pkgs; [
  #  vim # Do not forget to add an editor to edit configuration.nix! The Nano editor is also installed by default.
  #  wget
    # Basic tools
    gnome-text-editor
    # Lets Nautilus load extensions written in Python. Adds nothing by itself;
    # the kitty-terminal feature brings one. Here because Nautilus reads its
    # loader from the system only (NAUTILUS_4_EXTENSION_DIR).
    nautilus-python
    pkgs.micro
    pkgs.btop
    
    # Programmation Languages
    python3

    # Some dependencies
    nbfc-linux
    wl-clipboard
    libnotify

    lunar-client
    libreoffice
  ];

  nix.settings.experimental-features = [ "nix-command" "flakes" ];

  # So that every account's flake can read /etc/nixos as a Git repository
  # (git+file:, users/templates/home-flake.nix). git refuses a repository
  # owned by another account, and libgit2, through which Nix reads it, copies
  # the rule: a repository's own .git/config can make whoever runs git in it
  # run commands (core.fsmonitor, core.hooksPath, filters). With this line,
  # any account's git in /etc/nixos follows the administrator's .git/config.
  # The administrator already has sudo and already writes the code every
  # account builds, so trusting the repository gives no one more than they
  # have. Exactly this path, never "*": every other repository keeps the
  # protection. enable installs git, hence no pkgs.git in systemPackages.
  programs.git = {
    enable = true;
    config.safe.directory = [ "/etc/nixos" ];
  };

  # The first terminal shows what the account's flake will install and asks:
  # Enter alone installs, "e" opens the file in an editor and installs once it
  # is closed, anything else installs nothing. Only an empty line or "e" acts,
  # so that text typed ahead of the question is not taken as a yes. Ctrl+C at
  # the question is not trapped: tested in a pty with bash 5.3, a trap on INT
  # did not end `read` (the next line typed became the answer), so it is left
  # to abort the start-up files.
  environment.interactiveShellInit = ''
    # -t 0: without a terminal nobody can answer, so nothing is printed or set.
    # -O: a root shell that kept the user's HOME must not install into it.
    # No flake.lock: the flake was never built, even when a home-manager
    # command exists, as on a machine moved from the older home.nix setup.
    if [ -t 0 ] && [ -O "$HOME/.config/home-manager/flake.nix" ] && { ! command -v home-manager &> /dev/null || [ ! -e "$HOME/.config/home-manager/flake.lock" ]; } && [ -z "$HM_IS_INSTALLING" ]
    then
        # Set before asking, so that a shell started from this one does not ask again
        export HM_IS_INSTALLING=1
        # The editor for "e", chosen from what really exists rather than from the
        # session type, so that a text console and Hyprland work too. $VISUAL is
        # the user's own choice (the system no longer sets it). GNOME Text
        # Editor needs a display, and --standalone makes it a new process that
        # only exits when its window closes: without it, an editor already open
        # would take the file and the command would return at once, installing
        # before the user is done. Last comes $EDITOR, nano by NixOS's default.
        hmFirstEditorErrors=/dev/stderr
        if [ -n "$VISUAL" ]
        then
            hmFirstEditor="$VISUAL"
            hmFirstEditorName="$VISUAL (your VISUAL editor)"
            hmFirstEditorKeys="save, then close it"
        elif command -v gnome-text-editor &> /dev/null && { [ -n "$WAYLAND_DISPLAY" ] || [ -n "$DISPLAY" ]; }
        then
            hmFirstEditor="gnome-text-editor --standalone"
            hmFirstEditorName="GNOME Text Editor (in a new window)"
            hmFirstEditorKeys="Ctrl+S saves, then close the window"
            # It prints GTK warnings in the terminal even when all goes well,
            # which a newcomer would read as errors; a real failure still shows
            # through its exit status
            hmFirstEditorErrors=/dev/null
        else
            hmFirstEditor="''${EDITOR:-nano}"
            case "''${hmFirstEditor##*/}" in
                nano) hmFirstEditorName="nano (in this terminal)"
                      hmFirstEditorKeys="Ctrl+O then Enter saves, Ctrl+X closes" ;;
                micro) hmFirstEditorName="micro (in this terminal)"
                       hmFirstEditorKeys="Ctrl+S saves, Ctrl+Q closes" ;;
                *) hmFirstEditorName="$hmFirstEditor"
                   hmFirstEditorKeys="save, then close it" ;;
            esac
        fi
        echo "🚀 Your personal environment is not installed yet. What it will contain is listed in"
        echo "   $HOME/.config/home-manager/flake.nix"
        echo "   one line per feature and one name per application. To leave something out,"
        echo "   delete its line there (keep base.nix)."
        echo ""
        # A home.nix means a machine moved from the older setup: installing from
        # that setup's Hyprland session once failed on hypridle.service and
        # broke the session, while GNOME worked
        if [ -e "$HOME/.config/home-manager/home.nix" ] && [[ "$XDG_CURRENT_DESKTOP" == *Hyprland* ]]
        then
            echo "⚠️  This account comes from the older setup and this is a Hyprland session:"
            echo "   install from GNOME instead. Answer anything but Enter or e, log out, and"
            echo "   choose GNOME with the gear icon of the login screen."
            echo ""
        fi
        echo "   Enter alone     install now"
        echo "   e, then Enter   open that file first in $hmFirstEditorName, then install"
        echo "                   when it closes: $hmFirstEditorKeys"
        echo "   anything else   install nothing for now: a new terminal asks again"
        echo ""
        # Variables rather than $REPLY, unset at the end, so nothing stays in the
        # user's shell
        hmFirstInstall=""
        if read -r -p "Your choice: " hmFirstAnswer
        then
            case "$hmFirstAnswer" in
                "")
                    hmFirstInstall=1
                    ;;
                e | E)
                    echo "Opening it in $hmFirstEditorName: $hmFirstEditorKeys."
                    echo "The installation starts when the editor is closed."
                    # Unquoted on purpose: $VISUAL may carry options, such as
                    # "code --wait", like git and sudoedit accept
                    if $hmFirstEditor "$HOME/.config/home-manager/flake.nix" 2> "$hmFirstEditorErrors"
                    then
                        hmFirstInstall=1
                    else
                        echo "The editor did not close normally: nothing installed. Open a new terminal to try again."
                    fi
                    ;;
                *)
                    echo "Not installed. Open a new terminal to be asked again."
                    ;;
            esac
        else
            # Ctrl+D ends input without Ctrl+C's abort, so this branch can say why
            # nothing happened
            echo ""
            echo "Not installed. Open a new terminal when you are ready."
        fi

        if [ -n "$hmFirstInstall" ]
        then
            echo "Installing: this downloads a lot and can take a long time. Ctrl+C stops it."
            # Interrupted, home-manager prints an error and exits with 1, like a
            # failure. Run in the background, it leaves this shell in the
            # foreground, so Ctrl+C reaches the trap below, which records it and
            # passes it on. stdin is /dev/null: a background job reading the
            # terminal would be stopped. The braces with 2> /dev/null hide the job
            # number; 3>&2 keeps the real stderr for the job itself.
            # set -m: during the start-up files bash shows job control as on but
            # still starts jobs in its own process group (tested with bash 5.3),
            # where they would ignore Ctrl+C and could not be reached as a group.
            set -m
            hmFirstStopped=""
            trap 'hmFirstStopped=1' INT
            { nix run github:nix-community/home-manager/release-26.05 -- switch --flake "$HOME/.config/home-manager" -b bak < /dev/null 2>&3 3>&- & } 3>&2 2> /dev/null
            hmFirstPid=$!
            wait "$hmFirstPid"
            hmFirstStatus=$?
            # Still there after wait returned: Ctrl+C was pressed, or the job
            # touched the terminal and was suspended. Pass Ctrl+C on, resume a
            # suspended job, and after ten rounds kill it, so this never loops
            # for ever.
            hmFirstTries=0
            while kill -0 "$hmFirstPid" 2> /dev/null
            do
                hmFirstTries=$((hmFirstTries + 1))
                if [ "$hmFirstTries" -gt 10 ]
                then
                    kill -KILL -- "-$hmFirstPid" 2> /dev/null
                elif [ -n "$hmFirstStopped" ]
                then
                    kill -INT -- "-$hmFirstPid" 2> /dev/null
                fi
                kill -CONT -- "-$hmFirstPid" 2> /dev/null
                wait "$hmFirstPid"
                hmFirstStatus=$?
            done
            # Without this, the shell would announce the finished job at its first prompt
            disown "$hmFirstPid" 2> /dev/null
            trap - INT

            # Success first: Ctrl+C pressed as it was finishing changes nothing
            echo ""
            if [ "$hmFirstStatus" -eq 0 ]
            then
                echo "✅ Workspace ready. Tools and shortcuts deployed."
                echo "🔄 Please close and reopen this terminal to activate Zsh."
            elif [ -n "$hmFirstStopped" ]
            then
                # Stopped late, home-manager may already be installed, and then
                # no terminal asks again
                echo "⏹️  Installation stopped before the end. Open a new terminal window to start it again."
                echo "   If it does not ask, run:"
                echo "   nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak"
            else
                echo "❌ Installation failed: the messages above say why. It is often a line of"
                echo "   $HOME/.config/home-manager/flake.nix: fix it, then open a new terminal to try again."
                # flake.lock is written before the build: on an account that
                # already has a home-manager command, nothing will ask again
                echo "   If it does not ask, run:"
                echo "   nix run github:nix-community/home-manager/release-26.05 -- switch --flake ~/.config/home-manager -b bak"
            fi
        fi
        unset hmFirstEditor hmFirstEditorName hmFirstEditorKeys hmFirstEditorErrors hmFirstAnswer hmFirstInstall hmFirstStopped hmFirstPid hmFirstStatus hmFirstTries
    fi
  '';

  # Seed a per-user flake once; after that the file belongs to the user
  # Runs once the accounts and their home directories exist; otherwise root would
  # create a new account's home and its owner could not log in
  system.activationScripts.setupUserHomes.deps = [ "users" ];
  system.activationScripts.setupUserHomes.text = ''
    ${builtins.concatStringsSep "\n" (pkgs.lib.mapAttrsToList (userName: _: ''
      declare hmConfigDir="/home/${userName}/.config/home-manager"

      if [ ! -f "$hmConfigDir/flake.nix" ]
      then
          ${pkgs.coreutils}/bin/mkdir -p "$hmConfigDir"
          # Mode 644: the copy from the store would be read-only for its owner
          ${pkgs.coreutils}/bin/install -m 644 ${homeFlakes.${userName}} "$hmConfigDir/flake.nix"
          ${pkgs.coreutils}/bin/chown -R ${userName}:users "/home/${userName}/.config"
      fi
    '') usersConfigs)}
  '';
  
  # Force micro to use system clipboard (wl-clipboard)
  environment.etc."micro/settings.json".text = ''
    {
        "clipboard": "external"
    }
  '';
  
  # Enable dconf to allow custom GNOME settings
  programs.dconf.enable = true;

  # Some programs need SUID wrappers, can be configured further or are
  # started in user sessions.
  # web diagnostic & cybersecurity tools
  # programs.mtr.enable = true;
  # programs.gnupg.agent = {
  #   enable = true;
  #   enableSSHSupport = true;
  # };

  # List services that you want to enable:

  # Enable the OpenSSH daemon.
  # services.openssh.enable = true;


  # Open ports in the firewall.
  # Autorize the default minecraft ports 25565
  networking.firewall.allowedTCPPorts = [ 25565 ];
  # networking.firewall.allowedUDPPorts = [ ... ];
  # Or disable the firewall altogether.
  # networking.firewall.enable = false;

  # Automate garbage collection to prevent storage exhaustion
  nix.gc = {
    automatic = true;
    dates = "weekly";
    options = "--delete-older-than 14d";
  };

  # Delete /tmp file when boot
  boot.tmp.cleanOnBoot = true;

  # Optimize storage by hardlinking identical files in the Nix store
  nix.settings.auto-optimise-store = true;
  

}
