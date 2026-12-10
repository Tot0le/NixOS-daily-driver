#!/usr/bin/env bash
# Brings an account's flake up to the current format of the template, one
# change at a time, each skipped when the flake already has it:
#   1. a whole layout imported as one module becomes one line per feature and
#      application (see users/render.nix);
#   2. the input that reads this repository, `daily-driver` with
#      `path:/etc/nixos`, becomes `etc-nixos` with the template's git+file: URL,
#      so that the account's lock records a commit instead of a hash of the whole
#      directory, and every reference to it is renamed.
# Only those lines change: everything else in the file, personal inputs and
# additions included, is kept as it is, because a program cannot tell which of
# them the account still wants.
#
# Run it as the account itself, without sudo:
#   /etc/nixos/tools/migrate-home-flake.sh            shows what would change
#   /etc/nixos/tools/migrate-home-flake.sh --apply    keeps flake.nix.bak, then writes
# An optional last argument names another flake folder (default: ~/.config/home-manager).

set -euo pipefail

die() {
    echo "❌ $*" >&2
    exit 1
}

declare apply=false
declare flakeDir=""
# Strict arguments: a misplaced --apply must not quietly become a dry run
for argument in "$@"
do
    case "$argument" in
        --apply) apply=true ;;
        -*) die "Unknown option '$argument'. Usage: $0 [--apply] [flake folder]" ;;
        *)
            [ -z "$flakeDir" ] || die "One flake folder at most. Usage: $0 [--apply] [flake folder]"
            flakeDir="$argument" ;;
    esac
done
flakeDir="${flakeDir:-$HOME/.config/home-manager}"
declare flake="$flakeDir/flake.nix"

# The flake belongs to the account: written by root, it would no longer be editable
[ "$EUID" -ne 0 ] || die "Run this as the account whose flake it is, without sudo."
[ -f "$flake" ] || die "No $flake."
[ -r "$flake" ] || die "$flake cannot be read."
# Checked before anything is written, so that a refusal never leaves a .bak behind
[ -w "$flake" ] || die "$flake cannot be written."

# The repository this script lives in: the code the account's flake reads
declare repo=""
repo="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"

declare work=""
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Each step reads $work/current and, when it changes something, writes it back
# and says what it did; the original file is only replaced at the very end.
cp "$flake" "$work/current"
declare -a done=()

# Matches the name as a whole Nix identifier only: a letter, digit, `_`, `'` or
# `-` on either side means another name (the URL `NixOS-daily-driver`, for one).
declare -r edge="[^A-Za-z0-9_'-]"
hasName() {
    grep -qE "(^|$edge)$1($edge|\$)" "$work/current"
}
# Read before step 1, whose new lines already use the new name
declare hadNewName=false
! hasName etc-nixos || hadNewName=true

# --- Step 1: one line per feature and application ---------------------------

# The line the older template wrote, alone on its line
declare -r layoutPattern='^[[:space:]]*"\$\{daily-driver\}/users/layouts/([A-Za-z0-9_-]+)\.nix"[[:space:]]*$'
declare count=""
count="$(grep -cE "$layoutPattern" "$work/current" || true)"
case "$count" in
    0)
        grep -qF '/users/features/base.nix' "$work/current" \
            || die "$flake has neither a line \"\${daily-driver}/users/layouts/<name>.nix\" nor a line for base.nix: change it by hand." ;;
    1)
        declare lineNumber=""
        lineNumber="$(grep -nE "$layoutPattern" "$work/current" | cut -d: -f1)"
        declare layout=""
        layout="$(sed -n "${lineNumber}p" "$work/current" | sed -E "s|$layoutPattern|\\1|")"
        [ -f "$repo/users/layouts/$layout.nix" ] || die "Layout '$layout' no longer exists in $repo/users/layouts."

        # The same lines a new account gets from this layout today. The paths go
        # through the environment rather than into the expression, so that a
        # folder name with spaces or quotes cannot break or change it.
        MIGRATE_REPO="$repo" MIGRATE_LAYOUT="$layout" nix eval --raw --impure --expr '
            let repo = /. + builtins.getEnv "MIGRATE_REPO";
            in (import (repo + "/users/render.nix")).modulesBlock
                 (import (repo + "/users/layouts/${builtins.getEnv "MIGRATE_LAYOUT"}.nix"))
        ' > "$work/block" || die "Could not read layout '$layout' from $repo: nothing was written."
        # The block names the input by its new name; step 2 renames the input
        # itself, and refuses the whole run if it cannot.
        awk -v target="$lineNumber" -v blockFile="$work/block" '
            NR == target {
                while ((getline line < blockFile) > 0) print line
                next
            }
            { print }
        ' "$work/current" > "$work/next"
        mv "$work/next" "$work/current"
        done+=("layout '$layout' becomes one line per feature and application") ;;
    *) die "$flake has $count layout lines; expected one. Change it by hand." ;;
esac

# --- Step 2: the input that reads this repository ---------------------------

# The URL comes from the template, so that a migrated flake and a new one agree
declare newUrl=""
newUrl="$(grep -oE '"git\+file://[^"]*"' "$repo/users/templates/home-flake.nix" | head -n 1 | tr -d '"')"
[ -n "$newUrl" ] || die "No git+file: URL in $repo/users/templates/home-flake.nix: nothing was written."

if hasName daily-driver
then
    [ "$hadNewName" = false ] || die "$flake already uses the name 'etc-nixos' and still has 'daily-driver': change it by hand."
    declare -r urlPattern='^([[:space:]]*url[[:space:]]*=[[:space:]]*)"path:/etc/nixos"([[:space:]]*;[[:space:]]*)$'
    count="$(grep -cE "$urlPattern" "$work/current" || true)"
    [ "$count" -eq 1 ] || die "$flake has $count lines 'url = \"path:/etc/nixos\";'; expected one. Change it by hand."

    # The two comment lines the template wrote above the input, if still there:
    # they describe the old behaviour (a snapshot of the whole checkout).
    awk -v url="$newUrl" -v pattern="$urlPattern" '
        /^[[:space:]]*# Shared (layouts and )?features: the local checkout, i\.e\. the code the[[:space:]]*$/ { if (held != "") print held; held = $0; next }
        held != "" {
            if ($0 ~ /^[[:space:]]*# administrator maintains\. Refresh with: nix flake update daily-driver[[:space:]]*$/) {
                indent = held; sub(/#.*/, "", indent)
                print indent "# Shared features: this repository at its last commit on the"
                print indent "# branch checked out in /etc/nixos; uncommitted changes are not"
                print indent "# seen. Take newer commits with: nix flake update etc-nixos"
                held = ""; next
            }
            print held; held = ""
        }
        $0 ~ pattern { match($0, /"path:\/etc\/nixos"/); print substr($0, 1, RSTART - 1) "\"" url "\"" substr($0, RSTART + RLENGTH); next }
        { print }
        END { if (held != "") print held }
    ' "$work/current" > "$work/next"
    # Every use of the name: the input, the argument of `outputs`, `${...}`
    # references, comments. Repeated because two names side by side share the
    # character between them.
    sed -E ":again; s/(^|$edge)daily-driver($edge|\$)/\\1etc-nixos\\2/; t again" "$work/next" > "$work/current"
    hasName daily-driver && die "Could not rename every 'daily-driver' in $flake: nothing was written."
    done+=("the input 'daily-driver' (path:/etc/nixos) becomes 'etc-nixos' ($newUrl)")
elif ! hasName etc-nixos
then
    die "$flake has neither a 'daily-driver' nor an 'etc-nixos' input: change it by hand."
fi

# --- Write -------------------------------------------------------------------

if [ "${#done[@]}" -eq 0 ]
then
    echo "$flake is already in the current format: nothing to do."
    exit 0
fi

nix-instantiate --parse "$work/current" > /dev/null \
    || die "The result would not be valid Nix: nothing was written."

# Never replace an older backup: it may be the only copy of an earlier state.
# Checked before showing the change, so that the refusal is not lost under it.
[ "$apply" = false ] || [ ! -e "$flake.bak" ] || die "$flake.bak already exists: move it away first. Nothing was written."

echo "In $flake:"
printf '  - %s\n' "${done[@]}"
echo ""
diff -u --label "$flake" --label "$flake (new)" "$flake" "$work/current" || true
echo ""

if [ "$apply" = false ]
then
    echo "Nothing was written. Run again with --apply to keep $flake.bak and write the new file."
    exit 0
fi

cp -p "$flake" "$flake.bak"
# Written into the existing file rather than moved over it, so that its mode,
# its owner and a symbolic link in its place are kept
cat "$work/current" > "$flake"
echo "✅ Written. The previous file is $flake.bak."
echo "   Then, in $flakeDir: nix flake update etc-nixos, and home-manager build --flake . to check."
