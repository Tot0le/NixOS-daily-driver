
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

    # System-level modules shared by every machine. The optional ones (cooling,
    # corsair, virtualization) are imported from hosts/<host>/default.nix by a
    # machine that needs them; no host imports them at the moment.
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
  hardware.steam-hardware.enable = true;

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
    extraGroups = [ "networkmanager" ] 
      ++ (if info.isAdmin then [ "wheel" ] else []);
  }) usersConfigs;

  # Install firefox.
  programs.firefox.enable = true;

  # Allow unfree packages
  nixpkgs.config.allowUnfree = true;

  # Force Micro as the default editor system-wide (fixes sudo git commands)
  environment.variables = {
    EDITOR = "micro";
    VISUAL = "micro";
  };

  # Unlock GNOME Keyring automatically upon TTY console login using PAM session credentials.
  # This exposes the SSH agent and stored secrets without prompting for passwords post-login.
  security.pam.services.login.enableGnomeKeyring = true;

  programs.steam = {
    enable = true;
    remotePlay.openFirewall = true; # Open ports in the firewall for Steam Remote Play
    dedicatedServer.openFirewall = true; # Open ports in the firewall for Source Dedicated Server
    localNetworkGameTransfers.openFirewall = true; # Open ports in the firewall for Steam Local Network Game Transfers
  };

  # List packages installed in system profile. To search, run:
  # $ nix search wget
  environment.systemPackages = with pkgs; [
  #  vim # Do not forget to add an editor to edit configuration.nix! The Nano editor is also installed by default.
  #  wget
    # Basic tools
    gnome-text-editor
    pkgs.git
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

  # The first terminal shows what the account's flake will install and waits:
  # Enter alone installs, anything else typed does not, and Ctrl+C leaves time
  # to edit the file first. Tested in a pty with bash 5.3: trapping INT would
  # not end `read` (the next line typed became the answer and installed
  # anyway), so Ctrl+C is left to abort the start-up files, and what to do next
  # is said before the question.
  environment.interactiveShellInit = ''
    # -t 0: without a terminal nobody can answer, so nothing is printed or set.
    # -O: a root shell that kept the user's HOME must not install into it.
    if [ -t 0 ] && [ -O "$HOME/.config/home-manager/flake.nix" ] && ! command -v home-manager &> /dev/null && [ -z "$HM_IS_INSTALLING" ]
    then
        # Set before asking, so that a shell started from this one does not ask again
        export HM_IS_INSTALLING=1
        echo "🚀 Your personal environment is not installed yet. What it will contain is listed in"
        echo "   $HOME/.config/home-manager/flake.nix"
        echo "   one line per feature and one name per application."
        echo "   To leave something out: press Ctrl+C, delete its line (keep base.nix) with"
        echo "   micro ~/.config/home-manager/flake.nix, then open a new terminal."
        echo ""
        # A variable rather than $REPLY, unset afterwards, so the answer does not
        # stay in the user's shell; only an empty line installs, so that text
        # typed ahead of the question is not taken as a yes
        if read -r -p "Press Enter to install now, or Ctrl+C to edit the file first. " hmFirstAnswer
        then
            if [ -z "$hmFirstAnswer" ]
            then
                echo "Installing (a few minutes, needs the network)..."
                if nix run github:nix-community/home-manager/release-26.05 -- switch --flake "$HOME/.config/home-manager" -b bak
                then
                    echo ""
                    echo "✅ Workspace ready. Tools and shortcuts deployed."
                    echo "🔄 Please close and reopen this terminal to activate Zsh."
                else
                    echo ""
                    echo "❌ ERROR: Installation failed!"
                    echo "Please fix the configuration errors above, then open a new terminal to try again."
                fi
            else
                echo "Not installed: only Enter alone installs. Open a new terminal to be asked again."
            fi
        else
            # Ctrl+D ends input without Ctrl+C's abort, so this branch can say why
            # nothing happened
            echo ""
            echo "Not installed. Open a new terminal when you are ready."
        fi
        unset hmFirstAnswer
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

  # Optimize storage by hardlinking identical files in the Nix store
  nix.settings.auto-optimise-store = true;
  

}
