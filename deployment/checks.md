# Deployment checks

These checks ran on December 10, 2026.
Local and UI tests used disposable private repositories.
Service checks used the enrolled Mac spoke, the Debian hub, the central Kata task list, its Docbank vault and the Mac RoboRev daemon.

## Daily use on the installed fleet

| Entry point | What was checked |
| --- | --- |
| Forge hub and Mac spoke | Both ordinary Forge executables are `4d6ec428-annex.9`. Both private HTTPS `/livez` endpoints returned 200 with that version. The Debian hub also passed `/healthz`. Mac Forge returned 503 at `/healthz` while macOS waited for permission to read the removable work disk. The enrolled Mac workspace and browser handoff checks are pending. The [last successful two-host check](https://github.com/leej3/kennio-with-annex-exploration/blob/68fb15ae2caecce9ac8a6b9dff320722295bd98c/deployment/checks.md) used the preceding build. |
| Local Forge project | The enrolled spoke registered the research project with its GitHub origin even though the hub does not sync it. The Mac project picker includes **Kennio reproducibility** alongside the existing DANDI project. In the isolated .9 **New workspace** test both the plain Git and private dataset controls opened a browser terminal on the work disk. The unlocked parent file opened immediately and an edit staged a new annex key. Normal Delete removed the checkout and its clean installed children, preserved the source repositories and removed the Forge-created branch. A sole annex copy, an unsaved child file and a child-only commit each triggered a refusal with the shell still open. Explicit Force Delete discarded a synthetic unsaved child file. The old isolated port 8093 and its login job were retired. [Browser replay](../experiments/kenn-lifecycle/forge-create.spec.mjs) |
| Ghosthub and kwt | The ordinary Mac app and both existing CLI locations use the same helper. Replacement preserved the ordinary project registry. Native **New Worktree** tests created a new branch and opened a saved branch. Both opened a terminal, read resident locked and unlocked files, and staged a new annex key with plain `git add`. [Native replay and results](../experiments/kenn-lifecycle/ghosthub/) |
| Git, DataLad and git-annex | Bash and zsh login shells selected the workstation Git. The December annex resolved a populated submodule's own repository without environment overrides. The September binary failed at the same step. The move/repair replay retained the original payload and branch and refused unsafe removal. [Upstream regression](../experiments/kenn-lifecycle/submodule-annex-info.sh) · [lifecycle result](../experiments/kenn-lifecycle/results/workstation-lifecycle.json) |
| RoboRev | The installed daemon finished a Codex review of a synthetic locked annex file from a linked checkout. The reviewer read its 39 bytes. The authenticated Mac Forge dashboard API reported RoboRev 0.78.0 available and the job done. A separate review of an installed submodule exposed its file changes. [Review procedure](../experiments/kenn-lifecycle/documents-and-reviews.md#roborev) |
| Kata and Docbank | The ordinary Mac Kata CLI found **Kenn workflow migration** on Debian. It uploaded an annex-backed copy of the December lifecycle result to the compatibility task and downloaded the attachment. All 757 bytes compared equal, SHA-256 `63d363705c72a1f87fadddef9f5d25b12d4ad5b65ae4f139cd32ffdbb7181a0e`. The Debian `docbank` CLI listed the same service vault and Kata folder. |

The hub’s repository picker listed its four synced repositories.
On the Mac, the same picker included the locally registered research project.

In the private Delete fixture, the child’s Git history was available from a normal repository while its data was available only from a verified directory special remote.
Deletion succeeded with the two sources in those separate roles.
When an additional object was present on disk without an annex location record, normal Delete preserved it.

The provider-issue regression started with a managed Git clone and no data, then retrieved an annex file from its private content source.
Migration tests preserved an existing checkout and its unsaved file, and left an unrelated repository that occupied a stale path untouched.
Adding another worktree with raw Git also worked.
Two native Forge tests for recovering stale Git reference locks failed on macOS.
Both failed the same way on the unmodified upstream revision.
The desktop and mobile terminal suites passed all 375 tests.
The [Forge results](../experiments/kenn-lifecycle/results/forge-workspace-delete.json) identify the two upstream failures.
[Provider regression](../experiments/kenn-lifecycle/candidates/forge-managed-clone-annex.patch)

The two .9 Forge executables were built from the same source revision and overlays.
SHA-256 of the Mac arm64 binary was `683a830a7775d9989345a3aafb773a35625f8a4c5fe58b064de4010397e1e54c`.
SHA-256 of the Debian amd64 binary was `afd0f931550dc9d8e3f063d45f2acff7eb23e81001533f643f4bc3c8036ded05`.
[.9 workspace observations and enrolled Mac status](../experiments/kenn-lifecycle/results/forge-workspace-delete.json)

## Reproduce a result

From the repository root on the installed Mac, run the direct submodule regression and the private dataset replay.
The older September control is in [the original deployment record](https://github.com/leej3/kennio-with-annex-exploration/blob/ad798f993d2e0af72d5bd8391620d666b6f524b6/deployment/checks.md).

~~~sh
sh experiments/kenn-lifecycle/submodule-annex-info.sh
pixi run --locked sh experiments/kenn-lifecycle/submodule-move.sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py \
    --git "$HOME/.local/bin/git" --patched --repair
~~~

The [comparative replay](../experiments/kenn-lifecycle/scientific-workflows.py) exercises new and saved branches, working directories in tmux, explicit child installation, saving, clean and protected removal, and retrieval from an independent clone.
It also checks the first read of a committed unlocked file, ordinary `git add`, opening an older checkout with both staged and unstaged changes, and fetching missing data in one checkout before reopening another.
[Results for both repository types](../experiments/kenn-lifecycle/results/scientific-workflows.json)

The [native suites](../experiments/kenn-lifecycle/candidates/README.md) cover Git, kwt, Forge and Ghosthub.
The Git replay passed 37 move and removal cases and 29 repair cases.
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

The fixtures use local content sources.
A remote annex transfer needs a reachable remote that holds the key.
An ordinary Git clone can reproduce the file reference while the content remains unavailable.
Submodules also require access to a source for the recorded child revision.
The tests do not establish compatibility for every special remote or every version of Git, DataLad and git-annex.
