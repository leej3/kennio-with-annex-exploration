# Using Kennio with git-annex and DataLad

I use DataLad and git-annex to track my scientific work, and I want to use Kennio to work on those datasets.
This repository tracks the patches my deployment needs, the tests that justify carrying them, and the changes upstream maintainers could review independently.

## What I carry

Each component fork carries a reviewable commit series.
The [inventory](experiments/kenn-lifecycle/candidates/README.md) lists the upstream bases, deployed revisions and checks.
Two roles run different versions of Forge, and the packaged kwt helper has an extra daemon fix.
Those differences matter when reproducing a build.

| Upstream tool | Changes carried | What to retest on an upgrade |
| --- | --- | --- |
| Git | Five commits cover ordinary removal and move, including the deployed move regression. One verifies the worktree backlink. The other carries Iliass Ayaou’s existing untracked-file fix, which also affects ordinary Git. | Compare clean, dirty, locked and ignored-file cases in matched plain and annex worktrees. After removal, verify the surviving checkout can still read the same object. [Removal matrix](experiments/kenn-lifecycle/results/git-removal-matrix.json) |
| kwt | One fork commit recognizes the annex worktree’s Git directory. Two further commits initialize annex access on workspace creation and check that removal is safe. | Open a locally available file in a new checkout, including an unlocked file. Try removal with recoverable and sole-copy content. [Creation patch](https://github.com/leej3/kwt/commit/2c76418706613e99730925bab12ef2bdbd00ec08) · [Removal patch](https://github.com/leej3/kwt/commit/cf2cdc7d6783f1539f4699defe8d6b11431ca78d) |
| Forge | The workspace build (.10) carries seven workspace changes and two fixes for fetch locking and Kata links. The hub (.11) adds browser sign-in. | Exercise both a registered dataset and a provider-managed clone. Read the file through a Forge-launched agent, then delete the workspace and verify recovery. [Build recipe](experiments/kenn-lifecycle/candidates/build-forge.sh) · [Agent read result](experiments/kenn-lifecycle/results/forge-agent-annex-read.json) |
| Ghosthub | One fork commit adds an annex inventory test. Native changes cover session-aware removal and terminal discovery. The app also ships the patched kwt helper. | Open, resume and remove the same annex worktree through the sidebar. Test the bundled helper as well as the shell command. [Native tests and build](experiments/kenn-lifecycle/ghosthub/) |

DataLad, git-annex, Kata, RoboRev and Docbank participate in the workflow.
The published build carries no source patches for those tools.
The [review and attachment examples](experiments/kenn-lifecycle/documents-and-reviews.md) show how to review a child dataset’s changes and retain a selected output.

## What a workspace should do

A new Kenn workspace starts at the saved revision.
With a local annex source, files already present should open there.
A separate managed clone may need an explicit content fetch.
A parent dataset pins its child’s commit, so save edits in the child and record its new revision in the parent.
[Git and DataLad workflow results](experiments/kenn-lifecycle/results/scientific-workflows.json)

The first upstream case is ordinary removal of a **clean** annex worktree.
Stock Git can reject it because git-annex uses a directory symlink for its Git metadata.
The candidate checks that the link points to that worktree’s own registration and applies Git’s usual removal rules.
The move change can be reviewed separately.
[DataLad report](https://github.com/datalad/datalad/issues/7763) · [git-annex report](https://git-annex.branchable.com/bugs/git_worktree_remove_fails/) · [Independent untracked-file proposal](https://github.com/gitgitgadget/git/pull/2354)

## Remaining work

- Prepare the clean-removal change for upstream review, followed by normal move.
  Recovery from an interrupted annex move is deferred.
  Git’s existing restriction on moving a checkout with an installed submodule also applies to plain repositories.
  The [nested workspace move scope](experiments/kenn-lifecycle/submodule-move-scope.md) describes the proposed Git change, its plain-Git reproducer and the checks for preserving local edits and annex data.
- Keep the independent DataLad named-source retrieval report available for human review.
  A successful result can be misleading when the named source lacks the requested file.
 
- On each deployment update, record the upstream bases and deployed commit IDs together.
  Rebase the series in the component fork and run each affected component’s regression.
  A patch can leave the series when the upstream version passes its regression without it.

## Reproduce the deployment

~~~sh
git clone --recurse-submodules https://github.com/leej3/kennio-with-annex-exploration.git
cd kennio-with-annex-exploration
sh experiments/kenn-lifecycle/candidates/replay.sh personal-lifecycle
~~~

The [candidate guide](experiments/kenn-lifecycle/candidates/README.md) gives the upstream bases and component-specific replay commands.
The [deployment guide](deployment/README.md) describes the dataset workflow, and the [verification record](deployment/checks.md) identifies which workflows were exercised.
Raw builds and disposable test datasets go under ignored `results/local/`.
