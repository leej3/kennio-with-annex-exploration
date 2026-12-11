# Deployment history

## December 10, 2026

Forge .10 passed workspace creation, agent file access and deletion checks with fresh DataLad datasets.
An agent read the annex payload from an installed child dataset.
The matched Git removal checks verified that removing a clean checkout preserved the shared object, permissions and branch.
Ghosthub exercised the same helper through its native sidebar.
RoboRev read annex content during review, and a Kata attachment round-tripped through Docbank.

[Agent read evidence](../experiments/kenn-lifecycle/results/forge-agent-annex-read.json) · [Matched removal results](../experiments/kenn-lifecycle/results/git-removal-matrix.json) · [Ghosthub replay](../experiments/kenn-lifecycle/ghosthub/)

## December 11, 2026

The .11 hub build added browser sign-in at a linked PR.
This changes access to the deployment independently of annex compatibility.
The previous build and its patch order are reproducible from exploration revision `7717286`.
The sign-in change was recorded at `ba8fe41`.

## Reproduce a result

To check browser sign-in, open a Kata link to a synced PR in a fresh browser profile.
Sign in at the destination, verify the PR title, and open a second PR in the same profile.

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

## Rebuild from component commits, December 11

A fresh recursive clone resolved all four gitlinks from their published forks.
The [inventory](../experiments/kenn-lifecycle/candidates/README.md) also identifies the alternate Forge and kwt revisions.
Verification used staged binaries and disposable datasets.

| Component | Comparison with the installation | Fresh verification |
| --- | --- | --- |
| Git | All 4,858 regular files in the archived source matched the retained build inputs. The last commit restores a move regression test that the retained source contained. | The installation build completed in a staging directory. The native move/removal, submodule and repair suites passed with one existing expected submodule failure. The personal lifecycle replay passed on the final pin, including ordinary and annex controls. |
| kwt | All 628 common library files matched the Forge build inputs. The packaged helper’s source tree matched the tree reported by the installed runtime. | Focused Go packages passed at each of the four commits. Starting the actual daemon from a disposable checkout showed that the helper-only commit moves its working directory to its state directory. |
| Forge | The 34 changed paths in the workspace build and 39 in the hub build matched their retained source trees. | Focused tests passed at all ten commit boundaries. The rebuilt workspace binary ran on macOS arm64 and the rebuilt hub binary ran on Linux amd64. Both reported the pinned fork revision with a clean Go VCS stamp. |
| Ghosthub | The native source matched the retained app build, whose executable UUID matched the installation. | The inventory contract passed with a private dataset. The terminal discovery commit passed 61 focused Swift tests and the session removal commit passed 99. The combined suite passed 182 tests. The staged signed app and its six platform-specific helpers passed packaging checks. A private DataLad dataset exercised the staged app’s normal entry point, including clean removal and refusal to discard a populated child. |

The historical Forge binaries identify the earlier fork commit plus a build suffix.
The rebuilds embed the complete source commit.
Source and behavioral comparisons establish correspondence across that metadata change.
The rebuilt Git executable also differed in digest when built at a different path.

Both Forge variants passed all six build-suite invocations, including the full workspace API package.
The first concurrent runs hit agent-handoff and queue timing failures.
Both complete reruns passed with the workspace API package limited to two parallel tests.
