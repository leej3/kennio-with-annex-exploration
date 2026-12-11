# Use Kenn with a DataLad dataset

<a id="use-a-scientific-workspace"></a>

## Open a dataset workspace

**Start from the appropriate source.** A local project starts from the registered checkout.
When you want access to content already on the work disk, register the local dataset and start from it.
A provider PR or issue can reuse a validated local base.
When Forge fetches a separate managed clone, that clone needs a reachable source for its annex content and submodules.
Git hosting alone guarantees neither.
The checkout's branch name and clean Git status tell you which code is selected.
Read the relevant file or use DataLad's content reporting when you need to know whether its bytes are available.

**Start another task or resume the current one.** A new linked checkout is independent.
It shares Git history with the main repository and, for a local initialized annex, can read content already in the shared annex store.
The patched kwt prepares that access before it opens the checkout.
Locked annex files point to the shared data.
Unlocked files let you edit those bytes directly.
When kwt opens a task branch, it prepares both forms and enables the installed git-annex filter.
Even on a saved branch, a locally available unlocked file opens with its actual contents.
A fresh managed clone initializes its own private annex and waits for you to request missing content.
Resume the existing workspace to continue an uncommitted edit or an existing terminal.

**Work in the child revision the project specifies.** A DataLad subdataset is a Git submodule.
Each fresh parent checkout records the child revision, and you can install that child and retrieve just the files needed for this task.
A private source may hold a file without advertising its location.
You can request it with `datalad get -s origin <path>`.
Verify that the file opens before starting analysis.
In a fixture where that origin also lacked the bytes, DataLad 1.8.0 returned success for this command despite the missing file.
The same request without `-s origin` correctly returned an error.
We reproduced the false success with upstream DataLad in an ordinary clone outside Kenn.

~~~sh
datalad get -n child
datalad get child/data/measurement.tsv
# After editing the file in child, save the child, then record its revision.
(cd child && datalad save -m "Update the measurement" data/measurement.tsv)
datalad save -m "Record the updated measurement dataset" child
git status --short
~~~

For an unlocked annex file, ordinary `git add` now stores the edited contents in the annex and stages the new reference in Git.
You can also use `datalad save`.
Open a checkout made with the previous personal build once through `kwt open` to apply the same setup.
The migration test preserved edits staged in the Git index and further edits made in the working directory.

**Review code and retain data at the right level.** Review the parent commit to check which child revision it selects.
Start a separate RoboRev review inside the child for the change between its old and new revisions.
Retrieve a locked annex report first, then attach its checkout filename through Kata.
Docbank skips symlinks when importing a directory.
For a standalone import, fetch the document you selected, copy it with `cp -L` into a staging directory, then import the regular file.
[Commands and observed results](../experiments/kenn-lifecycle/documents-and-reviews.md)

**Move a workspace only when its location must change.** From the main checkout, run `git worktree move -- "$old" "$new"` and then `kenn-register-worktree "$new"` for a registered Forge project.
Refresh Ghosthub.
If the command is interrupted, keep both locations and the shared Git directory intact.
The installed Git retains its standard repair command.
Automatic recovery for an interrupted annex move needs additional changes and is deferred.
[Recovery assessment](../experiments/kenn-lifecycle/candidates/README.md#personal-git-and-kwt-deployment) Git itself refuses an in-place move with a populated submodule, including an ordinary Git child.
The annex move patch retains upstream's check.
In a disposable ordinary Git repository, moving the directory one level deeper and repairing the parent left the child's relative Git metadata path pointing to the wrong directory.
A recursive move feature would need to update those paths and preserve child state through an interrupted move.
[Plain Git reproducer](../experiments/kenn-lifecycle/submodule-move.sh) · [Git worktree documentation](https://git-scm.com/docs/git-worktree#_bugs) A second checkout is appropriate when you actually want a second task based on saved work.
It leaves the original directory, unsaved child edits and terminal in place.

## Delete a finished workspace

When you choose **Delete workspace** in Forge, you are retiring the task checkout that Forge created.
Its source repository, other checkouts and their files stay where they are.
Forge stops the workspace’s terminal sessions and removes its directory, including installed child checkouts.
For a checkout that you registered as external, Forge removes the workspace record and closes its sessions while leaving your directory in place.

Forge can also delete the local branch it created for the workspace.
An ordinary Git commit saves your change on that branch, so merge it or push it first if the branch is its only name.
This behavior comes from the official Forge cleanup code and also applies to plain Git projects.
[Forge cleanup implementation](https://github.com/kenn-io/forge/blob/81d62533e831950e0f2fd824a74daf3811eb9e5e/internal/workspace/manager.go)

Ignored output follows ordinary Git removal rules.
For example, an ignored `build.log` disappears with the checkout.
A new file that is neither tracked nor ignored blocks normal removal.
Both rules apply to ordinary Git repositories and annexes.
The installed Git also protects untracked files when `status.showUntrackedFiles=no` hides them from your normal status display.
[Stock and installed Git comparison](../experiments/kenn-lifecycle/results/git-removal-matrix.json)

In the personal build, normal Delete checks the installed children before it closes the shell.
It looks for edits, local-only commits and annex files whose only confirmed copy is about to go away.
A refusal at this check leaves the checkout and terminal open.
Forge checks again before removing the files in case another process changed them.
With no installed child, normal Delete uses ordinary Git removal.
With a verified, recoverable installed child, Forge supplies the force flag Git requires to retire the directory tree.
That path still requires a clean workspace, a matching ownership record and the child recovery checks.
**Force delete workspace** is the separate choice for discarding local work.

Git history and data can live in different places.
The browser test verified the child's commits at a Git source and its bytes on a separate directory special remote.
The Delete check currently recognizes ordinary Git remotes and verified, unencrypted, unchunked directory special remotes.
A project whose only data copy is on another kind of special remote can still use the workspace, but normal Delete may refuse because it cannot confirm that copy.

Ghosthub’s **Remove Worktree** and ordinary `git worktree remove` operate on the linked checkout.
They preserve its branch.
Both still refuse ordinary removal of a checkout containing an installed submodule.
The recursive Delete described above is a Forge action.

## Build and verification

Use the [component inventory and replay instructions](../experiments/kenn-lifecycle/candidates/README.md) to rebuild the stack and the [deployment history](checks.md) to compare results.
