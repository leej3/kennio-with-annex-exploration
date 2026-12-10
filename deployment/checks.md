# Deployment checks

These checks ran on December 10, 2026.
Local and UI tests used disposable private repositories.
Service checks used the enrolled Mac spoke, the Debian hub, the central Kata task list, its Docbank vault and the Mac RoboRev daemon.

## Daily use on the installed fleet

| Entry point | What was checked |
| --- | --- |
| Forge hub and Mac spoke | Both HTTPS origins served `4d6ec428-annex.8`. An authenticated hub snapshot reported both hosts reachable. The selected default execution target was the Mac. A one-use browser handoff opened the Mac workspace page and its **New workspace** action. The Debian provider catalog retained four repositories. The original DANDI PR workspace stayed ready after its old agent and shell were stopped. |
| Local Forge project | The enrolled spoke registered the research project with its GitHub origin even though the hub does not sync it. The Mac project picker includes **Kennio reproducibility** alongside the existing DANDI project. In the ordinary **New workspace** flow both the plain Git and private dataset controls opened a browser terminal on the work disk. The parent payload opened immediately, the child was installed on request, and an ordinary deletion returned HTTP 409 while the populated child and its live shell survived. The old isolated port 8093 and its login job were retired. [Browser replay](../experiments/kenn-lifecycle/forge-create.spec.mjs) |
| Ghosthub and kwt | The ordinary Mac app and both existing CLI locations use the same helper. Replacement preserved the ordinary project registry. A native **New Worktree** test opened a terminal in a private dataset and read a resident payload without a preparatory DataLad command. [Native replay and results](../experiments/kenn-lifecycle/ghosthub/) |
| Git, DataLad and git-annex | Bash and zsh login shells selected the workstation Git. The December annex resolved a populated submodule's own repository without environment overrides. The September binary failed at the same step. The move/repair replay retained the original payload and branch and refused unsafe removal. [Upstream regression](../experiments/kenn-lifecycle/submodule-annex-info.sh) · [lifecycle result](../experiments/kenn-lifecycle/results/workstation-lifecycle.json) |
| RoboRev | The installed daemon finished a Codex review of a synthetic locked annex file from a linked checkout. The reviewer read its 39 bytes. The authenticated Mac Forge dashboard API reported RoboRev 0.78.0 available and the job done. A separate review of an installed submodule exposed its file changes. [Review procedure](../experiments/kenn-lifecycle/documents-and-reviews.md#roborev) |
| Kata and Docbank | The ordinary Mac Kata CLI found **Kenn workflow migration** on Debian. It uploaded an annex-backed copy of the December lifecycle result to the compatibility task and downloaded the attachment. All 757 bytes compared equal, SHA-256 `63d363705c72a1f87fadddef9f5d25b12d4ad5b65ae4f139cd32ffdbb7181a0e`. The Debian `docbank` CLI listed the same service vault and Kata folder. |

The hub’s repository picker listed its four synced repositories.
On the Mac, the same picker included the locally registered research project.

The provider-issue regression started with a managed Git clone and no data, then retrieved an annex file from its private content source.
Migration tests preserved an existing checkout and its unsaved file, and left an unrelated repository that occupied a stale path untouched.
Adding another worktree with raw Git also worked.
A separate native Forge test for recovering a stale Git reference lock failed on macOS.
It failed both before and after applying the workspace changes.
[Provider regression](../experiments/kenn-lifecycle/candidates/forge-managed-clone-annex.patch)

The installed Forge executables came from the same source revision and overlays.
SHA-256 of the Mac arm64 binary was `dc4f6ecbd44c59440c40eb41d55fb4e0ed9284fac378cfc0a8d3fe58ccd6795f`.
SHA-256 of the Debian amd64 binary was `b129417a55cc8fcdf3fba377a908de0f4e3e0422d03436cf346ba144eaa51ef5`.
[Live workspace observations](../experiments/kenn-lifecycle/results/forge-fleet-workspaces.json)

## Reproduce a result

From the repository root on the installed Mac, run the direct submodule regression and the private dataset replay.
The older September control is in [the original deployment record](https://github.com/leej3/kennio-with-annex-exploration/blob/ad798f993d2e0af72d5bd8391620d666b6f524b6/deployment/checks.md).

~~~sh
sh experiments/kenn-lifecycle/submodule-annex-info.sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py \
    --git "$HOME/.local/bin/git" --patched --repair
~~~

The [comparative replay](../experiments/kenn-lifecycle/scientific-workflows.py) exercises new and saved branches, working directories in tmux, explicit child installation, saving, clean and protected removal, and retrieval from an independent clone.
[Results for both repository types](../experiments/kenn-lifecycle/results/scientific-workflows.json)

The [native suites](../experiments/kenn-lifecycle/candidates/README.md) cover Git, kwt, Forge and Ghosthub.
Earlier Git runs passed 37 move and removal cases, 29 repair cases and 10 submodule cases, with one pre-existing expected failure in the submodule suite.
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
