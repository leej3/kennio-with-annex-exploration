# Kennio with DataLad, git-annex and Git submodules

Can you take a task from Kata, work on it in a Kenn workspace, review the change and keep its results when the repository contains scientific data?
This repository records the working personal deployment, the bugs found along that path, and how to reproduce the fixes.
Start with the [daily-use guide](deployment/README.md) to use the stack or the [deployment checks](deployment/checks.md) to see what ran.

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
| Start a task from a local dataset | A task branch gets its own checkout. A locked annex file whose content is already in the local annex should be readable as soon as the workspace opens. kwt previously reported success with a broken link. Its creation fix prepares the linked checkout before launch. For files committed in unlocked form or missing content, follow the [daily guide](deployment/README.md#use-a-scientific-workspace). [kwt creation patch](experiments/kenn-lifecycle/candidates/kwt-annex-create.patch) |
| Open a subdataset, edit it and save | The parent selects a particular child commit. Install the child you need with `datalad get -n child`, then get the files you need. Use `datalad save` for annex edits, including unlocked files on branches where kwt disables Git filters. Save the child and record its new revision in the parent. A second task starts from what the parent recorded. An unfinished edit belongs to the first checkout and stays there when you resume it. [Ordinary Git and DataLad results](experiments/kenn-lifecycle/results/scientific-workflows.json) · [Workflow guide](deployment/README.md#use-a-scientific-workspace) |
| Review a change or retain an output | RoboRev can review the parent commit and the child commit range. The parent diff shows the change in child revision. The child diff contains the file edits. A Kata attachment sends the selected file's available bytes to Docbank. Its standalone CLI handles locked annex symlinks differently. [Review and import examples](experiments/kenn-lifecycle/documents-and-reviews.md) |
| Return to a project or terminal | Forge and Ghosthub should recognize the existing worktree and its session through git-annex's verified `.git` symlink. Re-registering a moved checkout preserves the Forge record. A different checkout at the old path must never inherit its pane. [Forge regressions](experiments/kenn-lifecycle/candidates/forge-registration.patch) · [native app replay](experiments/kenn-lifecycle/ghosthub/) |
| Move or retire a checkout | Patched Git can move and repair a linked annex checkout and refuses ordinary removal when it would discard untracked or ignored files. The ordinary Forge Delete action now checks for populated submodules before touching the terminal or files. Git also refuses to move a linked worktree containing a populated submodule. To continue unfinished work, reopen the original path. To start an independent task, create another checkout at the saved revision and install the child there. [Git worktree manual](https://git-scm.com/docs/git-worktree) · [recorded checks](experiments/kenn-lifecycle/results/workstation-lifecycle.json) |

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
