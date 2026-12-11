#!/bin/sh
# Build the pinned, patched Git for the Mac workstation.
set -eu
repo=$(pwd -P)
patches="$repo/experiments/kenn-lifecycle/candidates"
revision=$(git rev-parse HEAD:components/git)
prefix="$HOME/.local/opt/kenn/compat"
mkdir -p "$repo/results/local"
build=$(mktemp -d "$repo/results/local/git-install.XXXXXX")
git -C components/git archive -o "$build/source.tar" "$revision"
tar -xf "$build/source.tar" -C "$build"
for change in git-worktree-symlink-backlink.patch git-worktree-untracked-2354.patch; do
    (cd "$build" && patch -p1 < "$patches/$change")
done
make -C "$build" -j "${JOBS:-4}" prefix="$prefix" NO_RUST=YesPlease \
    NO_GETTEXT=YesPlease NO_TCLTK=YesPlease install
python3 deployment/annex-runtime-macos.py
sh deployment/workstation-git.sh "$build"
"$prefix/bin/git" --version
"$prefix/bin/git" --exec-path
