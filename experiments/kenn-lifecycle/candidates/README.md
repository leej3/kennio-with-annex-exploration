# Review and replay the candidates

Each submodule points to an actual candidate commit.
Each candidate is on the `annex-worktree-compatibility` branch of its project's fork.
The upstream base identifies the exact changes under review.

| Submodule | Upstream base | Candidate changes |
| --- | --- | --- |
| [Git fork](https://github.com/leej3/git/tree/annex-worktree-compatibility) | [03b41523](https://github.com/git/git/tree/03b41523c576f26ad34085378717a0c1b287470f) (2.56.1) | [Verify the directory symlink on removal](https://github.com/leej3/git/commit/90a34ebd2c1e1550db72f7fbe5b37ed700eb3997), [preserve it on move](https://github.com/leej3/git/commit/953464a6905060ccca3d5c4dc7b3f43f3a11dcd8), and [protect ignored files](https://github.com/leej3/git/commit/9e996f6995a53811b97d6b780d504dc56bef1588). |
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

Use `--deepen=3` for the three-commit Git series.
The candidate commits retain their upstream parents.
For an upstream pull request, the head is the candidate branch in the component fork and the base is in the upstream project.

## Replay the candidate tests

Run from the research repository root.
If needed, run `git submodule update --init` first.
The [replay script](replay.sh) builds the commits pinned by the current research revision in disposable directories.

Use Apple Silicon macOS with Git, Make, a macOS compiler and SDK, and Go with toolchain downloads enabled.
The Go modules require 1.27.4.
The two annex runs also use Pixi.
Its lockfile selects git-annex wheel 10.20260901.post1, which reports git-annex 10.20260901.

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
| Git move, removal, and ignored files | Each added regression failed when its corresponding implementation change was omitted. | The final series passed 37 move/removal tests, 10 submodule tests, and 26 repair tests. The [DataLad run](../results/git-2.56.1-candidate.json) moved the annex checkout, refused both dirty and ignored-file removal, then removed the clean checkout and retained its shared payload and branch. |
| kwt ownership | The added test failed with a worktree repository mismatch. The helper shipped with Ghosthub also omitted the annex worktree. | The kwt test bootstrap, worktree, Git, and lifecycle packages passed. The same private annex was visible through the candidate helper. |
| Forge re-registration | The native test found a newly allocated ID after the move. | The relocation regression and project database suite passed. An earlier run passed the full workspace API suite. One repeat under concurrent compilation failed the tmux hook-enrichment test, which passed when rerun by itself. The direct git-annex variation preserved the record ID and stored session association with candidate Git and kwt. |
| Ghosthub contract | The new native test failed using the helper shipped with Ghosthub 0.15.0. Inventory returned status 1 and no worktrees. This matches the [released app's sidebar](../README.md#ghosthub-release-on-macos). | All 19 contract tests passed with candidate kwt, Xcode 26.0.1, and Zig 0.17.0 on macOS 27.0.1 arm64. The new annex test asserted the linked branch, resolved path, and session name. |

To reproduce the failure on the upstream base, export the candidate diff as shown above.
In a checkout of the upstream base, apply only the test from that diff using `git apply --include=worktree/inventory_test.go` for kwt or `git apply --include=internal/server/workspaceapi/projects_worktree_test.go` for Forge.
Run `go test ./worktree -run '^TestIdentityRequiresDirectorySymlinkToMatchBacklink$'` or `go test ./internal/server/workspaceapi -run '^TestRegisterMovedProjectWorktreeKeepsSessions$'` in the corresponding source tree.
For each Git patch, apply its `t/t2403-worktree-move.sh` hunk over the preceding patches and run that suite before applying the implementation hunk.
For Ghosthub, keep the compiled candidate Swift tests and rerun just `PinnedKwtContractTests/annexProjectInventory` with `swift test --skip-build --filter`.
Set `GHOSTHUB_RUN_PINNED_KWT_CONTRACT_TESTS=1`, point `GHOSTHUB_TEST_GIT_ANNEX` to the Pixi executable, and point `GHOSTHUB_KWT_CONTRACT_BINARY` to the verified release helper from the [release probe](../README.md#ghosthub-release-on-macos).

## Open cases for reviewers

- **Git recovery after interruption.** Git renames the checkout and updates the two links in separate steps.
  The release experiment simulated an interruption after the rename and found that repair refused the dangling relative link.
  Moving the checkout back restored access while its original backlink remained intact.
  The existing repair tests do not exercise that interruption.
- **Forge reuse of the old path.** The candidate avoids writing the old row's marker into a replacement checkout.
  The same-path adoption code can still return the original ID and its stored session association while the replacement occupies that path.
  The [reproduction patch](forge-source-path-reuse.reproduction.patch) checks this state before the existing regression moves the replacement away.
  The added assertion failed because the replacement inherited the stored association.
  Apply it in the disposable Forge source and run `go test ./internal/server/workspaceapi -run '^TestRegisterMovedProjectWorktreeKeepsSessions$/^reused_source_path$'`.
- **Forge browser behavior with the candidate.** The [release Playwright test](../README.md#forge-release-in-playwright) observes a live tmux pane.
  The candidate test checks the stored association.
  A browser reload and live runtime access at the new path still need an end-to-end run on the candidate.
  Legacy rows without markers and destinations claimed by background discovery also need a reviewed reconciliation policy.
- **Ghosthub UI and lifecycle.** The native contract checks Swift inventory.
  The released app's sidebar was inspected manually.
  A native UI regression and moving or removing a real annex through the GUI remain open.
