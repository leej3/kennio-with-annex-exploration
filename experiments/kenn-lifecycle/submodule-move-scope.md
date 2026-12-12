# Move a linked workspace with installed DataLad subdatasets

Proposed feature for the personal Git fork.
Starting from a linked workspace on the work disk, `git worktree move -- "$old" "$new"` should relocate that same checkout and its installed children in one command.
Someone editing an unlocked annex file in a grandchild should be able to open it at the new path and keep working, even offline and before saving anything.

## Why the move fails today

The earlier Git build (`bb90f18d64`) accepts an annex worktree’s top-level `.git` symlink but refuses a move with an installed child.
The plain-Git reproducer also shows why removing that check is insufficient.
After moving the parent one directory deeper by hand and repairing it, Git recognizes the parent but cannot find the child’s repository.
Moving back and repairing the parent makes the original child edit accessible again.
[Reproducer](submodule-move.sh) · [Current move code](../../components/git/builtin/worktree.c) · [Git worktree manual](https://git-scm.com/docs/git-worktree)

The earlier work-code migration copied repository families between volumes and compared checkout state and annex objects before retiring the source.
Its path-repair script maps an old absolute prefix to a new one.
Here the main checkout and its shared metadata can stay put while the linked workspace moves to another depth.
Each installed child needs its own paths checked in both directions.

## What the Git patch needs to handle

| Child layout observed in the fixtures | What must work at the new path |
| --- | --- |
| A DataLad-installed child keeps a real `.git` directory inside its checkout. | Move it with the child. Preserve its history, index and local annex store. |
| A child installed by Git has a text `.git` file pointing to metadata stored by its parent. | Recalculate the pointer and the return path from that metadata (`core.worktree`) when their relative locations change. |
| An initialized annex child can use a `.git` directory symlink to that external metadata. | Preserve the symlink form and its target identity. A locked file can reach its bytes through `.git/annex/objects`. |

Start with the [Git child fixture](submodule-move.sh), [annex child fixture](submodule-annex-info.sh) and [DataLad workflow](scientific-workflows.py).
Git’s [`connect_work_tree_and_git_dir` helper](../../components/git/dir.c) already computes relative paths in both directions.
It writes a text gitfile and skips some inactive children.
Inspect each installed checkout at its original path before renaming anything.
A child’s name can differ from its path.
Leave uninstalled children uninstalled, including ones with retained administrative metadata.

## How to prove it works

1. Use fresh private fixtures.
   Start with ordinary Git, then a linked annex workspace with a child, an installed grandchild and an uninstalled sibling.
   Exercise all three layouts above, including a mixed tree.
   Keep another checkout open against the shared repository.
   Move the workspace deeper and back, with ordinary and relative worktree links.
2. At every installed level, compare the branch or detached HEAD, commit, parent’s recorded child revision, staged entries and unstaged bytes before and after.
   Give one file different staged and working contents.
   Include a child with a local-only commit, an ignored output, an untracked file and a populated child marked inactive.
   Verify that the move preserves any edits to `.gitmodules` and does not stage new ones.
   Verify Git commands from inside each moved directory resolve to that checkout.
3. Include locked content whose only copy is local, an edited unlocked file and an intentionally absent key.
   Read and hash the available files immediately after the move, before running any annex command that could fix them.
   Verify the same keys, local availability, annex UUID and object permissions.
   The sibling checkout must still read its shared payload.
   Run without network access.
4. Identify the owning checkout before editing any pointer or config.
   Exercise a mismatched link, a genuinely unwritable metadata directory, a destination conflict and a late metadata-write failure.
   An ordinary failure must preserve usable source state or have an exercised recovery procedure that restores it without losing edits.
   Preserve Git’s existing lock and force rules.
   Run the existing move, repair and removal suites.
5. After the Git checks pass, exercise the deployed workflow in a disposable Forge workspace.
   Re-register the moved path, confirm the same workspace ID and live terminal, open a grandchild annex file through Forge and check that Ghosthub shows the new location.
   [Registration workflow](../../deployment/README.md#use-a-scientific-workspace) · [Existing browser check](forge-move.spec.mjs)

## Implementation boundary

The first patch targets **linked worktrees on one filesystem**.
Local edits at any level must travel with the checkout.
Git can rename the existing directory without copying data or checking out a revision.
First demonstrate the change with Git’s own tests, then run the private DataLad and git-annex cases against the same binary.
Keep installation and deletion behavior independent.

Moving a main checkout or transferring a repository family to another volume is a separate operation.
The latter needs a verified copy before deleting the source, as in the work-code migration.
Test a child with linked checkouts outside the moved tree.
If Git cannot establish which checkout owns each connection, it should name the child and refuse before moving anything.
For a process killed mid-move, characterize what stock `git worktree repair` can recover before proposing additional recovery machinery.
