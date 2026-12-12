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
It verifies that Git refuses untracked files, removes ignored-only and clean checkouts, and preserves the shared payload and branch.
The populated submodule control uses a DataLad subdataset and verifies that patched Git moves the linked checkout and that both versions refuse ordinary removal.
[Stock Git result](results/pixi-baseline.json), [installed Git result](results/workstation-lifecycle.json), [removal comparison](results/git-removal-matrix.json)

The [personal deployment replay](candidates/README.md#personal-git-and-kwt-deployment) compares a normal move and removal on plain and annex checkouts and combines an annex dataset with a populated Git submodule.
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

The regular Ghosthub app and the shell’s `kwt` share a patched helper.
Ghosthub created and opened a private DataLad checkout using the dataset’s configured sibling path.
The annex file was immediately readable.
The app also opened a moved private DataLad checkout under `LC_ALL=C`.
The terminal pane started in the new directory.
Requesting removal while the terminal was open preserved the session and an ignored file.
On a separate clean fixture, the confirmation sheet showed the moved path and the sidebar dropped the row after confirmation.
The branch and the main checkout's annex payload survived.
The bundled helper also refused to remove a checkout containing a populated DataLad subdataset.
[Install and replay](ghosthub/README.md) · [Results](results/ghosthub-personal.json)

## Personal Forge build in Playwright

Build from the pinned Forge and kwt submodules with Go 1.27.4, Git, Make, npm, and the macOS compiler and SDK.
The build script checks out the selected Forge revision and its kwt dependency, builds both web frontends with the pinned Bun dependencies, and tests registration, project storage, managed workspaces and removal.

~~~sh
sh experiments/kenn-lifecycle/candidates/build-forge.sh
~~~

Use the printed binary path for `candidate_forge` and the candidate Git executable for `candidate_git`.
Install the Playwright prerequisites described above.
Run once with a fresh database and once with a disposable database created by Forge 0.11.0.

~~~sh
export KENN_PATCHED_FORGE="$candidate_forge" KENN_PATCHED_GIT="$candidate_git"
npx --no-install playwright test forge-move
KENN_FORGE_TEST_UPGRADE=1 npx --no-install playwright test forge-move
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

## Create a scientific workspace in Forge

Run the browser check on a disposable Mac profile.
It uses the workstation Git, git-annex, DataLad, tmux and Chromium.
Set `candidate_forge` to the binary printed by the build above.

~~~sh
python3 experiments/kenn-lifecycle/forge-create-local.py "$candidate_forge"
~~~

The browser selects a local project in **Workspaces → New workspace**, creates a branch and types a command into its terminal.
The working directory must be the new checkout on work-code.
The plain Git control and private DataLad parent both open with their saved bytes.
The dataset check also verifies the following behavior.

- The resident parent file opens before the user runs an annex command in the new checkout.
  The subdataset stays uninstalled until an explicit `datalad get -s origin child/payload.bin` retrieves its private source copy.
  [kwt creation patch](https://github.com/leej3/kwt/commit/2c76418706613e99730925bab12ef2bdbd00ec08)
- Ordinary **Delete** removes the Forge workspace, its Forge-created branch, its sessions and its clean installed children.
  The source project and its installed subdataset stay usable.
  A clean, unpushed commit on the workspace branch can lose its last branch reference.
  Save wanted workspace commits to another branch or remote before deleting.
  [Workspace removal overlay and tests](https://github.com/leej3/forge/commit/7d0b4b7b6197f8f5c5a64cf89c51aade9b0e9ef9)
- In plain and annex workspaces, ordinary **Delete** discards ignored files such as Forge’s own `AGENTS.override.md`, including ignored files in installed children.
  A genuinely untracked file blocks deletion even when `status.showUntrackedFiles=no`.
  An ignored nested repository that owns a separate checkout, unique child history, an unlogged annex object, or a key with no verified recovery copy also returns HTTP 409.
  The files and the running shell remain available.
  **Force Delete** explicitly discards workspace-local changes and content.
  Both actions refuse to remove a child Git directory that also supports a separate linked checkout.
  [Browser checks](forge-create.spec.mjs)
- An enrolled spoke accepts a local project with a GitHub origin that its hub does not track.
  The spoke still reports unrelated hub lookup errors.
  [Forge registration patch for untracked origins](https://github.com/leej3/forge/commit/8247a393dc0c9567e6aebc7d9daf7d6083cd4f4b)

The native provider test uses a synthetic issue, a loopback Git server and Forge's managed bare-clone path.
The checkout initially has the Git pointer.
When the Git remote advertises its git-annex metadata branch, Forge initializes the managed clone privately.
Its payload becomes readable after retrieval from a separate content source.
In a local project, an unlocked resident measurement opens as editable bytes and ordinary `git add` stages an annex pointer.
Opening an older marked workspace also materializes newly available bytes.
Background runtime polls leave the checkout alone.
The fix keeps the bare setting in the main clone’s own Git configuration.
Each linked checkout works as a working tree, including ones added later with plain Git.
Repeating the migration on an older managed clone preserved its existing checkout and unsaved file.
A different repository occupying a stale worktree path kept its own configuration.
[Provider fix and regression test](https://github.com/leej3/forge/commit/2be259a837ad2ae062df3d9c90b9254eecf7fc87)

To check the enrolled Mac service, set `KENN_FORGE_HOME` to its state directory and `KENN_FORGE_TEST_ORIGIN` to its configured public HTTPS origin, then run `npx --no-install playwright test forge-create`.
The test uses its own new projects on the live service.
[Browser check](forge-create.spec.mjs) · [Mac .10 browser, fleet and readiness results](results/forge-ordinary-removal.json) · [Historical .9 staging](results/forge-workspace-delete.json) · [Earlier .8 comparison](results/forge-fleet-workspaces.json)

The .10 browser replay clicked **Delete workspace** in the sidebar and confirmed it for both the private DataLad dataset and the ordinary Git control.
It checked clean, ignored-only and untracked checkouts with the same Git executable.
Moving either kind of registered checkout kept its original worktree ID and running tmux pane.
[Ordinary Delete patch](https://github.com/leej3/forge/commit/dbce48135c83dbd1dda4e88a333b90771e2ffcd6) · [Matched removal and move results](results/forge-ordinary-removal.json)

For a provider PR absent from an enrolled spoke’s database, the spoke reads its Kata links from the hub.
The synthetic fleet test exercised the default and host-qualified routes.
A local PR continues to use its own links; creating or deleting a link still goes through the owning node.
[Spoke Kata read patch](https://github.com/leej3/forge/commit/0455deb1ce28906f63f679d411d520378ed3bc97)

On macOS, Forge can recover an abandoned fetch lock even when the OS hides a long process name's command line.
It uses the kernel name prefix only when the prefix rules out Git.
The native checks also held a real ref lock during a second fetch and verified that it survived.
[Darwin fetch-lock patch and regressions](https://github.com/leej3/forge/commit/5a7adf18921d6543d41a97d3defb8f579e3c0f42)

### How Forge verifies a child can be recovered

Forge compares child commits and reflogs with live refs on independently configured Git remotes.
A local source can confirm an older commit directly.
With HTTP(S) or SSH the child must already know an advertised tip that contains that commit.
The replay exercises local sources and loopback HTTP.
An unavailable remote provides no evidence, and the name `origin` has no special role.

The Git history and annex bytes may live on different siblings.
Forge asks git-annex to verify the resident keys in batches and checks physical local backing paths before deletion.
This release accepts ordinary local, HTTP(S) and SSH Git remotes, plus verified, enabled, unencrypted, unchunked directory special remotes.
It also compares the child’s physical object storage with the keys in annex metadata.
A missing copy, unrecognized special-remote type, offline-only backup or leftover deinitialized module repository keeps ordinary Delete from proceeding.
The whole request has a two-minute deadline.
[git-annex key inventory](https://git-annex.branchable.com/git-annex-findkeys/) · [git-annex remote presence check](https://git-annex.branchable.com/git-annex-checkpresentkey/)

Enabling a new special remote can create a child `git-annex` commit that changes `remote.log`.
The test preserves that commit on the history source before deleting the child and verifies that the key exists only on the directory sibling.
Forge does not certify a new remote during deletion.
The fixture verifies its own disposable directory explicitly with git-annex.
