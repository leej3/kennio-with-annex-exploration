# Review and replay the candidates

Each submodule points to an actual candidate commit.
Each candidate is on the `annex-worktree-compatibility` branch of its project's fork.
The upstream base identifies the exact changes under review.

| Submodule | Upstream base | Candidate changes |
| --- | --- | --- |
| [Git fork at the deployment pin](https://github.com/leej3/git/tree/953464a6905060ccca3d5c4dc7b3f43f3a11dcd8) | [03b41523](https://github.com/git/git/tree/03b41523c576f26ad34085378717a0c1b287470f) (2.56.1) | [Accept a verified directory symlink on removal](https://github.com/leej3/git/commit/90a34ebd2c1e1550db72f7fbe5b37ed700eb3997) and [preserve it on move](https://github.com/leej3/git/commit/953464a6905060ccca3d5c4dc7b3f43f3a11dcd8). The deployment also applies the two Git patches described below. |
| [kwt fork](https://github.com/leej3/kwt/tree/annex-worktree-compatibility) | [fb10b155](https://github.com/kenn-io/kwt/tree/fb10b1556ccdfbba8da4e51b71eabab1a734fd20) | [Validate the worktree's directory symlink and backlink](https://github.com/leej3/kwt/commit/cc178d9a1517127648829f81f8e4639b91130bb6). |
| [Forge fork](https://github.com/leej3/forge/tree/annex-worktree-compatibility) | [81d62533](https://github.com/kenn-io/forge/tree/81d62533e831950e0f2fd824a74daf3811eb9e5e) | [Retain the record and stored session when the same checkout is registered at its new path](https://github.com/leej3/forge/commit/4d6ec428f848d809a5ec3555bed40e5f2d1d89ab). |
| [Ghosthub fork](https://github.com/leej3/ghosthub/tree/annex-worktree-compatibility) | [606097a9](https://github.com/kenn-io/ghosthub/tree/606097a9b45e4db08d1081239c0cb90ff17a1022) | [Add the private git-annex fixture to the Swift inventory contract suite](https://github.com/leej3/ghosthub/commit/a617f5eb7a8630ea96da79cd17bba6a3a25ea89e). |

To inspect or export the commits, deepen the submodule enough to include its upstream base.
For example, from the research repository root:

~~~sh
git -C components/kwt fetch --deepen=1 origin annex-worktree-compatibility
git -C components/kwt log --oneline fb10b1556ccdfbba8da4e51b71eabab1a734fd20..HEAD
git -C components/kwt format-patch --stdout fb10b1556ccdfbba8da4e51b71eabab1a734fd20..HEAD
~~~

The Git pin contains two fork commits.
The fork branch also has a later experiment that changes ignored-file removal.
Use the pinned commit as the revision when exporting the Git series.

For a removal-only review, check out the first commit (`90a34eb`) in a disposable source copy, apply `git-worktree-symlink-backlink.patch`, build Git, and run `./t2403-worktree-move.sh` from the source tree’s `t` directory.
All 36 tests passed in this configuration.
In a fresh private DataLad fixture, this build removed a clean annex checkout and retained its payload and branch.
An ordinary move still returned Git’s original directory-symlink error.
The move commit (`953464a`) applies afterward.
The deployment also applies the independent upstream untracked-file patch.
The candidate commits retain their upstream parents.
For an upstream pull request, the head is the candidate branch in the component fork and the base is in the upstream project.

## Replay the candidate tests

Run from the research repository root.
If needed, run `git submodule update --init` first.
The [replay script](replay.sh) builds the commits pinned by the current research revision in disposable directories.

Use Apple Silicon macOS with Git, Make, a macOS compiler and SDK, and Go with toolchain downloads enabled.
The Go modules require 1.27.4.
The Git and annex fixtures also use Pixi.
The current osx-arm64 lock selects git-annex 10.20261208 and requires macOS 15 or later.
The September wheel used in the earlier comparisons remains reproducible at [the previous deployment revision](https://github.com/leej3/kennio-with-annex-exploration/tree/ad798f993d2e0af72d5bd8391620d666b6f524b6).
Run `sh experiments/kenn-lifecycle/submodule-annex-info.sh` to check cwd discovery inside the installed child of a linked worktree.
This exercises the [git-annex upstream fix](https://git-annex.branchable.com/news/version_10.20261113/).

~~~sh
sh experiments/kenn-lifecycle/candidates/replay.sh git
sh experiments/kenn-lifecycle/candidates/replay.sh kwt
sh experiments/kenn-lifecycle/candidates/replay.sh forge
sh experiments/kenn-lifecycle/candidates/replay.sh forge-annex
~~~

After the Git run, set `run` to the printed replay directory and exercise that same binary with the DataLad fixture and populated submodule control.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py \
  --git "$run/git/bin-wrappers/git" --patched
~~~

The Forge replay runs the relocation regression and project database suite.
Run `go test ./internal/server/workspaceapi` in the prepared Forge source to run the wider package suite.
The fourth run applies a [research-only test variation](forge-annex-fixture.patch) to Forge's workspace API regression and uses candidate Git and kwt.
It checks the stored session association after moving a real private annex worktree.

Ghosthub additionally needs tmux, uv, full Xcode 26.0.1 with its matching Metal Toolchain, and Zig 0.17.0.
Set `DEVELOPER_DIR` to the installed app's `Contents/Developer` directory and `LIBGHOSTTY_ZIG` to the absolute path of the Zig executable in the current shell.
[Pinned Ghosthub setup instructions](https://github.com/kenn-io/ghosthub/blob/606097a9b45e4db08d1081239c0cb90ff17a1022/docs/quickstart.md)

~~~sh
sh experiments/kenn-lifecycle/candidates/replay.sh ghosthub
~~~

The script prints a new directory under ignored `results/local/` for each run and leaves source and builds there for inspection.
Upstream test suites also use disposable temporary directories for short socket paths.
The tests create local Git repositories and private annex fixtures.
They need no live projects, provider credentials, or data hub.

## Recorded observations

| Check | Before the candidate | With the candidate |
| --- | --- | --- |
| Git move and removal | Stock 2.56.1 rejects the annex `.git` directory symlink. In a plain checkout it discards ignored files and can also discard untracked files when `status.showUntrackedFiles=no`. | The installed Git moved a private annex checkout and removed an ignored-only checkout. Both plain and annex worktrees refused genuinely untracked files with either status setting. Native tests passed for move/removal (38), submodules (10 plus one known upstream breakage), and standard repair (26). [Comparison](../results/git-removal-matrix.json) · [DataLad result](../results/workstation-lifecycle.json) |
| kwt ownership | The added test failed with a worktree repository mismatch. The helper shipped with Ghosthub also omitted the annex worktree. | The kwt test bootstrap, worktree, Git, and lifecycle packages passed. The same private annex was visible through the candidate helper. |
| Forge re-registration | The native test found a newly allocated ID after the move. | The relocation regression and project database suite passed. An earlier run passed the full workspace API suite. One repeat under concurrent compilation failed the tmux hook-enrichment test, which passed when rerun by itself. The direct git-annex variation preserved the record ID and stored session association with candidate Git and kwt. |
| Ghosthub contract | The new native test failed using the helper shipped with Ghosthub 0.15.0. Inventory returned status 1 and no worktrees. This matches the [released app's sidebar](../README.md#ghosthub-release-on-macos). | All 19 contract tests passed with candidate kwt, Xcode 26.0.1, and Zig 0.17.0 on macOS 27.0.1 arm64. The new annex test asserted the linked branch, resolved path, and session name. |

To reproduce the failure on the upstream base, export the candidate diff as shown above.
In a checkout of the upstream base, apply only the test from that diff using `git apply --include=worktree/inventory_test.go` for kwt or `git apply --include=internal/server/workspaceapi/projects_worktree_test.go` for Forge.
Run `go test ./worktree -run '^TestIdentityRequiresDirectorySymlinkToMatchBacklink$'` or `go test ./internal/server/workspaceapi -run '^TestRegisterMovedProjectWorktreeKeepsSessions$'` in the corresponding source tree.
For each Git patch, apply its `t/t2403-worktree-move.sh` hunk over the preceding patches and run that suite before applying the implementation hunk.
For Ghosthub, keep the compiled candidate Swift tests and rerun just `PinnedKwtContractTests/annexProjectInventory` with `swift test --skip-build --filter`.
Set `GHOSTHUB_RUN_PINNED_KWT_CONTRACT_TESTS=1`, point `GHOSTHUB_TEST_GIT_ANNEX` to the Pixi executable, and point `GHOSTHUB_KWT_CONTRACT_BINARY` to the verified release helper from the [release probe](../README.md#ghosthub-release-on-macos).

## Personal Git and kwt deployment

The deployment applies the Git and kwt patches below to the pinned fork commits.
The replay builds both components, runs their regression tests, and checks worktree creation, editing, movement and removal.
Run it from the research repository root with tmux available.

~~~sh
sh experiments/kenn-lifecycle/candidates/replay.sh personal-lifecycle
~~~

- Git accepts a linked checkout’s `.git` directory symlink for removal and move when it resolves to that checkout’s registered administration directory and the `gitdir` backlink names the checkout’s `.git` entry.
  The move commit preserves the symlink when the checkout changes depth.
  The comparison also verifies the shared object’s contents and file and directory permissions.
  [Backlink check and regression](git-worktree-symlink-backlink.patch) · [Plain Git and private annex comparison](../git-removal-matrix.py)
- Iliass Ayaou’s independent patch makes ordinary removal check for untracked files even when `status.showUntrackedFiles=no`.
  Git still discards ignored-only files.
  The patch applies to both plain and annex checkouts.
  On December 10, 2026 the proposal was open.
  The implementations in official Git `maint` (03b41523), `master` (effcdde3) and `next` (237ac43c) still used the configured status display.
  [Upstream proposal and author](https://github.com/gitgitgadget/git/pull/2354) · [Exact deployed patch](git-worktree-untracked-2354.patch)
- Interrupted annex moves need a separate recovery design.
  The experimental repair patch scans registrations, handles two interruption points and replaces the backlink atomically.
  It changes four files (+183/−16 lines, including tests).
  It is kept here for independent review.
  The installed Git supports an ordinary move and ships the standard Git repair implementation.
  [Deferred repair patch](git-annex-worktree-repair.patch)
- When kwt checks out a saved branch in an initialized annex, it prepares the shared local object store for that worktree.
  Before the patch, `kwt add` succeeded and `kwt changes` reported a clean checkout, but opening a resident file failed.
  The regression reads both locked and unlocked payloads before any annex command, then uses plain `git add` to stage an edited file. kwt configures the installed git-annex process filter for this checkout and verifies that an unrelated filter and checkout hooks stay disabled.
  [kwt creation patch and native regression](kwt-annex-create.patch)
- When kwt removes a checkout with a managed session, it checks for local work before stopping the session.
  Ignored-only files follow normal Git removal.
  An ordinary untracked edit or retained submodule repository can cause Git to refuse cleanup.
  The preflight catches those conditions while the session is still running.
  The global project list also needs Git’s own distinction between a main repository and a linked checkout, including when the latter uses a `.git` symlink.
  [kwt patch and tests](kwt-annex-removal-preflight.patch)
- Git still refuses an in-place worktree move or ordinary removal when submodules are populated.
  For a new workspace, start a new branch at the saved superproject commit and initialize its submodules there.
  The fixture verifies the saved child commit and its file contents, reads the shared annex payload from both linked checkouts, and checks that an unsaved child file stays at the source.
  Each checkout has its own branch and worktree registration.
  [Fixture and commands](../reproduce.py), [installed Git result](../results/workstation-lifecycle.json)

### Working on a dataset

Open the parent dataset as a Kenn project.
On an existing branch, `kwt add <branch> <path>` checks out the recorded parent commit.
Locally stored locked and unlocked annex files are immediately readable on saved branches and new branches.
Subdatasets stay uninstalled until requested.
From the new checkout, `datalad get -s origin child/payload.bin` installs the recorded child and retrieves the file when its private origin has the bytes.
An independent clone starts without the annex content; linked checkouts share their repository's local object store.
If a named origin also lacks the key, DataLad 1.8 can report “already present” even though opening the file fails.
Use `git annex contentlocation "$(git annex lookupkey file)"` in the owning dataset to check local availability.

After editing an unlocked annex file, use `git add -- file` and `git commit` as usual.
The required process filter writes the revised bytes to the annex and stages their key in Git.
For changes spanning a parent dataset and children, `datalad save -r -m "Save measurements"` records the edited data and child revisions.
Opening an isolated checkout created by an earlier build enables the same filter and materializes resident files.
If another checkout fetches a missing unlocked file later, reopening this workspace makes those bytes available here too.
The replay checks that previously staged and unstaged edits survive an upgrade.
A fresh provider clone with a git-annex metadata branch initializes a private annex at workspace creation.
Its missing data can be retrieved from an explicitly selected source.
[How the git-annex process filter works](https://git-annex.branchable.com/git-annex-filter-process/)

The replay compares an ordinary Git superproject and a private DataLad dataset with an annexed child.
It checks the terminal's working directory, branch reuse and removal refusals, edits made in both parent and child, the saved child commit, and content retrieval from an independent local clone.
The earlier worktree stays available throughout.
[Comparative probe](../scientific-workflows.py) · [Observed results](../results/scientific-workflows.json)

The personal Forge includes these additional changes that maintainers can review separately.

- Normal Delete accepts ignored output in ordinary and scientific workspaces while retaining checks for unsaved child work and repositories that own other checkouts.
  [Removal patch](forge-ordinary-removal.patch)
- When macOS hides a process’s command line, the kernel can still identify some processes as unrelated to Git.
  Forge can then recover a stale fetch lock while retaining locks that a live Git writer may hold.
  [macOS lock patch](forge-darwin-fetch-locks.patch)
- A spoke reads provider task links from the hub that served the PR or issue record.
  The regression exercises both read routes and preserves the existing write behavior.
  [Kata link patch](forge-spoke-pr-kata-links.patch)
- A signed-out reader who opens a Kata link to the Forge hub can sign in at the destination and continue to the requested PR or file.
  [Browser sign-in patch](forge-browser-signin.patch)

## Open cases for reviewers

- **Forge registration and sessions.** The pinned Forge submodule still reproduces the [old-path adoption bug](forge-source-path-reuse.reproduction.patch).
  The [personal Forge overlay](forge-registration.patch) records which linked checkouts have a Git identity marker.
  It checks that marker during registration, runtime access and on-disk removal.
  A replacement at the same path receives a conflict until the owner moves or unregisters the original record.
  Registering the moved checkout can reclaim a destination row created by discovery if nobody assigned it settings, issues or sessions.
  Accessing a linked checkout with an unmarked release session requires the owner to verify the checkout and confirm its original worktree ID during registration.
  The session stays alive during confirmation.
  The [personal browser replay](../README.md#personal-forge-build-in-playwright) checks the running pane after re-registration and browser reload.
- **Ghosthub UI and lifecycle.** The [personal application replay](../README.md#personal-ghosthub-on-macos) moves a private DataLad checkout with the installed Git, then opens or removes it through the installed application's sidebar.
  The [native overlay](../ghosthub/native-session-removal.patch) tests the session-aware local removal command and its preflight.
  A person drives the native confirmation sheets on replay.
  The [SSH replay](../ghosthub/ssh-removal.py) stages a bundled helper and exercises its removal commands against disposable fixtures.
