# Component patch inventory

These are the deployed source trees.
The Git submodules pin Git, the kwt used by Forge, the Forge hub and Ghosthub.
The Forge workspace build and the kwt bundled with Ghosthub have separate pins in their build recipes.
Each link below opens one commit for review.
Inspect each commit against its parent; later changes can depend on earlier ones.

## Git

Upstream base [`03b41523c5`](https://github.com/git/git/commit/03b41523c576f26ad34085378717a0c1b287470f).
[Full series](https://github.com/leej3/git/compare/03b41523c576f26ad34085378717a0c1b287470f...5ad31eaa0eeb14bc7dcecf20d3d64934f4aa6583).

- [`90a34ebd2c`](https://github.com/leej3/git/commit/90a34ebd2c1e1550db72f7fbe5b37ed700eb3997) validate directory symlinks on removal.
- [`953464a690`](https://github.com/leej3/git/commit/953464a6905060ccca3d5c4dc7b3f43f3a11dcd8) preserve directory symlinks when moving.
- [`644c5bcc5b`](https://github.com/leej3/git/commit/644c5bcc5b07f247f5470283575ffc8e5311e7ac) verify the backlink before removing an annex checkout.
- [`b7785f4da4`](https://github.com/leej3/git/commit/b7785f4da42f2aacc34929b32115ec256c515847) check untracked files regardless of status preferences — Iliass Ayaou’s [upstream proposal](https://github.com/gitgitgadget/git/pull/2354).
- [`bb90f18d64`](https://github.com/leej3/git/commit/bb90f18d64328bb29f218c869058fd07b3ab9009) exercise the deployed move refusal for a mismatched backlink.
- [`d1ddb1528a`](https://github.com/leej3/git/commit/d1ddb1528a2263512f45745e14b0fc8caf77175c) move installed children with a linked checkout on the same filesystem.
- [`5ad31eaa0e`](https://github.com/leej3/git/commit/5ad31eaa0eeb14bc7dcecf20d3d64934f4aa6583) update checkout-specific `core.worktree` paths during the move.

## kwt

Upstream base [`fb10b1556c`](https://github.com/kenn-io/kwt/commit/fb10b1556ccdfbba8da4e51b71eabab1a734fd20).
[Full series](https://github.com/leej3/kwt/compare/fb10b1556ccdfbba8da4e51b71eabab1a734fd20...c0f1d6f1ab5ed50a4e8c9e8050e1c1d5f17d0a47).

- [`cc178d9a15`](https://github.com/leej3/kwt/commit/cc178d9a1517127648829f81f8e4639b91130bb6) recognize registered directory symlinks.
- [`2c76418706`](https://github.com/leej3/kwt/commit/2c76418706613e99730925bab12ef2bdbd00ec08) initialize annex access when creating a checkout.
- [`cf2cdc7d67`](https://github.com/leej3/kwt/commit/cf2cdc7d6783f1539f4699defe8d6b11431ca78d) check annex and submodule recovery before removal — Forge hub dependency pin.
- [`9718a6f086`](https://github.com/leej3/kwt/commit/9718a6f08658fb0822979a10e336e9722f264904) expose the configured destination for Forge .12.
- [`a0ce042ec5`](https://github.com/leej3/kwt/commit/a0ce042ec5711a081eeea7702d43b0242aec946b) start sessions in the requested working directory.
- [`56903a97f6`](https://github.com/leej3/kwt/commit/56903a97f68e52a25ec4b342a8951a3c9773a97a) read the primary checkout path from the common Git directory during discovery.
- [`c0f1d6f1ab`](https://github.com/leej3/kwt/commit/c0f1d6f1ab5ed50a4e8c9e8050e1c1d5f17d0a47) discover independent worktrees created from submodules — shell and Ghosthub helper pin.

A submodule can have linked checkouts with their own `core.worktree`.
Reading that override as the primary path caused one checkout to break the entire `kwt list -g` inventory.
The directory scan also skipped independent linked worktrees because their Git directories sit under `.git/modules`.
From the helper source, run both regression tests with real Git repositories.

```sh
make test TEST_PACKAGES="./worktree -run TestInventoryResolvesSeparateGitDirectoryAndBareContainer"
make test TEST_PACKAGES="./internal/discovery -run TestDiscoverLinkedCheckoutOfSubmodule"
```

## Forge

Upstream base [`81d62533e8`](https://github.com/kenn-io/forge/commit/81d62533e831950e0f2fd824a74daf3811eb9e5e).
[Full series](https://github.com/leej3/forge/compare/81d62533e831950e0f2fd824a74daf3811eb9e5e...18bdd58c77604ff5dacbf077c83a6843b2919bf2).

- [`4d6ec428f8`](https://github.com/leej3/forge/commit/4d6ec428f848d809a5ec3555bed40e5f2d1d89ab) retain sessions when a worktree moves.
- [`94d98a480f`](https://github.com/leej3/forge/commit/94d98a480f5894257ba296777738cfd2a5633af1) preserve workspace identity when paths are reused.
- [`8247a393dc`](https://github.com/leej3/forge/commit/8247a393dc0c9567e6aebc7d9daf7d6083cd4f4b) allow local registration when hub lookup fails.
- [`1d3489de06`](https://github.com/leej3/forge/commit/1d3489de06dc9c7d88748cfe3db84b0a9ec5228d) check worktree safety before ending sessions.
- [`2be259a837`](https://github.com/leej3/forge/commit/2be259a837ad2ae062df3d9c90b9254eecf7fc87) isolate bare repository settings from annex worktrees.
- [`7d0b4b7b61`](https://github.com/leej3/forge/commit/7d0b4b7b6197f8f5c5a64cf89c51aade9b0e9ef9) verify managed child work before removal.
- [`dbce48135c`](https://github.com/leej3/forge/commit/dbce48135c83dbd1dda4e88a333b90771e2ffcd6) use ordinary Git removal for clean worktrees.
- [`0455deb1ce`](https://github.com/leej3/forge/commit/0455deb1ce28906f63f679d411d520378ed3bc97) resolve pull request task links through the hub.
- [`5a7adf1892`](https://github.com/leej3/forge/commit/5a7adf18921d6543d41a97d3defb8f579e3c0f42) recover reported stale locks on macOS — previous workspace build .10.
- [`8c4ad70b4b`](https://github.com/leej3/forge/commit/8c4ad70b4b2fb28286f056d5c6d416156041a7bf) place new local workspaces with kwt in .12 when `KENN_FORGE_LOCAL_WORKTREE_PLACEMENT=kwt`.
- [`18bdd58c77`](https://github.com/leej3/forge/commit/18bdd58c77604ff5dacbf077c83a6843b2919bf2) sign readers in at their requested Forge page — hub build .11.

## Ghosthub

Upstream base [`606097a9b4`](https://github.com/kenn-io/ghosthub/commit/606097a9b45e4db08d1081239c0cb90ff17a1022).
[Full series](https://github.com/leej3/ghosthub/compare/606097a9b45e4db08d1081239c0cb90ff17a1022...21b982d71b5936b6f55ffc43230d8887d2d64c1e).

- [`a617f5eb7a`](https://github.com/leej3/ghosthub/commit/a617f5eb7a8630ea96da79cd17bba6a3a25ea89e) cover git-annex linked worktrees.
- [`979bdb9ec6`](https://github.com/leej3/ghosthub/commit/979bdb9ec6451ce0ec3c01ceb4e25305071d5ca6) retain UTF-8 fields in session and pane discovery.
- [`21b982d71b`](https://github.com/leej3/ghosthub/commit/21b982d71b5936b6f55ffc43230d8887d2d64c1e) guard local removal against active sessions.

## Review a change

Clone the component fork with its history and check out the commit you want to review.
Inspect `git show HEAD` for the implementation and its tests.
The component replay commands below exercise the deployed combinations.
For Forge, use `sh experiments/kenn-lifecycle/candidates/build-forge.sh workspace` for .10 or `hub` for .11.

For a Forge commit, set `out` to the printed build directory and prepare the local kwt replacement as in [the build recipe](build-forge.sh), then run its focused check from the Forge source directory.
The initial fork commit and the first additional registration change both exercise `TestRegisterMovedProjectWorktreeKeepsSessions`.
For removal changes, run the wider workspace suite as well.

| Forge commit | Focused regression |
| --- | --- |
| `94d98a48` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/server/workspaceapi -run "TestRegisterMovedProjectWorktreeKeepsSessions" -count=1` |
| `8247a393` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/server/workspaceapi -run "TestRegisterProjectHandlesHubLookupFailure" -count=1` |
| `1d3489de` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/workspace -run "TestManagerDelete" -count=1` |
| `2be259a8` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/workspace -run "TestManaged(CloneWorktreeConfigMigratesExistingBareSettings\|IssueAnnexCloneStartsWithoutPayload)" -count=1` |
| `7d0b4b7b` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/workspace -run "TestManagedChildRemovalHTTPHistoryAndSharedWorktree" -count=1` |
| `dbce4813` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/workspace -run "TestManagedChildRemovalHTTPHistoryAndSharedWorktree" -count=1` |
| `0455deb1` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/server -run "TestSpokeReadsMissingPullKataLinksFromHub" -count=1` |
| `5a7adf18` | `go test -tags=integration -mod=mod -modfile="$out/candidate.mod" ./internal/gitclone -run "TestIntegration(RecoveryWithLiveGitProcess\|EnsureCloneRecoversReportedLocks)" -count=1` |
| `18bdd58c` | `go test -mod=mod -modfile="$out/candidate.mod" ./internal/server -run "TestHubBrowserSignIn" -count=1` |

For Git, build the selected commit and run `t/t2403-worktree-move.sh` from its `t/` directory as `./t2403-worktree-move.sh`.
Also run `./t2405-worktree-submodule.sh` and `./t2406-worktree-repair.sh` at the deployed revision.
For the kwt daemon change, start each helper from a disposable checkout with a separate `KWT_HOME`.
Inspect the running daemon’s working directory before stopping it.
The parent commit retains the caller’s directory; the shell and Ghosthub pin moves the daemon into its state directory.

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
The fourth run checks out the [research-only fixture commit](https://github.com/leej3/forge/commit/78a2a7968a7453d225cb542bdd197c5169c60244) to Forge's workspace API regression and uses candidate Git and kwt.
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
| Git move and removal | Stock 2.56.1 rejects the annex `.git` directory symlink. In a plain checkout it discards ignored files and can also discard untracked files when `status.showUntrackedFiles=no`. | The installed Git moved a private annex checkout and removed an ignored-only checkout. Both plain and annex worktrees refused genuinely untracked files with either status setting. Native tests passed for move/removal (46), submodules (10 plus one known upstream breakage), and standard repair (26). [Comparison](../results/git-removal-matrix.json) · [DataLad result](../results/workstation-lifecycle.json) |
| kwt ownership | The added test failed with a worktree repository mismatch. The helper shipped with Ghosthub also omitted the annex worktree. | The kwt test bootstrap, worktree, Git, and lifecycle packages passed. The same private annex was visible through the candidate helper. |
| Forge re-registration | The native test found a newly allocated ID after the move. | The relocation regression and project database suite passed. An earlier run passed the full workspace API suite. One repeat under concurrent compilation failed the tmux hook-enrichment test, which passed when rerun by itself. The direct git-annex variation preserved the record ID and stored session association with candidate Git and kwt. |
| Ghosthub contract | The new native test failed using the helper shipped with Ghosthub 0.15.0. Inventory returned status 1 and no worktrees. This matches the [released app's sidebar](../README.md#ghosthub-release-on-macos). | All 19 contract tests passed with candidate kwt, Xcode 26.0.1, and Zig 0.17.0 on macOS 27.0.1 arm64. The new annex test asserted the linked branch, resolved path, and session name. |

To reproduce the failure on the upstream base, export the change with `git diff <commit>^ <commit>` in the component fork.
In a checkout of the upstream base, apply only the test from that diff using `git apply --include=worktree/inventory_test.go` for kwt or `git apply --include=internal/server/workspaceapi/projects_worktree_test.go` for Forge.
Run `go test ./worktree -run '^TestIdentityRequiresDirectorySymlinkToMatchBacklink$'` or `go test ./internal/server/workspaceapi -run '^TestRegisterMovedProjectWorktreeKeepsSessions$'` in the corresponding source tree.
For each Git patch, apply its `t/t2403-worktree-move.sh` hunk over the preceding patches and run that suite before applying the implementation hunk.
For Ghosthub, keep the compiled candidate Swift tests and rerun just `PinnedKwtContractTests/annexProjectInventory` with `swift test --skip-build --filter`.
Set `GHOSTHUB_RUN_PINNED_KWT_CONTRACT_TESTS=1`, point `GHOSTHUB_TEST_GIT_ANNEX` to the Pixi executable, and point `GHOSTHUB_KWT_CONTRACT_BINARY` to the verified release helper from the [release probe](../README.md#ghosthub-release-on-macos).

## Deferred work

The interrupted-move [repair experiment](git-annex-worktree-repair.patch) is outside the deployed Git series.
The ordinary removal and move candidates can be reviewed separately.
For a focused removal review include the backlink validation before testing the first removal commit.
See the [matched removal results](../results/git-removal-matrix.json) for the dirty, locked, mismatched-link and shared-content cases.
