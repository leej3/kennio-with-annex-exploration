# Kennio with DataLad, git-annex and Git submodules

Can you take a task from Kata, work on it in a Kenn workspace, review the change and keep its results when the repository contains scientific data?
This repository records the working personal deployment, the bugs found along that path, and how to reproduce the fixes.
Start with the [daily-use guide](deployment/README.md) to use the stack or the [deployment checks](deployment/checks.md) to see what ran.

**Deployment status on December 10.** The Debian hub is ready.
The regular Ghosthub app and shell kwt passed their Mac workspace tests.
The Mac Forge service is running the same .10 build as the hub and is waiting for macOS permission to read the removable work disk.
The Forge behaviors below passed in an isolated browser test.
The [deployment checks](deployment/checks.md) record which tests reached the enrolled machines.

## What a workspace should do

Forge gives a task, branch or pull request its own checkout and can start a terminal or coding agent there. kwt manages linked Git worktrees.
Ghosthub gives those worktrees a native terminal on the Mac.
Returning to an existing workspace resumes its work.
Creating a new workspace starts from a saved revision and gives the new task its own working files.
RoboRev reviews Git changes, Kata tracks the task, and Docbank stores versions of the documents you choose to keep.
[Forge overview](https://forge.kenn.io/)

An annex changes what Git records.
A commit can name a file whose bytes live in a separate content store.
A submodule entry names a commit in another repository.
A DataLad project can use both mechanisms at once.
The tests below ask whether Kenn preserves the ordinary workspace workflow and still respects those two facts.

| When you… | What to expect with scientific repositories |
| --- | --- |
| Start a task from a local dataset | A task branch gets its own checkout. A locked or unlocked annex file already on the work disk is readable when the workspace opens. A fresh managed clone knows which files the commit names and waits for you to retrieve any missing bytes. [kwt creation patch](experiments/kenn-lifecycle/candidates/kwt-annex-create.patch) |
| Open a subdataset, edit it and save | The parent selects a particular child commit. Install the child you need with `datalad get -n child`, then get the files you need. Ordinary `git add` and `datalad save` both record edits to unlocked annex files. Save the child and record its new revision in the parent. A second task starts from what the parent recorded. An unfinished edit belongs to the first checkout and stays there when you resume it. [Ordinary Git and DataLad results](experiments/kenn-lifecycle/results/scientific-workflows.json) · [Workflow guide](deployment/README.md#use-a-scientific-workspace) |
| Review a change or retain an output | RoboRev can review the parent commit and the child commit range. The parent diff shows the change in child revision. The child diff contains the file edits. A Kata attachment sends the selected file's available bytes to Docbank. For a standalone Docbank import, fetch the document you want and copy it with `cp -L` so the importer receives a regular file. [Review and import examples](experiments/kenn-lifecycle/documents-and-reviews.md) |
| Return to a project or terminal | Forge and Ghosthub should recognize the existing worktree and its session through git-annex's verified `.git` symlink. Re-registering a moved checkout preserves the Forge record. A different checkout at the old path must never inherit its pane. [Forge regressions](experiments/kenn-lifecycle/candidates/forge-registration.patch) · [native app replay](experiments/kenn-lifecycle/ghosthub/) |
| Move a checkout | Patched Git moves a linked annex checkout with the ordinary command. Its branch, editable files and locally available data follow it. Recovery after an interrupted annex move is deferred. Upstream Git refuses to move a linked checkout containing an installed submodule, including a plain Git child. This restriction also applies to the deployed Git. [Plain Git reproducer](experiments/kenn-lifecycle/submodule-move.sh) · [Git’s worktree manual](https://git-scm.com/docs/git-worktree) |
| Delete a finished Forge workspace | Delete removes the managed checkout, its installed children and its terminal sessions when the child work is recoverable. The main source repository stays in place. If the initial check finds unsaved child work or a sole data copy, you can finish or save it in the same terminal. Ignored files are discarded just as in an ordinary Git checkout. A genuinely untracked file blocks normal Delete. Forge also cleans up branches it created. Merge or push the workspace commits you intend to keep before deleting it. [Daily guide](deployment/README.md#delete-a-finished-workspace) |

The first Git change for upstream is small in scope.
With stock Git, a perfectly clean annex worktree can fail ordinary removal because git-annex represents its `.git` entry as a symlink to the checkout’s administrative directory.
The candidate verifies both ends of that link, then applies the usual Git checks.
Removing one checkout preserves the saved branch, the other checkout’s file and the shared annex object with its original permissions.
A separate Git proposal fixes a case in ordinary repositories where hiding untracked files from `git status` also lets removal delete them.
The personal Git includes both changes.
[Matching DataLad report](https://github.com/datalad/datalad/issues/7763) · [Matching git-annex report](https://git-annex.branchable.com/bugs/git_worktree_remove_fails/) · [Untracked-files proposal](https://github.com/gitgitgadget/git/pull/2354) · [Matched results](experiments/kenn-lifecycle/results/git-removal-matrix.json)

Provider-managed checkouts take a different path through Forge.
A new managed clone starts with Git history and no annex payload.
Forge previously exposed the bare clone's settings to its linked checkout, so an explicit fetch could leave the file unreadable.
The patch gives the checkout its own working-tree setting.
The regression fetches the actual bytes from a private source and verifies that the managed clone remains bare.
[Fix and provider-workspace regression](experiments/kenn-lifecycle/candidates/forge-managed-clone-annex.patch)

The deployed stack has one Forge hub, one Mac workspace host, one Ghosthub installation and one Kata attachment vault.
Ordinary Git and scientific projects use the same commands and services.
The [deployment record](deployment/checks.md) identifies the tested entry points and the limits of the evidence.

## Reproduce or review a change

~~~sh
git clone --recurse-submodules https://github.com/leej3/kennio-with-annex-exploration.git
cd kennio-with-annex-exploration
sh experiments/kenn-lifecycle/candidates/replay.sh personal-lifecycle
~~~

The [candidate guide](experiments/kenn-lifecycle/candidates/README.md) maps the Git, kwt, Forge and Ghosthub forks to upstream commits, overlays and native regressions.
The [integration guide](experiments/kenn-lifecycle/README.md) covers disposable workspaces and browser tests.
Maintainers can run a single component's regression independently.

The current scientific environment targets Apple Silicon on macOS 15 or later.
Pixi locks DataLad and git-annex.
The deployment builds the patched Git separately.
Synthetic datasets, builds and raw output live under ignored `results/local/`.
The repository tracks the scripts, small results and source revisions.
