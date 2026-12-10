#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
    echo "Usage: sh compare-kwt.sh OUTPUT_PARENT" >&2
    exit 2
fi

script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$1"
output=$(CDPATH='' cd -- "$1" && pwd)
run=$(mktemp -d "$output/kwt-comparison.XXXXXX")
archive="$run/kwt.tar.gz"
commit=e07326dd14cbb5d4310b295bd1829a053868742c
checksum=ec5cb9377e68f1cc3165ffb5408348313f5dec5abb0d131fd7bd002d29a6a9e9

curl --fail --silent --show-error --location \
    "https://codeload.github.com/kenn-io/kwt/tar.gz/$commit" --output "$archive"
printf '%s  %s\n' "$checksum" "$archive" | shasum -a 256 -c -
mkdir "$run/src" "$run/home" "$run/tmp"
tar -xzf "$archive" --strip-components=1 -C "$run/src"

cd "$run/src"
export HOME="$run/home" TMPDIR="$run/tmp"
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null
export GOCACHE="${GOCACHE:-$output/go-cache}" GOMODCACHE="${GOMODCACHE:-$output/go-modcache}"
export LC_ALL=C
git apply "$script_dir/patches/kwt-v0.11.0-directory-symlink.regression-test.patch"
if go test -count=1 ./worktree -run '^TestIdentityRequiresDirectorySymlinkToMatchBacklink$' > "$run/baseline.log" 2>&1; then
    echo "Unpatched kwt unexpectedly passed the regression test" >&2
    exit 1
fi
if ! grep -F 'worktree belongs to a different repository' "$run/baseline.log"; then
    cat "$run/baseline.log" >&2
    exit 1
fi
git apply "$script_dir/patches/kwt-v0.11.0-directory-symlink.prototype.patch"
if ! go test -count=1 ./worktree > "$run/patched.log" 2>&1; then
    cat "$run/patched.log" >&2
    exit 1
fi
cat "$run/patched.log"
printf 'kwt %s comparison passed. Logs: %s\n' "$commit" "$run"
