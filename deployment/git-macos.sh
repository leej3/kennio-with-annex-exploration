#!/bin/sh
# Build the pinned, patched Git for the Mac workstation.
set -eu
repo=$(pwd -P)
patch="$repo/experiments/kenn-lifecycle/candidates/git-annex-worktree-repair.patch"
revision=$(git rev-parse HEAD:components/git)
prefix="$HOME/.local/opt/kenn/compat"
mkdir -p "$repo/results/local"
build=$(mktemp -d "$repo/results/local/git-install.XXXXXX")
git -C components/git archive -o "$build/source.tar" "$revision"
tar -xf "$build/source.tar" -C "$build"
(cd "$build" && patch -p1 < "$patch")
make -C "$build" -j "${JOBS:-4}" prefix="$prefix" NO_RUST=YesPlease \
    NO_GETTEXT=YesPlease NO_TCLTK=YesPlease install
pixi install --locked
for cli in git-annex datalad; do
    target="$repo/.pixi/envs/default/bin/$cli"
    if [ ! -e "$prefix/bin/$cli" ] && [ ! -L "$prefix/bin/$cli" ]; then
        ln -s "$target" "$prefix/bin/$cli"
    fi
    test "$(readlink "$prefix/bin/$cli")" = "$target"
done
sh deployment/workstation-git.sh "$build"
"$prefix/bin/git" --version
"$prefix/bin/git" --exec-path
