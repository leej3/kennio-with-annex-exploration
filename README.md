# Kennio with git-annex and submodules

This project explores what needs to change to use **kwt, Forge, and Ghosthub** with repositories that use **git-annex** and **Git submodules**.
The workflows under test are listing linked worktrees, moving and removing worktrees without losing files, and keeping sessions associated with the right checkout after a move.

The goal is a small patch and an upstream regression test for each change.
A fix may belong in git-annex, Git, or a Kennio component.
The experiments below show where the current candidates make changes and what those changes cover.

## Issues and patches

| Issue | Candidate and result | Remaining work |
| --- | --- | --- |
| **Git refuses to move or remove a git-annex worktree.** Its `.git` entry can be a directory symlink. | The [Git series](components/git) verifies the symlink, preserves it during a move, and protects ignored files during removal. Git's tests and the DataLad fixture passed. | Recover cleanly if the move stops between renaming the checkout and updating the Git links. |
| **kwt omits linked git-annex worktrees.** | The [kwt patch](components/kwt) accepts a directory symlink when its target and the worktree's Git backlink identify the same checkout. The regression also checks that kwt rejects a symlink to a different worktree. | Review the ownership check upstream. |
| **Ghosthub omits linked git-annex worktrees.** | The [Ghosthub test](components/ghosthub) exercises the same inventory path with the kwt candidate. It fails with the shipped helper and passes with patched kwt. All 19 Ghosthub contract tests passed. | Verify move and removal through the macOS app. |
| **Forge keeps the worktree record at the old path after a move.** | The [Forge patch](components/forge) keeps the record ID and stored session association when the same marked checkout is explicitly registered at its new path. Its API regression passed with an annex worktree. | A replacement checkout at the original path can still inherit the old session association. The candidate also needs a browser test with a live session. |
| **Git refuses to move or remove worktrees with populated submodules.** | The DataLad subdataset control reproduces the same refusal with and without the Git series. | Determine how Kennio should handle populated submodules. There is no patch for this case yet. |

## Review and reproduce

1. Clone the research repository with its submodules.

   ~~~sh
   git clone --recurse-submodules https://github.com/leej3/kennio-with-annex-exploration.git
   cd kennio-with-annex-exploration
   ~~~

2. Use the [review and replay guide](experiments/kenn-lifecycle/candidates/README.md) to inspect the candidate commits against their upstream bases and run their existing test suites.
3. Use the [integration experiments](experiments/kenn-lifecycle/README.md) to replay the DataLad fixture, the Forge release in Playwright, or the Ghosthub release comparison.

The submodules pin the actual candidate commits and retain their upstream history.
Their URLs point to branches in this research repository so reviewers can clone the candidates without waiting for upstream changes to land.
Pixi pins the git-annex and DataLad tools used to generate private fixtures with synthetic data.
Replay creates disposable state under ignored `results/local/`.
