# Integration experiments

These experiments run the workflows with disposable data.
Start from the research repository root.
See the [candidate guide](candidates/README.md) for the patches and native regression suites.

## DataLad worktrees and submodules

Use Pixi on Apple Silicon macOS.
The lockfile pins Git, DataLad, and git-annex.
The first command uses the locked Git release to reproduce the refusal to move and remove an annex worktree.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py
~~~

Build the candidate Git with `sh experiments/kenn-lifecycle/candidates/replay.sh git`.
Set `candidate_git` to the wrapper path printed by the script and use it for the lifecycle operations.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py --git "$candidate_git" --patched
~~~

The candidate run checks the .git symlink and hashes the annex payload after moving.
It checks that Git refuses to remove the worktree while it contains untracked or ignored files, and that clean removal preserves the shared payload and branch.
The populated submodule control uses a DataLad subdataset and verifies that both versions of Git refuse move and removal.
[Locked Git result](results/pixi-baseline.json), [candidate Git result](results/git-2.56.1-candidate.json)

## Forge release in Playwright

Install Node.js and tmux.
Build the Git candidate as above and set `candidate_git` to its printed wrapper path.

~~~sh
npm ci
npx --no-install playwright install chromium
KENN_PATCHED_GIT="$candidate_git" npx --no-install playwright test
~~~

The test verifies the Forge 0.11.0 release, runs it on loopback with a fresh database and isolated tmux socket, and uses the browser and workspace API to track the worktree record and a live tmux pane across a move.
The release keeps the old path, registers the new path as a second record, and stops the original pane when the stale record is unregistered.
[Playwright observation](results/forge-browser-move.json)

## Ghosthub release on macOS

The release comparison uses Apple Silicon macOS, Pixi, Go, the Xcode Command Line Tools, and 7-Zip with nested APFS support (`7zz` 26.06 was tested).
The probe verifies the release image and bundled kwt, prepares two isolated app copies, and runs the helper inventory comparisons against private fixtures.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/ghosthub_probe.py prepare
~~~

Set `run` to the printed run directory.
To inspect the sidebar, launch and quit each copy in turn.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/ghosthub_probe.py launch "$run" release
pixi run --locked python experiments/kenn-lifecycle/ghosthub_probe.py launch "$run" patched
~~~

In both copies, expand **Projects**, then the annex project **main** and the ordinary Git control **plain-main**.
The release shows **plain-linked** and omits the annex worktree **linked**.
Retrying the workspace inventory leaves it absent.
The copy with patched kwt shows **linked** and its **Remove Worktree** action.
This procedure checks the sidebar and action availability.
[Release observation](results/ghosthub-0.15.0-inventory.json)

The automated [Ghosthub contract tests](candidates/README.md#replay-the-candidate-tests) run against a direct git-annex fixture and the current candidate kwt.
