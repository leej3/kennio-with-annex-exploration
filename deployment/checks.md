# Deployment checks

These checks ran on December 10, 2026.
Local and UI tests used disposable private repositories.
Service checks used the enrolled Mac spoke, the Debian hub, the central Kata task list, its Docbank vault and the Mac RoboRev daemon.

## Daily use on the installed fleet

| Entry point | What was checked |
| --- | --- |
| Forge hub and Mac spoke | Both enrolled Forge .10 hosts returned HTTP 200 for liveness and readiness. The hub handed the browser to **Mac work-code**, where the project picker showed **Kennio reproducibility**. The actual DANDI PR #3010 page displayed its Kata task on both hosts. [Fleet and file-read results](../experiments/kenn-lifecycle/results/forge-agent-annex-read.json) |
| Local Forge project | The enrolled spoke registered the research project with its GitHub origin even though the hub does not sync it. The Mac project picker includes **Kennio reproducibility** alongside the existing DANDI project. In the isolated .10 **New workspace** test both the plain Git and private dataset controls opened a browser terminal on the work disk. The unlocked parent file opened immediately and an edit staged a new annex key. Normal Delete removed the checkout and its clean installed children, preserved the source repositories and removed the Forge-created branch. A sole annex copy, an unsaved child file and a child-only commit each triggered a refusal with the shell still open. Explicit Force Delete discarded a synthetic unsaved child file. The old isolated port 8093 and its login job were retired. [Browser replay](../experiments/kenn-lifecycle/forge-create.spec.mjs) |
| Ghosthub and kwt | The ordinary Mac app and both existing CLI locations use the same helper. Replacement preserved the ordinary project registry. Native **New Worktree** tests created a new branch and opened a saved branch. Both opened a terminal, read resident locked and unlocked files, and staged a new annex key with plain `git add`. [Native replay and results](../experiments/kenn-lifecycle/ghosthub/) |
| Git, DataLad and git-annex | Bash and zsh login shells selected the workstation Git. The December annex resolved a populated submodule's own repository without environment overrides. The September binary failed at the same step. The ordinary move and removal replay retained the original payload, branch and shared object permissions. The daily tools now run from a versioned Pixi environment on work-code, independent of the research checkout. [Upstream regression](../experiments/kenn-lifecycle/submodule-annex-info.sh) · [lifecycle result](../experiments/kenn-lifecycle/results/workstation-lifecycle.json) |
| RoboRev | The installed daemon finished a Codex review of a synthetic locked annex file from a linked checkout. The reviewer read its 39 bytes. The authenticated Mac Forge dashboard API reported RoboRev 0.78.0 available and the job done. A separate review of an installed submodule exposed its file changes. [Review procedure](../experiments/kenn-lifecycle/documents-and-reviews.md#roborev) |
| Kata and Docbank | The ordinary Mac Kata CLI found **Kenn workflow migration** on Debian. It uploaded an annex-backed copy of the December lifecycle result to the compatibility task and downloaded the attachment. All 757 bytes compared equal, SHA-256 `63d363705c72a1f87fadddef9f5d25b12d4ad5b65ae4f139cd32ffdbb7181a0e`. The Debian `docbank` CLI listed the same service vault and Kata folder. |

After the upgrade, the Debian hub reported four synced repositories and zero sync errors.
Its Forge, Kata and Docbank services were all active.
The Mac is the fleet’s default workspace host.
Both PR #3010 pages displayed `dandi-archive#nphy` after the Mac regained access to work-code.

On December 11, Forge .10 displayed “missing or invalid API auth token” when Safari opened a PR link from Kata while signed out.
The Debian hub now runs .11.
The Mac spoke still runs .10 and kept its 12 terminal sessions throughout the hub update.
In Chromium and WebKit, clicking **PR #3003** in `dandi-archive#nphy` opened the hub’s sign-in form, then displayed the requested DANDI Archive PR at its original URL.
PR #3022 opened directly in the same browser session.
The checks covered a fresh browser, a session invalidated by the hub restart, and an expired browser cookie.
A separate sign-in returned to the requested heading in a revision-pinned guide.
[Browser results](../experiments/kenn-lifecycle/results/forge-browser-signin.json) · [Sign-in instructions](README.md)

For normal removal, raw Git, kwt, the Ghosthub sidebar and the Forge sidebar all removed clean or ignored-only checkouts in matched plain and private annex fixtures.
An untracked file blocked removal.
Ghosthub still asks you to stop a live session before removing its checkout.
Forge keeps the terminal open if it refuses a workspace during preflight.
Choosing normal Delete after a completed Codex turn also worked with the ignored file written by Forge itself.
[Git matrix](../experiments/kenn-lifecycle/results/git-removal-matrix.json) · [Ghosthub and kwt matrix](../experiments/kenn-lifecycle/results/ghosthub-personal.json) · [Forge browser results](../experiments/kenn-lifecycle/results/forge-ordinary-removal.json)

The macOS SSH replay passed 24 cases using the bundled helper, new keys and a loopback SSH server.
On the actual Debian host, the Linux helper classified file changes correctly but refused even a clean removal because it could not read the working directories of some live same-user processes.
This protection also applies to ordinary Git and matters if you use Debian as a workspace host.
In this deployment Debian hosts the central services and the Mac hosts the workspaces.
[Linux SSH results](../experiments/kenn-lifecycle/results/ghosthub-linux-ssh.json)

In the private Delete fixture, the child’s Git history was available from a normal repository while its data was available only from a verified directory special remote.
Deletion succeeded with the two sources in those separate roles.
When an additional object was present on disk without an annex location record, normal Delete preserved it.

The provider-issue regression started with a managed Git clone and no data, then retrieved an annex file from its private content source.
Migration tests preserved an existing checkout and its unsaved file, and left an unrelated repository that occupied a stale path untouched.
Adding another worktree with raw Git also worked.
Two stale fetch-lock tests that failed on stock Forge and .9 now pass on macOS.
The fix consults the kernel process name when macOS hides the command line.
Tests confirmed that a live potential Git writer still blocks cleanup.
The Kata tests also exercised a spoke that had no local PR record.
Both read routes obtained the task link from the hub.
Write routes kept their existing behavior.
[Workspace regressions](../experiments/kenn-lifecycle/candidates/README.md) · [Provider regression](../experiments/kenn-lifecycle/candidates/forge-managed-clone-annex.patch)

The Mac arm64 .10 binary has SHA-256 `da8809e2d5af0b2ed6ccc7a1808db7e0adb5199512843e894874258097202b6c`.
The Debian amd64 binary has SHA-256 `b782e5cb2636fd33992b00f902a9ca4caabeebb54bb6719141ea0bb70f727382`.
Both came from Forge `4d6ec428` with the same applied patches and kwt source.
An independent checkout reproduced all 5,275 versioned Forge source files and 628 kwt source files used for the build.
The [previous .9 checks](https://github.com/leej3/kennio-with-annex-exploration/blob/41355819d9861a9ae7ed67cd47d793198abafd3c/deployment/checks.md) retain the earlier observations.

## Reproduce a result

To check browser sign-in, use a new private window and sign in to Kata.
Open `dandi-archive#nphy` and click **PR #3003**.
Sign in on the Forge page and confirm that the PR title begins “Write draft manifests only after the assetsSummary is aggregated”.
Return to the task and follow **PR #3022**.
It should open directly.

From the repository root on the installed Mac, run the direct submodule regression and the private dataset replay.
The older September control is in [the original deployment record](https://github.com/leej3/kennio-with-annex-exploration/blob/ad798f993d2e0af72d5bd8391620d666b6f524b6/deployment/checks.md).

~~~sh
sh experiments/kenn-lifecycle/submodule-annex-info.sh
pixi run --locked sh experiments/kenn-lifecycle/submodule-move.sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py \
    --git "$HOME/.local/bin/git" --patched
~~~

The [comparative replay](../experiments/kenn-lifecycle/scientific-workflows.py) exercises new and saved branches, working directories in tmux, explicit child installation, saving, clean and protected removal, and retrieval from an independent clone.
It also checks the first read of a committed unlocked file, ordinary `git add`, opening an older checkout with both staged and unstaged changes, and fetching missing data in one checkout before reopening another.
[Results for both repository types](../experiments/kenn-lifecycle/results/scientific-workflows.json)

A genuine filesystem permission failure also exposed an upstream Git limit.
On ordinary Git 2.56.1 and on the deployed plain and annex checkouts, removal returned an error and left a protected file on disk, but Git had already unregistered the checkout.
After a removal error, inspect both the directory and `git worktree list` before retrying.
[Comparison results](../experiments/kenn-lifecycle/results/git-removal-matrix.json)

The [native suites](../experiments/kenn-lifecycle/candidates/README.md) cover Git, kwt, Forge and Ghosthub.
Git passed 38 move and removal tests and 26 tests for its standard repair implementation.
The candidate for removal alone passed 36 tests and removed a real private annex checkout without the move patch.
The submodule suite passed 10 cases and reported its pre-existing expected failure for checking out a submodule immediately after `git worktree add`.
A [Forge browser replay](../experiments/kenn-lifecycle/results/forge-personal-browser.json) verified that re-registering a relocated private checkout kept its pane and process.
The [database upgrade replay](../experiments/kenn-lifecycle/results/forge-personal-upgrade.json) exercised legacy worktree identity.

To test review and attachment handling with another private fixture, run the following with the linked checkout printed by the first command and a task you intend to attach the report to.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py --fixture-only
roborev review --repo "$linked" --agent codex --wait HEAD
cp experiments/kenn-lifecycle/results/workstation-lifecycle.json "$linked/record.json"
git -C "$linked" annex add --force-large -- record.json
test -L "$linked/record.json"
kata --project "$project" docbank attachments add "$issue" "$linked/record.json"
kata --project "$project" docbank attachments get "$issue" "$attachment_id" -o "$download"
cmp "$linked/record.json" "$download"
~~~

### Hosted annex content

The hosted replay uses the existing 166-byte text file in John’s public Aneksajo demo.
It starts with a fresh private clone that has the file reference and no bytes on disk.
It verifies the key on the HTTPS origin, fetches the file and checks its SHA-256.
In the Forge fixture the hosted repository is an installed child’s only configured remote.
After normal Delete, a second fresh private clone fetches and verifies the same 166 bytes.
The remote is only read.
[Hosted demo revision](https://hub.centerforopenneuroscience.org/leej3/codex-push-demo-20261013/src/commit/a568c722d705f9868d8750847e34a48d2264f4fa) · [Replay](../experiments/kenn-lifecycle/forge-hub-recovery.py)

~~~sh
python3 experiments/kenn-lifecycle/forge-hub-recovery.py "$HOME/.local/opt/kenn/compat/bin/kenn-forge"
~~~

Add `--test-agent` to launch the built-in Codex CLI with your current sign-in.
Forge asks the agent to run the installed work-disk checker, open `child/annex-demo.txt` and report the file’s byte count and SHA-256.
A fresh challenge combines a random string with the file bytes, so reading the size and hash from the annex symlink alone cannot pass.

This test passed in both an isolated Forge and a disposable workspace on the enrolled Mac using the ordinary .10 service.
The installed checker reported the expected writable volume inside the Codex sandbox.
The agent’s final reply included the correct challenge result and a SHA-256 of `88f3250343b9318865d9183acc314d29238a36ca3c1155a07196c6517f100859` for all 166 bytes.
Normal Delete removed the disposable workspace.
The original two projects and workspace remained.
[Recorded challenges and results](../experiments/kenn-lifecycle/results/forge-agent-annex-read.json)

Previously the checker stopped when the sandbox could not access macOS DiskManagement.
The updated checker reads the filesystem’s volume UUID and writable flag directly in that case.
Twelve regression tests passed, including refusals for an incorrect UUID, a read-only volume and a destination redirected off the disk.

A remote annex transfer needs a reachable remote that holds the key.
An ordinary Git clone can reproduce the file reference while the content remains unavailable.
Submodules also require access to a source for the recorded child revision.
The tests do not establish compatibility for every special remote or every version of Git, DataLad and git-annex.
