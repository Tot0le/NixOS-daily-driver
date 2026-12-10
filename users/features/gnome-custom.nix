# /etc/nixos/users/features/gnome-custom.nix
{ config, pkgs, lib, ... }:

let
  # Copied to my.gnome.wallpaper when no image is there yet
  defaultWallpaper = "${../../conf/theme/wallpaper.jpg}";
in
{
  # The defaults are what the former all-Feature layout set, so an account only
  # writes a my.gnome line in its flake to differ from them
  options.my.gnome = {
    wallpaper = lib.mkOption {
      type = lib.types.str;
      # A copy in the home folder rather than the store path, so that the
      # account can replace the image without Nix (see initWallpaper below)
      default = "${config.home.homeDirectory}/Pictures/default_wallpaper.jpg";
      defaultText = lib.literalExpression ''"''${config.home.homeDirectory}/Pictures/default_wallpaper.jpg"'';
      description = "Path to the user wallpaper file.";
    };
    desktopIcons = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Enable or disable desktop icons (DING).";
    };
    taskbar = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Enable a persistent or intellihide taskbar (Dash-to-Dock extension).";
    };
  };

  config = {
    # Install extensions based on user-defined options
    home.packages = with pkgs.gnomeExtensions; [
      dash-to-dock
      blur-my-shell
      just-perfection
      appindicator
    ] ++ lib.optionals config.my.gnome.desktopIcons [
      desktop-icons-ng-ding
    ] ++ lib.optionals config.my.gnome.taskbar [
      dash-to-dock
    ];

    # Manage global desktop appearance via GTK
    gtk = {
      enable = true;
      theme = {
        name = "Catppuccin-Mocha-Compact-Blue-Dark";
        package = pkgs.catppuccin-gtk.override {
          accents = [ "blue" ];
          size = "compact";
          variant = "mocha";
        };
      };
      iconTheme = {
        name = "Tela-circle-dark";
        package = pkgs.tela-circle-icon-theme;
      };
      gtk3.extraConfig = {
        gtk-application-prefer-dark-theme = 1;
      };
      gtk4.extraConfig = {
        gtk-application-prefer-dark-theme = 1;
      };
      # GTK 4 apps ignore the GTK 3 theme. The legacy Home Manager default
      # imports a gtk-4.0/gtk.css that this package does not ship, which
      # Nautilus reports as an error at every launch.
      gtk4.theme = null;
    };

    # Force stubborn applications to use the dark theme
    home.sessionVariables.GTK_THEME = "Catppuccin-Mocha-Compact-Blue-Dark";

    # Persist theme and extension settings in the dconf database
    dconf.settings = {
      "org/gnome/desktop/interface" = {
        color-scheme = "prefer-dark";
        # Found set to 'default' on the maintainer's account (origin unknown),
        # a theme no folder provides: GNOME then drew a white square
        cursor-theme = "Adwaita";
      };
      "org/gnome/desktop/wm/preferences" = {
        theme = "Catppuccin-Mocha-Compact-Blue-Dark";
        focus-new-windows = "smart";
      };
      "org/gnome/desktop/background" = {
        picture-uri = "file://${config.my.gnome.wallpaper}";
        picture-uri-dark = "file://${config.my.gnome.wallpaper}";
      };
      "org/gnome/desktop/screensaver" = {
        picture-uri = "file://${config.my.gnome.wallpaper}";
      };
      "org/gnome/shell" = {
        disable-user-extensions = false;
        enabled-extensions = [
          "blur-my-shell@aunetx"
          "just-perfection-desktop@just-perfection"
          "appindicatorsupport@rgcjonas.gmail.com"
        ] ++ lib.optionals config.my.gnome.desktopIcons [
          "ding@rastersoft.com"
        ] ++ lib.optionals config.my.gnome.taskbar [
          "dash-to-dock@micxgx.gmail.com"
        ];
        disabled-extensions = lib.optionals (!config.my.gnome.taskbar) [
          "dash-to-dock@micxgx.gmail.com"
        ];
      };
      # Conditionally configure the dock only if the extension is enabled
      "org/gnome/shell/extensions/dash-to-dock" = lib.mkIf config.my.gnome.taskbar {
        intellihide = true;
      };
    };

    # Auto-generate a comprehensive beginner tutorial in the Pictures folder
    home.file."Pictures/README-wallpaper.txt".text = ''
      ================================================
      🎨 TUTORIAL: HOW TO CHANGE YOUR WALLPAPER
      ================================================
    
      1. OPEN THE TERMINAL (OR CONSOLE):
         - Press Super + C (Your custom keyboard shortcut).
         - OR press the 'Windows' key (Super), type 'Console' or 'Terminal', and press Enter.
    
      2. OPEN YOUR PERSONAL CONFIGURATION FILE:
         - In the console, type the following command and press Enter:
           micro ~/.config/home-manager/flake.nix

      3. SET THE WALLPAPER PATH:
         - Use the arrow keys to find the line: # Personal additions go below this line
         - Just below it, add a line with the path of your new image, for example:
           { my.gnome.wallpaper = "/home/${config.home.username}/Pictures/my_new_photo.jpg"; }
         - NOTE: The path "/home/${config.home.username}/Pictures" is exactly
           the 'Pictures' folder you see in your file explorer.
         - If that line is already there, change the path inside the quotes instead.
         - To Save: Press Ctrl + S
         - To Quit: Press Ctrl + Q

      4. APPLY YOUR CHANGES:
         - In the console, type these commands and press Enter after each:
           cd ~/.config/home-manager
           home-manager switch --flake . -b bak
    
      ⚠️ IMPORTANT: THE GNOME CACHE TRAP ⚠️
      If you replace your image file but keep the SAME name (e.g., default_wallpaper.jpg),
      GNOME will not see the change immediately due to memory caching.
      -> SOLUTION: Log out of your session and log back in, or simply use a different filename!
    '';

    # Prevent basic wallpaper: Copy default wallpaper if the user's target path doesn't exist yet
    home.activation.initWallpaper = lib.hm.dag.entryAfter ["writeBoundary"] ''
      TARGET_WALLPAPER="${config.my.gnome.wallpaper}"
      TARGET_DIR=$(dirname "$TARGET_WALLPAPER")
      
      if [ ! -f "$TARGET_WALLPAPER" ]
      then
        $DRY_RUN_CMD mkdir -p "$TARGET_DIR"
        $DRY_RUN_CMD cp ${defaultWallpaper} "$TARGET_WALLPAPER"
        $DRY_RUN_CMD chmod 644 "$TARGET_WALLPAPER"
      fi
    '';
  };
 }
