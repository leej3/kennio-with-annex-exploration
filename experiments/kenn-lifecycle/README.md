# Integration experiments

These experiments run the workflows with disposable data.
Start from the research repository root.
See the [candidate guide](candidates/README.md) for the patches and native regression suites.
For document imports and reviews, see [Docbank and RoboRev with a private annex and a populated subdataset](documents-and-reviews.md).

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

The [personal deployment replay](candidates/README.md#personal-git-and-kwt-deployment) also checks interrupted moves and combines an annex dataset with a populated Git submodule.
To open the saved state of such a superproject at a second path, run the following from its current checkout.
Choose an unused path and a new branch name.

~~~sh
git worktree add -b <new-branch> <new-path> HEAD
git -C <new-path> submodule update --init --recursive
~~~

The child checkout in the fixture uses plain Git.
The new workspace gets the submodule revisions recorded by the superproject.
Local edits, ignored files and the original workspace's sessions stay at the source.
The fixture supplies a local submodule URL for its synthetic child.
A real project needs a reachable source for each recorded commit.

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

## Personal Ghosthub on macOS

The side-by-side Ghosthub Annex app opened a moved private DataLad checkout under `LC_ALL=C`.
The terminal pane started in the new directory.
Requesting removal while the terminal was open preserved the session and an ignored file.
On a separate clean fixture, the confirmation sheet showed the moved path and the sidebar dropped the row after confirmation.
The branch and the main checkout's annex payload survived.
The bundled helper also refused to remove a checkout containing a populated DataLad subdataset.
[Install and replay](ghosthub/README.md) · [Results](results/ghosthub-personal.json)

## Personal Forge build in Playwright

Build from the pinned Forge and kwt submodules with Go 1.27.4, Git, Make, npm, and the macOS compiler and SDK.
The build script applies the [Forge registration fix](candidates/forge-registration.patch) and the [kwt removal fix](candidates/kwt-annex-removal-preflight.patch), builds both web frontends with the pinned Bun dependencies, and runs the workspace API and project database tests.

~~~sh
sh experiments/kenn-lifecycle/candidates/build-forge.sh
~~~

Use the printed binary path for `candidate_forge` and the candidate Git executable for `candidate_git`.
Install the Playwright prerequisites described above.
Run once with a fresh database and once with a disposable database created by Forge 0.11.0.

~~~sh
export KENN_PATCHED_FORGE="$candidate_forge" KENN_PATCHED_GIT="$candidate_git"
npx --no-install playwright test
KENN_FORGE_TEST_UPGRADE=1 npx --no-install playwright test
~~~

The first run opens a session on a worktree that Forge discovered when the project was added.
The second starts a tmux command in Forge 0.11.0 and checks that its pane and process survive the switch to the candidate.
The candidate refuses runtime access to the unverified legacy row until the owner confirms its ID.
The test confirms the ID, launches a second session, and checks that the release pane stays alive throughout.
Both runs move a private DataLad annex worktree, register its new path, reload the browser, and check the record ID, runtime session, tmux pane and process ID, and annex payload.
The upgrade test covers one local linked checkout.
Fleet enrollment and remote hub compatibility require separate verification.

For day-to-day moves, start the session from the linked checkout, move it with the candidate Git, and register the destination with the same local Forge project.
Send `POST /api/v1/projects/{project_id}/worktrees` with the branch and the absolute path, for example `{"branch":"analysis","path":"/path/to/moved-checkout"}`.
Use the returned worktree ID to open its runtime.
A linked checkout from Forge 0.11.0 can already own a running session even though the release never recorded an identity marker.
The first request for that runtime returns HTTP 409 until the owner confirms the checkout.
First verify that the existing pane belongs to this checkout, using evidence such as the device and inode of the pane process's working directory and the corresponding directory in the checkout.
Matching a branch name or an old path alone leaves the association ambiguous.
Confirm the linked checkout at its recorded location before moving it.
Once verified, include `"confirm_legacy_worktree_id":"<original worktree ID>"` with the same branch and absolute path in the registration request.
The candidate records the marker and resumes runtime access under the original ID.
The running process stays in place.
For any other conflict, leave both registrations intact and inspect their sessions and settings before changing either record.

The [fresh database observation](results/forge-personal-browser.json) and [release database observation](results/forge-personal-upgrade.json) were saved from Playwright's `observation.json` attachment for each run.
