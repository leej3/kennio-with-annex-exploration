#!/bin/sh
set -eu

root=$(pwd -P)
here="$root/experiments/kenn-lifecycle/candidates"
if [ ! -f "$here/replay.sh" ]; then
    echo "Run from the research repository root." >&2
    exit 2
fi
case "${1:-}" in
    git|git-subdataset-move|kwt|forge|forge-annex|ghosthub|personal-lifecycle) target=$1 ;;
    *) echo "Usage: sh replay.sh git|git-subdataset-move|kwt|forge|forge-annex|ghosthub|personal-lifecycle" >&2; exit 2 ;;
esac
if [ "$(uname -s)" = Darwin ] && [ -n "${DEVELOPER_DIR:-}" ]; then
    SDKROOT=$(/usr/bin/xcrun --sdk macosx --show-sdk-path)
    export SDKROOT
fi
mkdir -p results/local
run=$(mktemp -d "$root/results/local/candidate.XXXXXX")
printf 'Replay directory: %s\n' "$run"

source_at() {
    name=$1
    component="components/$name"
    revision=${2:-$(git -C "$root" ls-tree HEAD "$component" | awk '$1 == "160000" {print $3}')}
    origin="$root/$component"
    if ! git -C "$origin" cat-file -e "$revision^{commit}" 2>/dev/null; then
        origin=$(git -C "$root" config -f .gitmodules --get "submodule.$name.url")
    fi
    git init -q "$run/$name"
    git -C "$run/$name" fetch --depth=1 --no-tags "$origin" "$revision"
    git -C "$run/$name" checkout -q --detach FETCH_HEAD
}

prepare_git() {
    if [ "$target" = git-subdataset-move ]; then
        source_at git bb90f18d64328bb29f218c869058fd07b3ab9009
        git -C "$run/git" apply "$here/git-subdataset-worktree-move.patch"
    else
        source_at git
    fi
    make -C "$run/git" -j "${JOBS:-4}" all NO_RUST=YesPlease NO_GETTEXT=YesPlease
    printf 'Candidate Git wrapper: %s\n' "$run/git/bin-wrappers/git"
}

annex_executable() {
    (cd "$root" && pixi run --locked sh -c 'command -v git-annex')
}

case "$target" in
    git|git-subdataset-move|personal-lifecycle)
        prepare_git
        (
            cd "$run/git/t"
            ./t2403-worktree-move.sh
            ./t2405-worktree-submodule.sh
            ./t2406-worktree-repair.sh
        )
        if [ "$target" = git-subdataset-move ]; then
            pixi run --locked python experiments/kenn-lifecycle/subdataset-move.py \
                --git "$run/git/bin-wrappers/git" --output "$run"
            exit
        fi
        pixi run --locked python experiments/kenn-lifecycle/git-removal-matrix.py \
            --candidate "$run/git/bin-wrappers/git"
        if [ "$target" = personal-lifecycle ]; then
            source_at kwt
            annex=$(annex_executable)
            (
                cd "$run/kwt"
                PATH="$run/git/bin-wrappers:${annex%/*}:$PATH"
                export PATH
                go test ./worktree ./internal/git ./internal/lifecycle
                go build -o "$run/kwt-candidate" ./cmd/kwt
            )
            pixi run --locked python experiments/kenn-lifecycle/scientific-workflows.py \
                --git "$run/git/bin-wrappers/git" --kwt "$run/kwt-candidate"
            pixi run --locked python experiments/kenn-lifecycle/reproduce.py \
                --git "$run/git/bin-wrappers/git" --patched
        fi
        ;;
    kwt)
        source_at kwt
        cd "$run/kwt"
        (cd tools/testbootstrap && go test ./...)
        go test ./worktree ./internal/git ./internal/lifecycle
        ;;
    forge|forge-annex)
        source_at forge
        source_at kwt
        cd "$run/forge"
        cp go.mod replay.mod
        cp go.sum replay.sum
        go mod edit -modfile=replay.mod -replace="go.kenn.io/kwt=$run/kwt"
        if [ "$target" = forge ]; then
            go test -mod=mod -modfile=replay.mod -count=1 -run '^TestRegisterMovedProjectWorktreeKeepsSessions$' ./internal/server/workspaceapi
            go test -mod=mod -modfile=replay.mod ./internal/db/projecttest
        else
            annex=$(annex_executable)
            prepare_git
            # Only this replay uses the private-annex variant of the registration test.
            fixture=78a2a7968a7453d225cb542bdd197c5169c60244
            git fetch --quiet --depth=2 "$(git -C "$root/components/forge" remote get-url origin)" "$fixture"
            test "$(git rev-parse "$fixture^")" = "$(git rev-parse HEAD)"
            git checkout --quiet --detach "$fixture"
            PATH="$run/git/bin-wrappers:${annex%/*}:$PATH" \
                go test -mod=mod -modfile=replay.mod -count=1 \
                -run '^TestRegisterMovedProjectWorktreeKeepsSessions$' ./internal/server/workspaceapi
        fi
        ;;
    ghosthub)
        : "${DEVELOPER_DIR:?Set DEVELOPER_DIR to Xcode 26.0.1 Contents/Developer}"
        : "${LIBGHOSTTY_ZIG:?Set LIBGHOSTTY_ZIG to the Zig 0.17.0 executable}"
        annex=$(annex_executable)
        source_at kwt "$(cat "$root/experiments/kenn-lifecycle/ghosthub/kwt.revision")"
        (cd "$run/kwt" && go build -o "$run/kwt-candidate" ./cmd/kwt)
        source_at ghosthub
        cd "$run/ghosthub"
        GHOSTHUB_TEST_GIT_ANNEX="$annex" make test-kwt-contract \
            KWT_BINARY_PATH="$run/kwt-candidate" LIBGHOSTTY_ZIG="$LIBGHOSTTY_ZIG"
        ;;
esac
