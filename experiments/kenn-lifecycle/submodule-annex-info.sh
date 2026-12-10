#!/bin/sh
# Exercise git-annex's current-directory discovery in a linked worktree's child.
set -eu
root=$(pwd -P)
mkdir -p "$root/results/local"
run=$(mktemp -d "$root/results/local/submodule-annex-info.XXXXXX")
export HOME="$run/home" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
export GIT_AUTHOR_NAME=Fixture GIT_COMMITTER_NAME=Fixture
export GIT_AUTHOR_EMAIL=fixture@example.invalid GIT_COMMITTER_EMAIL=fixture@example.invalid
mkdir "$HOME"
git init -q "$run/source"
git -C "$run/source" -c commit.gpgsign=false commit -qm "fixture: record initial child" --allow-empty
git init -q "$run/main"
git -C "$run/main" -c protocol.file.allow=always submodule add -q "$run/source" child
git -C "$run/main" -c commit.gpgsign=false commit -qm "fixture: record child revision"
git -C "$run/main" worktree add -q -b task "$run/linked"
git -C "$run/linked" -c protocol.file.allow=always submodule update --init --quiet
cd "$run/linked/child"
git config --local annex.private true
git annex init fixture >"$run/init.log"
git annex info --json >"$run/info.json"
python3 - "$run/info.json" <<'PY'
import json, sys
with open(sys.argv[1]) as report:
    result = json.load(report)
assert result["success"] and result["command"] == "info", result.get("error-messages")
print("git annex info succeeded inside the populated child of a linked checkout")
PY
git annex version --raw
printf '\n'
