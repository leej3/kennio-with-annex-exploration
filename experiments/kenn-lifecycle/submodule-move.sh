#!/bin/sh
# Compare Git's supported move with a directory rename in a disposable fixture.
set -eu
root=$(pwd -P)
mkdir -p "$root/results/local"
run=$(mktemp -d "$root/results/local/submodule-move.XXXXXX")
export HOME="$run/home" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=Fixture GIT_COMMITTER_NAME=Fixture
export GIT_AUTHOR_EMAIL=fixture@example.invalid GIT_COMMITTER_EMAIL=fixture@example.invalid
mkdir "$HOME" "$run/deeper"
cd "$run"
git init -q source
printf 'saved\n' >source/measurement
git -C source add measurement
git -C source commit -qm 'fixture: save child'
git init -q main
git -C main -c protocol.file.allow=always submodule add -q "$run/source" child
git -C main commit -qm 'fixture: record child'
git -C main worktree add -qb task "$run/task"
git -C task -c protocol.file.allow=always submodule update --init --quiet
printf 'edited\n' >task/child/measurement
if git -C main worktree move "$run/task" "$run/deeper/task" >move.log 2>&1; then
    echo 'Git accepted the move. Review this result against the recorded version.' >&2
    exit 1
fi
cat move.log
test "$(git -C task/child status --porcelain)" = ' M measurement'
mv task deeper/task
git -C main worktree repair "$run/deeper/task"
test "$(git -C deeper/task rev-parse --show-toplevel)" = "$run/deeper/task"
if git -C deeper/task/child status --porcelain >child-status.log 2>&1; then
    echo 'Git recognized the child after repairing the parent. Review this result.' >&2
    exit 1
fi
cat child-status.log
mv deeper/task task
git -C main worktree repair "$run/task"
test "$(git -C task/child status --porcelain)" = ' M measurement'
test "$(cat task/child/measurement)" = edited
git --version
printf 'Child edit verified at its original path in %s\n' "$run"
