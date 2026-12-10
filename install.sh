#!/usr/bin/env bash
# First installation on a machine that already runs a fresh NixOS.
# Creates hosts/<machine>/ from what the NixOS installer decided for this
# machine (hardware, boot loader, release), declares the first account, then
# builds it and makes it the default at the next boot. The repository must be
# cloned in /etc/nixos.

set -euo pipefail

readonly REPO="/etc/nixos"
# The installer's own configuration, moved aside before cloning (see docs/user/install.md)
readonly ORIGINAL="/etc/nixos.orig"

die() {
    echo "❌ $*" >&2
    exit 1
}

[ "$EUID" -eq 0 ] || die "This script must be run with sudo."
[ "$(readlink -f "$(dirname "$0")")" = "$REPO" ] || die "Run this script from the repository cloned in $REPO."
cd "$REPO"
[ -f flake.nix ] && [ -d hosts ] || die "$REPO does not look like this repository."

echo "==============================================="
echo "🚀 NixOS daily driver - first installation"
echo "==============================================="
echo ""

# --- NixOS release ---------------------------------------------------------------

# A release as one number (26.05 -> 2605), so that two releases can be compared
releaseNumber() {
    [[ "$1" =~ ^([0-9]+)\.([0-9]+)$ ]] || return 1
    echo $(( 10#${BASH_REMATCH[1]} * 100 + 10#${BASH_REMATCH[2]} ))
}

# The machine ends up on the nixpkgs release flake.nix declares, whatever release
# the installer image ran. Checked before the questions, so that a refusal costs
# nothing.
declare configRelease=""
configRelease="$(grep -oE 'nixpkgs/nixos-[0-9]+\.[0-9]+' flake.nix | head -n 1 | sed 's|.*nixos-||' || true)"
releaseNumber "$configRelease" > /dev/null || die "Could not read the NixOS release flake.nix is built on (no 'nixpkgs/nixos-<release>' address)."
# Only the leading digits: a pre-release image reports e.g. "26.11pre912345.abcdef"
declare runningRelease=""
runningRelease="$(nixos-version | grep -oE '^[0-9]+\.[0-9]+' || true)"
declare installerImage="https://channels.nixos.org/nixos-$configRelease/latest-nixos-graphical-x86_64-linux.iso"

if ! releaseNumber "$runningRelease" > /dev/null
then
    die "Could not read the NixOS release this system runs (nixos-version)."
elif [ "$(releaseNumber "$runningRelease")" -gt "$(releaseNumber "$configRelease")" ]
then
    # A virtual machine installed from a 26.11 image and taken back to 26.05 this
    # way no longer started (docs/dev/status.md): refuse unless the person confirms
    echo "⛔ This system runs NixOS $runningRelease, which is newer than the release this"
    echo "   configuration is built on ($configRelease). Installing would take the machine back"
    echo "   to an older release, and a test machine installed that way no longer started."
    echo "   Reinstall from a NixOS $configRelease installer image, then run this script again:"
    echo "   $installerImage"
    echo "   (see docs/user/install.md)."
    declare confirmOlder=""
    read -r -p "Continue anyway, at the risk of a machine that does not start? (y/N): " confirmOlder
    [[ "$confirmOlder" =~ ^[Yy]$ ]] || die "Stopped: nothing was changed. Use a NixOS $configRelease installer image."
elif [ "$(releaseNumber "$runningRelease")" -lt "$(releaseNumber "$configRelease")" ]
then
    echo "ℹ️  This system runs NixOS $runningRelease and the configuration is built on $configRelease:"
    echo "   installing also upgrades it to $configRelease. An installer image of release $configRelease"
    echo "   avoids that: $installerImage"
    echo ""
fi

# --- Questions ---------------------------------------------------------------

declare defaultUser="${SUDO_USER:-}"
declare inputUser=""
read -r -p "👤 Primary username [$defaultUser]: " inputUser
declare targetUser="${inputUser:-$defaultUser}"
[[ "$targetUser" =~ ^[a-z_][a-z0-9_-]*$ ]] || die "Invalid username '$targetUser': use lowercase letters, digits, '-' and '_'."

declare inputFullName=""
read -r -p "📛 Full name [$targetUser]: " inputFullName
declare fullName="${inputFullName:-$targetUser}"
# The name is written inside a Nix string: refuse what could break out of it
case "$fullName" in
    *\"* | *\\* | *\$* | *\`*) die "The full name cannot contain \", \\, \$ or backticks." ;;
esac

declare -a layouts
mapfile -t layouts < <(find users/layouts -maxdepth 1 -name '*.nix' -printf '%f\n' | sed 's/\.nix$//' | sort)
declare inputLayout=""
# Only the starting point: the account can still edit the list before installing
echo "🎨 The layout is the list of features and applications your account starts with."
echo "   You can remove items before the first install, and add or remove them later."
read -r -p "   Layout (${layouts[*]}) [all-Feature]: " inputLayout
declare layout="${inputLayout:-all-Feature}"
printf '%s\n' "${layouts[@]}" | grep -qx -- "$layout" || die "Unknown layout '$layout'."

# The machine name is also the directory name under hosts/ and the host name
declare defaultHost="${targetUser//_/-}-pc"
declare inputHost=""
read -r -p "🖥️  Machine name [$defaultHost]: " inputHost
declare host="${inputHost:-$defaultHost}"
[[ "$host" =~ ^[a-z]([a-z0-9-]*[a-z0-9])?$ ]] || die "Invalid machine name '$host': lowercase letters, digits and '-', starting with a letter."
[ ! -e "hosts/$host" ] || die "hosts/$host already exists: pick another machine name."

# --- What the NixOS installer decided for this machine ------------------------

declare stateVersion=""
declare bootLines=""
if [ -f "$ORIGINAL/configuration.nix" ]
then
    stateVersion="$(grep -oE 'system\.stateVersion = "[^"]+"' "$ORIGINAL/configuration.nix" | grep -oE '"[^"]+"' | tr -d '"' | head -n 1 || true)"
    # Single-line, uncommented boot.loader settings are copied as they are
    bootLines="$(grep -E '^[[:space:]]*boot\.loader\.[^#]*;' "$ORIGINAL/configuration.nix" || true)"
    echo "✅ Read from $ORIGINAL/configuration.nix: release '$stateVersion' and these boot loader settings:"
    echo "$bootLines"
fi

if [ -z "$stateVersion" ]
then
    stateVersion="$runningRelease"
    echo "ℹ️  No installer configuration to read the first-install release from: using the current release ($stateVersion)."
fi

# nixpkgs knows nothing about the defaults of a later release, so a newer value
# would describe data no module of this configuration can handle: after an
# installer of a newer release, record the configuration's instead
releaseNumber "$stateVersion" > /dev/null || die "Could not understand the first-install release '$stateVersion'."
if [ "$(releaseNumber "$stateVersion")" -gt "$(releaseNumber "$configRelease")" ]
then
    echo "⚠️  The first-install release read ($stateVersion) is newer than the configuration's"
    echo "   ($configRelease): recording $configRelease instead."
    stateVersion="$configRelease"
fi

if [ -z "$bootLines" ]
then
    [ -d /sys/firmware/efi ] || die "Could not read the boot loader settings and this machine does not boot in UEFI mode. Put the installer's configuration back as $ORIGINAL (see docs/user/install.md) and run this script again."
    bootLines='  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;'
    echo "ℹ️  Boot loader settings not found: using systemd-boot (UEFI)."
fi

# --- Time zone, locale and keyboard of the running system -----------------------

# The installer already asked for these: keep them instead of imposing others.
# Anything unset is left out, so that NixOS applies its own default.
clean() {
    case "$1" in
        "n/a" | "(unset)") echo "" ;;
        *) echo "$1" ;;
    esac
}

declare timeZone=""
timeZone="$(timedatectl show --property=Timezone --value 2> /dev/null || true)"
declare localeStatus=""
localeStatus="$(localectl status 2> /dev/null || true)"
declare localeSettings=""
localeSettings="$(grep -oE '(LANG|LC_[A-Z_]+)=[^[:space:]]+' <<< "$localeStatus" || true)"
declare lang=""
lang="$(sed -n 's/^LANG=//p' <<< "$localeSettings" | head -n 1)"
declare extraLocales=""
extraLocales="$(grep '^LC_' <<< "$localeSettings" | sed 's/^\(LC_[A-Z_]*\)=\(.*\)$/    \1 = "\2";/' || true)"
declare consoleKeymap=""
consoleKeymap="$(clean "$(sed -n 's/^[[:space:]]*VC Keymap:[[:space:]]*//p' <<< "$localeStatus" | head -n 1)")"
declare xkbLayout=""
xkbLayout="$(clean "$(sed -n 's/^[[:space:]]*X11 Layout:[[:space:]]*//p' <<< "$localeStatus" | head -n 1)")"
declare xkbVariant=""
xkbVariant="$(clean "$(sed -n 's/^[[:space:]]*X11 Variant:[[:space:]]*//p' <<< "$localeStatus" | head -n 1)")"

declare localeLines=""
[ -z "$timeZone" ] || localeLines+="  time.timeZone = \"$timeZone\";"$'\n'
[ -z "$lang" ] || localeLines+="  i18n.defaultLocale = \"$lang\";"$'\n'
if [ -n "$extraLocales" ]
then
    localeLines+="  i18n.extraLocaleSettings = {"$'\n'"$extraLocales"$'\n'"  };"$'\n'
fi
[ -z "$consoleKeymap" ] || localeLines+="  console.keyMap = \"$consoleKeymap\";"$'\n'
if [ -n "$xkbLayout" ]
then
    localeLines+="  services.xserver.xkb = { layout = \"$xkbLayout\"; variant = \"$xkbVariant\"; };"$'\n'
fi
echo "✅ Time zone, locale and keyboard read from the running system:"
printf '%s' "$localeLines"
echo ""

# --- Warnings -------------------------------------------------------------------

# Accounts that the new configuration does not declare are normally removed
if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "$targetUser" ]
then
    echo "⚠️  You are logged in as '$SUDO_USER', which the new configuration does not declare:"
    echo "   NixOS normally removes such accounts (their files in /home stay)."
    echo "   Use '$SUDO_USER' as primary username to keep it."
    declare confirm=""
    read -r -p "Continue anyway? (y/N): " confirm
    [[ "$confirm" =~ ^[Yy]$ ]] || die "Aborted."
fi

# --- Generate hosts/<machine>/ ------------------------------------------------

declare staging=""
staging="$(mktemp -d "$REPO/hosts/.new.XXXXXX")"
# Never leave a half-written directory behind: the flake would list it as a machine
trap 'rm -rf "$staging"' EXIT

# nixos-generate-config records every file system mounted right now (it only
# skips /proc, /dev, /sys and /run). A running Docker container left its overlay
# mount in a laptop's file: absent at the next boot, it sent the machine to
# emergency mode. Container storage and overlay mounts are therefore left out,
# and named, so that a wanted one can be put back by hand.
declare removedMounts=""
removedMounts="$(nixos-generate-config --show-hardware-config | awk '
    function temporary(mountPoint, fsType) {
        return fsType == "overlay" || mountPoint ~ /^\/var\/lib\/(docker|containers)(\/|$)/
    }
    !inBlock && /^  fileSystems\."[^"]*" =$/ {
        inBlock = 1; block = $0 "\n"; fsType = ""
        mountPoint = $0; sub(/^  fileSystems\."/, "", mountPoint); sub(/" =$/, "", mountPoint)
        next
    }
    inBlock {
        block = block $0 "\n"
        if (match($0, /fsType = "[^"]*"/)) fsType = substr($0, RSTART + 10, RLENGTH - 11)
        if ($0 == "    };") {
            inBlock = 0
            if (temporary(mountPoint, fsType)) { print mountPoint > "/dev/stderr"; skipBlank = 1 }
            else printf "%s", block
        }
        next
    }
    skipBlank && $0 == "" { skipBlank = 0; next }
    { skipBlank = 0; print }
    # A block in a shape this does not know is kept as it came
    END { if (inBlock) printf "%s", block }
' 2>&1 > "$staging/hardware-configuration.nix")"
if [ -n "$removedMounts" ]
then
    echo "⚠️  Left out of hardware-configuration.nix (container or overlay mounts, which"
    echo "   would not exist at the next boot):"
    sed 's/^/   /' <<< "$removedMounts"
fi
# Without "/" the filter or nixos-generate-config's format went wrong: stop
# with a message rather than through set -e, or worse, an unbootable file
grep -qE '^  fileSystems\."/" =$' "$staging/hardware-configuration.nix" || die "No root file system (/) in the generated hardware-configuration.nix: nothing was installed."
echo "✅ File systems mounted at boot:"
grep -oE '^  fileSystems\."[^"]*"' "$staging/hardware-configuration.nix" | sed 's/^  fileSystems\."\(.*\)"$/   \1/'
declare confirmMounts=""
read -r -p "   Are these only file systems that are there at every boot? (Y/n): " confirmMounts
[[ ! "$confirmMounts" =~ ^[Nn] ]] || die "Stopped: nothing was changed. Unmount what is not always there (a USB disk under /mnt, for instance), then run this script again."

cat > "$staging/users.nix" <<EOF
{
  my.users = {
    $targetUser = { fullName = "$fullName"; isAdmin = true; layout = "$layout"; };
  };
}
EOF

cat > "$staging/default.nix" <<EOF
# Generated by install.sh. Anything specific to this machine lives here; what
# every machine shares is in configuration.nix and modules/.
{ ... }:

{
  imports = [
    ./hardware-configuration.nix
    ./users.nix
  ];

  # Boot loader, as chosen by the NixOS installer for this machine
$bootLines

  # Time zone, locale and keyboard, as chosen in the NixOS installer
$localeLines
  # Release this machine was first installed with: never change it
  system.stateVersion = "$stateVersion";
}
EOF

# Everything written above comes from the running system: check it is valid Nix
for generated in "$staging"/*.nix
do
    nix-instantiate --parse "$generated" > /dev/null || die "$(basename "$generated") was generated with invalid Nix: nothing was installed."
done

chmod 755 "$staging"
mv "$staging" "hosts/$host"
echo "✅ Created hosts/$host"

# --- System account -----------------------------------------------------------

if id "$targetUser" &> /dev/null
then
    echo "✅ User '$targetUser' already exists on the system."
else
    useradd -m "$targetUser"
    echo "🔑 Set the password for $targetUser:"
    passwd "$targetUser"
fi

# --- Build for the next boot ----------------------------------------------------

# root runs git on a repository it may not own, and a flake only sees tracked files
git config --global --add safe.directory "$REPO"
git add "hosts/$host"
# Cloned with sudo, the repository belongs to root, and Nix then refuses it to
# everyone else ("repository path '/etc/nixos' is not owned by current user"):
# the administrator could not even build without sudo. Given to them before the
# build, so that a failed build leaves it in their hands too.
chown -R "$targetUser":users "$REPO"
echo "✅ $REPO now belongs to $targetUser."

# 'boot' and not 'switch': in testing, switching live restarted the desktop session
# of the person installing, left a black screen and killed the terminal running this
# script. The new system is simply the one that starts next.
echo "🔨 Building '$host' for the next boot (this can take a long time)."
echo "   If it fails, fix the cause and run: sudo nixos-rebuild boot --flake $REPO#$host"
nixos-rebuild boot --flake "$REPO#$host"

echo ""
echo "🎉 Installed. The new system starts at the next boot. Your personal environment"
echo "   is set up from your first terminal there: it shows where your list is"
echo "   (~/.config/home-manager/flake.nix), where you can delete what you do not want,"
echo "   and installs when you press Enter, or once you have edited it (e)"
echo "   (it downloads a lot: on the order of 4 GB with all-Feature). After the reboot, log in and"
echo "   open a terminal: nothing installs your environment before that."

declare answer=""
read -r -p "Reboot now? (y/N): " answer
if [[ "$answer" =~ ^[Yy]$ ]]
then
    systemctl reboot
fi
