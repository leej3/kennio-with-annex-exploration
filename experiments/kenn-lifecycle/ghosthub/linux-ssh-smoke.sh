#!/bin/sh
# Run from macOS with a trusted SSH alias for a disposable Linux amd64 fixture.
set -eu
host=${1:?Usage: linux-ssh-smoke.sh SSH_ALIAS [Ghosthub.app]}
case "$host" in -*|*[!A-Za-z0-9_.-]*) echo "Use the name of an existing SSH host alias." >&2; exit 2;; esac
app=${2:-/Applications/Ghosthub.app}
helper="$app/Contents/Resources/KwtRemote/linux-amd64/kwt"
revision=$(/usr/libexec/PlistBuddy -c 'Print :GhosthubRemoteKwtSourceRevision' "$app/Contents/Info.plist")
digest=$(shasum -a 256 "$helper" | cut -d' ' -f1)
case "$revision$digest" in *[!0123456789abcdef]*) exit 2;; esac
test "${#revision}" -eq 40 && test "${#digest}" -eq 64

remote() {
    ssh -T -o BatchMode=yes -o StrictHostKeyChecking=yes "$host" "$@"
}

# Keep the copy and all Git/kwt state under one new private remote directory.
# Expand these variables on the SSH host.
# shellcheck disable=SC2016
name=$(remote 'set -eu
    test "$(uname -sm)" = "Linux x86_64"
    umask 077
    base="$HOME/.local/state/kenn-build-transfer"
    mkdir -p "$base"
    stage=$(mktemp -d "$base/ghosthub-linux.XXXXXXXX")
    mkdir "$stage/home" "$stage/tmp"
    cat > "$stage/kwt"
    chmod 700 "$stage/kwt"
    basename "$stage"' < "$helper")
case "$name" in ghosthub-linux.????????) ;; *) exit 2;; esac
case "$name" in *[!A-Za-z0-9.-]*) exit 2;; esac
remote "cd \"\$HOME/.local/state/kenn-build-transfer/$name\" && exec env -i HOME=\"\$PWD/home\" TMPDIR=\"\$PWD/tmp\" PATH=/usr/bin:/bin LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null /bin/sh -s -- '$revision' '$digest'" <<'REMOTE'
set -eu
umask 077
revision=$1 digest=$2 stage=$PWD
# kwt may start its fixture-local daemon on demand.
trap '"$stage/kwt" daemon stop >/dev/null 2>&1 || :' EXIT
printf '%s  kwt\n' "$digest" | sha256sum --check --status
version=$("$stage/kwt" version)
printf '%s\n' "$version" | grep -Fx "kwt version $revision" >/dev/null
printf '%s\n' "$version" | grep -Fx '  os/arch: linux/amd64' >/dev/null
printf 'Remote helper tree %s, SHA-256 %s, %s\n' "$revision" "$digest" "$(git --version)"
git init -qb main repo
cd repo
git config user.name Fixture
git config user.email fixture@example.invalid
git config core.hooksPath /dev/null
printf 'Synthetic portable payload.\n' > payload.txt
printf '/ignored.bin\n' > .gitignore
git add -- payload.txt .gitignore
git commit -qm 'Record disposable payload'
main_head=$(git rev-parse HEAD)
payload_sha=$(sha256sum payload.txt)
"$stage/kwt" projects add "$PWD" --json >/dev/null
blocked=0
for state in clean ignored untracked; do
    worktree="$stage/$state"
    "$stage/kwt" add -b "$state" "$worktree" --no-launch >/dev/null
    case "$state" in
        ignored) printf 'scratch\n' > "$worktree/ignored.bin";;
        untracked) printf 'scratch\n' > "$worktree/untracked.bin";;
    esac
    "$stage/kwt" changes --json "$worktree" > "$stage/$state-changes.json"
    python3 - "$state" "$stage/$state-changes.json" <<'PYTHON'
import json, sys
changes = json.load(open(sys.argv[2]))["changes"]
expected = int(sys.argv[1] == "untracked")
assert changes["summary"]["untracked"] == expected, changes
assert changes["state"] == ("modified" if expected else "clean"), changes
PYTHON
    output="$stage/$state-remove.log"
    if "$stage/kwt" remove "$worktree" > "$output" 2>&1; then
        test "$state" != untracked
        test ! -e "$worktree"
        if git worktree list --porcelain | grep -Fx "worktree $worktree" >/dev/null; then exit 1; fi
        printf 'kwt removed the %s checkout.\n' "$state"
    else
        # Print only the category. The raw log with process IDs stays remote.
        if grep -Fq 'working directories could not be inspected' "$output" ||
           grep -Fq 'working directory could not be inspected' "$output"; then
            blocked=1
            printf 'kwt retained the %s checkout: another process cwd was unreadable.\n' "$state"
        elif [ "$state" = untracked ] && grep -Ei 'modified or untracked|dirty' "$output" >/dev/null; then
            echo 'kwt refused the untracked file.'
        else
            echo "Unexpected kwt failure. Inspect the $state removal log in the remote fixture." >&2
            exit 1
        fi
        git worktree list --porcelain | grep -Fx "worktree $worktree" >/dev/null
        test "$(cat "$worktree/payload.txt")" = 'Synthetic portable payload.'
        if [ "$state" != clean ]; then test "$(cat "$worktree/$state.bin")" = scratch; fi
    fi
    # Independent stock Git control uses a separate branch and checkout.
    control="$stage/git-$state"
    git worktree add -q -b "git-$state" "$control" main
    if [ "$state" != clean ]; then printf 'scratch\n' > "$control/$state.bin"; fi
    if git worktree remove "$control" > "$stage/git-$state.log" 2>&1; then
        test "$state" != untracked
        test ! -e "$control"
    else
        test "$state" = untracked
        test "$(cat "$control/untracked.bin")" = scratch
        grep -Fq 'modified or untracked' "$stage/git-$state.log"
    fi
    test "$(git rev-parse "refs/heads/git-$state")" = "$main_head"
    test "$(git rev-parse "refs/heads/$state")" = "$main_head"
done
test "$(sha256sum payload.txt)" = "$payload_sha"
test "$(git status --porcelain)" = ""
echo 'Stock Git removed clean and ignored-only checkouts and refused untracked files.'
echo 'All six branch tips and the primary payload survived.'
if [ "$blocked" = 1 ]; then exit 77; fi
REMOTE
