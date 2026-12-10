# Import an annexed document and review a DataLad subdataset

These checks used Docbank 0.20.0 and RoboRev 0.78.0 on Apple Silicon macOS.
The [personal lifecycle replay](candidates/README.md#personal-git-and-kwt-deployment) creates the private fixture.
Set `fixture` to the final `kenn-annex-…` directory printed by that replay and use the release executables for `docbank` and `roborev`.

## Docbank

Docbank's standalone importer skips symlinks.
This is useful when importing a directory that happens to contain links to other material.
A locked annex file is such a link.
Keep the dataset under DataLad and choose individual documents for Docbank when you need archival copies.

For a selected file, retrieve its bytes, copy it to a staging directory with `cp -L`, and import the resulting regular file.
Here `linked` is the disposable linked checkout printed by `reproduce.py --fixture-only`, `run` is a fresh experiment directory and `docbank` is the release executable.

~~~sh
export DOCBANK_HOME="$run/vault" DOCBANK_API_PORT=0
mkdir "$run/selected"
(cd "$linked" && datalad get payload.bin)
cp -L "$linked/payload.bin" "$run/selected/payload.bin"
"$docbank" document add "$run/selected/payload.bin" --dest /reports --json
"$docbank" document get /reports/payload.bin "$run/downloaded.bin" --json
cmp "$linked/payload.bin" "$run/downloaded.bin"
"$docbank" daemon stop
~~~

The downloaded file retained its name and all 39 bytes (SHA-256 `686c7b6cf51b35eb6934356df88cac6511c5ea0e6c3ed5d9849e3cd04b14e1bd`).
The earlier [single-file importer](docbank-add-annex.py) additionally records the saved annex key.
A Kata attachment offers another explicit choice when a report belongs with an issue.
[Attachment round trip](../../deployment/checks.md)

## RoboRev

The superproject commit advances the recorded child revision.
Review it to check which revision the parent selects.
To review the child's changes directly, run a second review in the installed child repository at the commit the parent records.

~~~sh
export ROBOREV_DATA_DIR="$fixture/roborev-local"
parent="$fixture/main"
child="$fixture/submodule-worktree/child"
pinned=$(git -C "$parent" rev-parse HEAD:child)
"$roborev" review --repo "$parent" --local --agent codex HEAD
"$roborev" review --repo "$child" --local --agent codex "$pinned"
~~~

Both local reviews completed.
With default Git diff settings the parent review prompt contained the two child commit IDs.
The reviewer used Git to inspect the installed child.
The second prompt contained the added line in `measurement.txt` directly.
This fixture advances the child by one commit.
For a longer update, review the full child range from the previously recorded revision through the new one.
