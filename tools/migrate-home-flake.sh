#!/usr/bin/env bash
# Brings an account's flake up to the current format of the template, one
# change at a time, each skipped when the flake already has it:
#   1. a whole layout imported as one module becomes one line per feature and
#      application (see users/render.nix);
#   2. the input that reads this repository, `daily-driver` with
#      `path:/etc/nixos`, becomes `etc-nixos` with the template's git+file: URL,
#      so that the account's lock records a commit instead of a hash of the whole
#      directory, and every reference to it is renamed;
#   3. the definitions of nixpkgs, home-manager, serpantinum and etc-nixos
#      become the template's lines, so that the account takes its versions from
#      /etc/nixos/flake.lock (etc-nixos read as a flake, three follows).
# Only those lines change: everything else in the file, personal inputs and
# additions included, is kept as it is, because a program cannot tell which of
# them the account still wants.
#
# Run it as the account itself, without sudo:
#   /etc/nixos/tools/migrate-home-flake.sh [flake folder]
# (default folder: ~/.config/home-manager). It shows the change and the versions
# it leads to, then writes only if the answer to its question is y, after
# copying flake.nix and flake.lock to dated backups.

set -euo pipefail

die() {
    echo "❌ $*" >&2
    exit 1
}

declare flakeDir=""
for argument in "$@"
do
    case "$argument" in
        # Its former way to write: refused rather than ignored, so that nobody
        # believes it wrote without being asked
        --apply) die "--apply no longer exists: the script shows the change and asks before writing. Usage: $0 [flake folder]" ;;
        -*) die "Unknown option '$argument'. Usage: $0 [flake folder]" ;;
        *)
            [ -z "$flakeDir" ] || die "One flake folder at most. Usage: $0 [flake folder]"
            flakeDir="$argument" ;;
    esac
done
flakeDir="${flakeDir:-$HOME/.config/home-manager}"
declare flake="$flakeDir/flake.nix"

# The flake belongs to the account: written by root, it would no longer be editable
[ "$EUID" -ne 0 ] || die "Run this as the account whose flake it is, without sudo."
[ -f "$flake" ] || die "No $flake."
[ -r "$flake" ] || die "$flake cannot be read."
# Checked before anything is written, so that a refusal never leaves a backup behind
[ -w "$flake" ] || die "$flake cannot be written."
[ -w "$flakeDir" ] || die "$flakeDir cannot be written: the backups could not be made."
declare lock="$flakeDir/flake.lock"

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

# --- Step 3: the versions come from /etc/nixos -------------------------------

# The four inputs the template defines, as Nix reads them: a comparison of
# meaning rather than of text, so that any way of writing them is recognised
declare -r managed='[ "nixpkgs" "home-manager" "serpantinum" "etc-nixos" ]'
inputsJson() {
    MIGRATE_FILE="$1" nix eval --json --impure --expr '
        (import (/. + builtins.getEnv "MIGRATE_FILE")).inputs or { }
    '
}
# true when the four inputs already have the template's meaning
inputsAreCurrent() {
    MIGRATE_FILE="$1" MIGRATE_TEMPLATE="$repo/users/templates/home-flake.nix" nix eval --impure --expr '
        let
          get = file: (import (/. + builtins.getEnv file)).inputs or { };
          mine = get "MIGRATE_FILE";
          template = get "MIGRATE_TEMPLATE";
        in builtins.all (name: (mine.${name} or null) == template.${name}) '"$managed"'
    '
}
# The account's other inputs, which step 3 must leave exactly as they were
otherInputs() {
    MIGRATE_FILE="$1" nix eval --json --impure --expr '
        removeAttrs ((import (/. + builtins.getEnv "MIGRATE_FILE")).inputs or { }) '"$managed"'
    '
}

# Evaluated on a copy whose references to the template's placeholders cannot
# matter: only `inputs` is read, and it holds none
declare current=""
current="$(inputsAreCurrent "$work/current")" || die "Could not read the inputs of $flake with nix eval: nothing was written."
[ "$(inputsAreCurrent "$repo/users/templates/home-flake.nix")" = true ] || die "The template's own inputs could not be read: nothing was written."

if [ "$current" != true ]
then
    # Every comment line any version of the template wrote: only those are
    # removed with the old definitions, a personal comment stays
    git -C "$repo" log --format= -p -- users/templates/home-flake.nix > "$work/history" \
        || die "Could not read the history of the template in $repo: nothing was written."
    grep -E '^[-+ ][[:space:]]*#' "$work/history" | sed -E 's/^[-+ ][[:space:]]*//; s/[[:space:]]+$//' | sort -u > "$work/known-comments"
    grep -E '^[[:space:]]*#' "$repo/users/templates/home-flake.nix" | sed -E 's/^[[:space:]]*//; s/[[:space:]]+$//' >> "$work/known-comments"

    # The template's inputs block, between `inputs = {` and its `};`
    awk '
        /^  inputs = \{[[:space:]]*$/ { inside = 1; next }
        inside && /^  \};[[:space:]]*$/ { exit }
        inside { print }
    ' "$repo/users/templates/home-flake.nix" > "$work/template-inputs"
    grep -q 'follows' "$work/template-inputs" || die "Could not read the inputs block of $repo/users/templates/home-flake.nix: nothing was written."

    otherInputs "$work/current" > "$work/others-before" || die "Could not read the inputs of $flake: nothing was written."

    # Inside the file's `inputs = { ... };`, each statement whose name is one of
    # the four is dropped, together with the comment lines right above it that
    # come from the template; the template's block takes the place of the first
    # one. Braces and `;` are counted outside strings and comments, so that a
    # definition written on several lines is dropped whole. A line the old
    # templates never wrote (another setting of these inputs, a personal comment
    # inside their block) stops the script rather than being lost.
    awk -v blockFile="$work/template-inputs" -v knownFile="$work/known-comments" '
        function fail(message) { print message > "/dev/stderr"; failed = 1; exit 1 }
        function trim(s) { sub(/^[[:space:]]+/, "", s); sub(/[[:space:]]+$/, "", s); return s }
        # Scans the code of one line: updates depth, returns the code without
        # its comment, and counts the `;` met at depth 1 of the inputs block
        function scan(line,    i, c, code, inString) {
            code = ""; inString = 0; semicolons = 0; afterSemicolon = 0
            for (i = 1; i <= length(line); i++) {
                c = substr(line, i, 1)
                if (inString) {
                    code = code c
                    if (c == "\\") { i++; code = code substr(line, i, 1); continue }
                    if (c == "\"") inString = 0
                    continue
                }
                if (c == "#") break
                if (c == "\"") inString = 1
                else if (c == "{") depth++
                else if (c == "}") depth--
                else if (c == ";" && depth == inputsDepth) { semicolons++; code = code c; continue }
                if (semicolons > 0 && c !~ /[[:space:]]/) afterSemicolon = 1
                code = code c
            }
            return trim(code)
        }
        function flushComments(    k) {
            for (k = 1; k <= pending; k++) print pendingLine[k]
            pending = 0
        }
        function dropComments(    k, comment) {
            for (k = 1; k <= pending; k++) {
                comment = trim(pendingLine[k])
                if (!(comment in known)) print pendingLine[k]
            }
            pending = 0
        }
        function allowed(code, name,    prefix) {
            if (code == "") return 1
            if (code == name " = {" || code == "};") return 1
            if (code ~ /^(url|flake|follows)[[:space:]]*=[[:space:]]*("[^"]*"|true|false)[[:space:]]*;$/) return 1
            if (name == "home-manager" && code ~ /^inputs\.nixpkgs\.follows[[:space:]]*=[[:space:]]*"nixpkgs"[[:space:]]*;$/) return 1
            prefix = name "."
            if (substr(code, 1, length(prefix)) == prefix) return allowed(substr(code, length(prefix) + 1), name)
            return 0
        }
        BEGIN {
            while ((getline l < knownFile) > 0) known[l] = 1
            depth = 0; state = "before"; pending = 0; inserted = 0
        }
        {
            line = $0
            if (state == "before") {
                startDepth = depth
                scan(line)
                print line
                if (startDepth == 1 && line ~ /^[[:space:]]*inputs[[:space:]]*=[[:space:]]*\{[[:space:]]*(#.*)?$/) {
                    state = "inputs"; inputsDepth = depth
                }
                next
            }
            if (state == "after") { print line; next }

            # Inside the inputs block
            if (inStatement == "") {
                t = trim(line)
                if (!otherOpen && t ~ /^#/) { pending++; pendingLine[pending] = line; next }
                if (!otherOpen && t == "") { flushComments(); print line; next }
                code = scan(line)
                if (depth < inputsDepth) {
                    # The `};` that closes the inputs block
                    flushComments(); print line; state = "after"; next
                }
                # Only a statement of the inputs block itself counts: inside
                # a personal input, `inputs.nixpkgs.follows` is its own business
                name = code; sub(/[.[:space:]=].*/, "", name)
                if (!otherOpen && (name == "nixpkgs" || name == "home-manager" || name == "serpantinum" || name == "etc-nixos")) {
                    dropComments()
                    if (!inserted) { while ((getline b < blockFile) > 0) print b; inserted = 1 }
                    if (semicolons > 1 || afterSemicolon) fail("a line defines \047" name "\047 together with something else: " t)
                    if (semicolons == 1 && depth == inputsDepth) {
                        if (!(code ~ /^[A-Za-z-]+(\.[A-Za-z]+)*[[:space:]]*=[[:space:]]*("[^"]*"|true|false)[[:space:]]*;$/)) fail("unexpected definition of \047" name "\047: " t)
                        if (!allowed(code, name)) fail("a setting of \047" name "\047 the template never had, which would be lost: " t)
                        next
                    }
                    inStatement = name
                    if (!allowed(code, name)) fail("a setting of \047" name "\047 the template never had, which would be lost: " t)
                    next
                }
                flushComments(); print line
                if (otherOpen) { if (depth == inputsDepth && semicolons >= 1) otherOpen = 0 }
                else if (depth > inputsDepth || semicolons == 0) otherOpen = 1
                next
            }

            # Inside a dropped statement written on several lines
            t = trim(line)
            code = scan(line)
            if (t ~ /^#/) {
                if (!(t in known)) fail("a comment inside the definition of \047" inStatement "\047 that the template never had, which would be lost: " t)
            } else if (!allowed(code, inStatement)) {
                fail("a setting of \047" inStatement "\047 the template never had, which would be lost: " t)
            }
            if (depth == inputsDepth && semicolons >= 1) {
                if (afterSemicolon || semicolons > 1) fail("the end of the definition of \047" inStatement "\047 shares its line with something else: " t)
                inStatement = ""
            }
        }
        END {
            if (failed) exit 1
            if (state == "before") { print "no line `inputs = {` at the top of the file" > "/dev/stderr"; exit 1 }
            if (state == "inputs") { print "the inputs block does not end" > "/dev/stderr"; exit 1 }
            if (!inserted) { print "none of nixpkgs, home-manager, serpantinum, etc-nixos is defined inside `inputs = { ... }`" > "/dev/stderr"; exit 1 }
        }
    ' "$work/current" > "$work/next" 2> "$work/step3-error" \
        || die "Step 3 cannot be done on $flake: $(cat "$work/step3-error"). Change it by hand (see docs/user/updating.md). Nothing was written."

    nix-instantiate --parse "$work/next" > /dev/null 2>&1 \
        || die "Step 3 would give invalid Nix in $flake: change it by hand. Nothing was written."
    [ "$(inputsAreCurrent "$work/next")" = true ] \
        || die "After step 3, the inputs of $flake still differ from the template's (one may be defined outside \`inputs = { ... }\`): change it by hand. Nothing was written."
    otherInputs "$work/next" > "$work/others-after" || die "Could not read the inputs after step 3: nothing was written."
    cmp -s "$work/others-before" "$work/others-after" \
        || die "Step 3 would change an input of the account's own in $flake: change it by hand. Nothing was written."
    mv "$work/next" "$work/current"

    # The package-search comment named the release the account was created
    # with; the template's wording no longer names one, since the release now
    # comes from /etc/nixos
    declare searchLine=""
    searchLine="$(MIGRATE_REPO="$repo" nix eval --raw --impure --expr '
        let repo = /. + builtins.getEnv "MIGRATE_REPO";
        in (import (repo + "/users/render.nix")).modulesBlock { features = [ ]; packages = [ ]; }
    ' | grep -F 'find names on' | head -n 1 || true)"
    if [ -n "$searchLine" ]
    then
        SEARCH_LINE="$searchLine" awk '
            /^[[:space:]]*# \(find names on https:\/\/search\.nixos\.org\/packages\?channel=[0-9.]+\)[[:space:]]*$/ {
                print ENVIRON["SEARCH_LINE"]; next
            }
            { print }
        ' "$work/current" > "$work/next"
        mv "$work/next" "$work/current"
    fi
    done+=("nixpkgs, home-manager and serpantinum follow the versions of /etc/nixos (etc-nixos read as a flake)")
fi

# --- Show -------------------------------------------------------------------

if [ "${#done[@]}" -eq 0 ]
then
    echo "$flake is already in the current format: nothing to do."
    exit 0
fi

nix-instantiate --parse "$work/current" > /dev/null \
    || die "The result would not be valid Nix: nothing was written."

echo "In $flake:"
printf '  - %s\n' "${done[@]}"
echo ""
diff -u --label "$flake" --label "$flake (new)" "$flake" "$work/current" || true
echo ""

# The versions the account would build, before and after: the same lock
# update the account will run, on copies, so that its real lock is untouched
# A revision or, failing that, the address, of the node a root input leads to
versionsOf() {
    MIGRATE_LOCK="$1" nix eval --raw --impure --expr '
        let
          lock = builtins.fromJSON (builtins.readFile (/. + builtins.getEnv "MIGRATE_LOCK"));
          nodes = lock.nodes;
          # A follows is a path of input names from the root node
          resolve = target: if builtins.isList target
            then builtins.foldl'"'"' (key: input: resolve nodes.${key}.inputs.${input}) lock.root target
            else target;
          describe = name:
            let
              target = nodes.${lock.root}.inputs.${name} or null;
              node = if target == null then null else nodes.${resolve target};
              locked = if node == null then { } else node.locked or { };
            in if node == null then "absent"
               else if locked ? rev then builtins.substring 0 12 locked.rev
               else locked.url or locked.path or "?";
        in builtins.concatStringsSep "\n"
             (map (name: "${name} ${describe name}") [ "nixpkgs" "home-manager" "serpantinum" ])
    '
}
if [ -f "$lock" ]
then
    mkdir "$work/preview"
    cp "$work/current" "$work/preview/flake.nix"
    cp "$lock" "$work/preview/flake.lock"
    if versionsOf "$lock" > "$work/versions-before" 2> /dev/null \
        && (cd "$work/preview" && nix flake update etc-nixos > "$work/preview.log" 2>&1) \
        && versionsOf "$work/preview/flake.lock" > "$work/versions-after" 2> /dev/null
    then
        echo "Versions, now and after 'nix flake update etc-nixos':"
        paste -d ' ' "$work/versions-before" "$work/versions-after" | while read -r name before _ after
        do
            if [ "$before" = "$after" ]
            then
                printf '  %-13s %s (unchanged)\n' "$name" "$before"
            else
                printf '  %-13s %s -> %s\n' "$name" "$before" "$after"
            fi
        done
    else
        echo "ℹ️  Could not work out the versions the new file leads to:"
        tail -n 3 "$work/preview.log" 2> /dev/null | sed 's/^/   /'
    fi
    echo ""
fi

# --- Write, once the person agrees -------------------------------------------

declare answer=""
if ! read -r -p "Write this to $flake? (y/N): " answer
then
    echo ""
    answer=""
fi
if [[ ! "$answer" =~ ^[Yy]$ ]]
then
    echo "Nothing was written."
    exit 0
fi

# Dated, so that an older backup, perhaps the only copy of an earlier state,
# is never replaced
declare stamp=""
stamp="$(date +%Y%m%d-%H%M%S)"
[ ! -e "$flake.bak-$stamp" ] && [ ! -e "$lock.bak-$stamp" ] || die "$flake.bak-$stamp already exists: run it again in a second. Nothing was written."
cp -p "$flake" "$flake.bak-$stamp"
# The lock is not changed here, but the update that follows changes it: its
# backup is the way back to exactly the current build
[ ! -f "$lock" ] || cp -p "$lock" "$lock.bak-$stamp"
# Written into the existing file rather than moved over it, so that its mode,
# its owner and a symbolic link in its place are kept
cat "$work/current" > "$flake"
echo "✅ Written. The previous files are $flake.bak-$stamp$([ ! -f "$lock" ] || echo " and $lock.bak-$stamp")."
echo "   Next, in $flakeDir:"
echo "     nix flake update etc-nixos"
echo "     home-manager build --flake . && nix store diff-closures ~/.local/state/nix/profiles/home-manager ./result"
echo "     home-manager switch --flake . && rm result"
echo "   To go back: copy the two backups over flake.nix and flake.lock."
