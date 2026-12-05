#!/usr/bin/env bash
# Moves an account's flake from the older format, which imported a whole layout
# as one module, to the current one, which lists each feature and application
# on its own line (see users/render.nix). Only the layout line is replaced:
# everything else in the file, personal inputs and additions included, is kept
# as it is, because a program cannot tell which of them the account still wants.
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

# The repository this script lives in: the code the account's daily-driver input reads
declare repo=""
repo="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"

# The line the older template wrote, alone on its line
declare -r pattern='^[[:space:]]*"\$\{daily-driver\}/users/layouts/([A-Za-z0-9_-]+)\.nix"[[:space:]]*$'
declare count=""
count="$(grep -cE "$pattern" "$flake" || true)"
case "$count" in
    0)
        grep -qF '/users/features/base.nix' "$flake" \
            && die "$flake already lists its features: nothing to do."
        die "$flake has no line \"\${daily-driver}/users/layouts/<name>.nix\": change it by hand." ;;
    1) ;;
    *) die "$flake has $count layout lines; expected one. Change it by hand." ;;
esac

declare lineNumber=""
lineNumber="$(grep -nE "$pattern" "$flake" | cut -d: -f1)"
declare layout=""
layout="$(sed -n "${lineNumber}p" "$flake" | sed -E "s|$pattern|\\1|")"
[ -f "$repo/users/layouts/$layout.nix" ] || die "Layout '$layout' no longer exists in $repo/users/layouts."

declare work=""
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# The same lines a new account gets from this layout today. The paths go
# through the environment rather than into the expression, so that a folder
# name with spaces or quotes cannot break or change it.
MIGRATE_REPO="$repo" MIGRATE_LAYOUT="$layout" nix eval --raw --impure --expr '
    let repo = /. + builtins.getEnv "MIGRATE_REPO";
    in (import (repo + "/users/render.nix")).modulesBlock
         (import (repo + "/users/layouts/${builtins.getEnv "MIGRATE_LAYOUT"}.nix"))
' > "$work/block" || die "Could not read layout '$layout' from $repo: nothing was written."

awk -v target="$lineNumber" -v blockFile="$work/block" '
    NR == target {
        while ((getline line < blockFile) > 0) print line
        next
    }
    { print }
' "$flake" > "$work/flake.nix"

nix-instantiate --parse "$work/flake.nix" > /dev/null \
    || die "The result would not be valid Nix: nothing was written."

# Never replace an older backup: it may be the only copy of an earlier state.
# Checked before showing the change, so that the refusal is not lost under it.
[ "$apply" = false ] || [ ! -e "$flake.bak" ] || die "$flake.bak already exists: move it away first. Nothing was written."

echo "Layout '$layout' in $flake becomes one line per feature and application:"
echo ""
diff -u --label "$flake" --label "$flake (new)" "$flake" "$work/flake.nix" || true
echo ""

if [ "$apply" = false ]
then
    echo "Nothing was written. Run again with --apply to keep $flake.bak and write the new file."
    exit 0
fi

cp -p "$flake" "$flake.bak"
# Written into the existing file rather than moved over it, so that its mode,
# its owner and a symbolic link in its place are kept
cat "$work/flake.nix" > "$flake"
echo "✅ Written. The previous file is $flake.bak."
echo "   Then, in $flakeDir: nix flake update daily-driver, and home-manager build --flake . to check."
