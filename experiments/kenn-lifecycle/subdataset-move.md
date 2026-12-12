# Move a worktree with installed DataLad subdatasets

Git commit `d1ddb1528a2263512f45745e14b0fc8caf77175c` adds same-filesystem moves for linked worktrees with installed subdatasets.
The patch applies to the previous deployment, `bb90f18d64328bb29f218c869058fd07b3ab9009`.
It uses the index and HEAD to find installed children, including inactive children and children with staged gitlink deletions.
It checks each child's metadata ownership, preserves the form of its `.git` entry, and updates any paths that need to change.
The follow-up [root path fix](https://github.com/leej3/git/commit/5ad31eaa0eeb14bc7dcecf20d3d64934f4aa6583) updates absolute and relative `core.worktree` entries in the linked checkout’s own configuration and rejects a mismatched owner.
Local commits, edits and content stores move with the checkout.
The Git fork branch is `codex/subdataset-worktree-move`.
[Commit](https://github.com/leej3/git/commit/d1ddb1528a2263512f45745e14b0fc8caf77175c) · [Original scope](submodule-move-scope.md)

## Replay

Run from the research repository root.
Use the project’s pinned Pixi environment and the same macOS compiler and SDK as the [candidate replay](candidates/README.md).
The replay builds the pinned commit in a fresh source copy, runs Git’s move, removal, submodule and repair checks, and verifies a private DataLad fixture with the same binary.

~~~sh
git submodule update --init components/git
sh experiments/kenn-lifecycle/candidates/replay.sh git-subdataset-move
~~~

Set `KENN_PATCHED_GIT` to the absolute path printed by the replay and `KENN_PATCHED_FORGE` to the absolute path printed by the [Forge workspace build](candidates/build-forge.sh).
With the [Playwright prerequisites](README.md#personal-forge-build-in-playwright), run:

~~~sh
KENN_NESTED_MOVE=1 npx --no-install playwright test forge-move
~~~

To check Ghosthub, supply the installed app and a short, empty socket directory on the work disk.
Open **Projects → main → linked** in **Ghosthub Nested Move**.
If Ghosthub still shows **Loading workspaces**, refresh with **⌘R**.
The verifier checks that the selected terminal starts in the relocated directory and then closes the disposable app.

~~~sh
socket_dir=$(mktemp -d /Volumes/work-code/workspaces/nested.XXXXXX)
pixi run --locked python experiments/kenn-lifecycle/ghosthub/nested-move.py \
  --git "$KENN_PATCHED_GIT" --app /Applications/Ghosthub.app \
  --socket-dir "$socket_dir"
~~~

## Results

| Check | Observed result |
| --- | --- |
| Git | All 46 move and removal cases and all 26 repair cases passed. The submodule suite passed 10 cases with one existing expected failure. An unwritable config and a simulated write failure after one metadata update both returned the checkout to its original path with its local edits. |
| DataLad and git-annex | The linked root, gitfile child, symlink grandchild and embedded `.git` directory survived the move to a deeper path and back. The uninstalled sibling stayed absent. Git state matched before and after. The same locked sole-copy payload and edited unlocked bytes were readable before any annex command. The missing key stayed absent and the sibling checkout retained access to shared content. |
| Forge | The Forge .12 disposable workspace kept its ID after re-registration and browser reload. The tmux pane ID and process ID matched before and after the move. The original pane read the grandchild's unlocked edit at the new location. |
| Ghosthub | The installed 0.15.0 app build 442 showed the `linked` branch in the disposable registry. Selecting it opened a terminal whose working directory matched the moved path. |

[Machine-readable results](results/subdataset-move.json)

## Interrupted moves

The rollback checks cover errors Git can handle while it is still running.
After a simulated interruption immediately after the directory rename, the deployed repair code refused the annex directory symlink.
Renaming the checkout back restored the original Git and annex state.
The plain Git baseline reproducer shows a different limit.
Repair reconnects the parent but leaves a child's relative Git pointer broken.
The candidate leaves crash recovery, movement between filesystems, and subdatasets with their own linked worktrees outside its scope.
[Plain Git baseline reproducer](submodule-move.sh)
