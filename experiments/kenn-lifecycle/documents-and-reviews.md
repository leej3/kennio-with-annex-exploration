# Import an annexed document and review a DataLad subdataset

These checks used Docbank 0.20.0 and RoboRev 0.78.0 on Apple Silicon macOS.
The [personal lifecycle replay](candidates/README.md#personal-git-and-kwt-deployment) creates the private fixture.
Set `fixture` to the final `kenn-annex-…` directory printed by that replay and use the release executables for `docbank` and `roborev`.

## Docbank

Docbank rejects an annexed file represented by a checkout symlink, even when the content is present.
Both `document add` on the file and a filtered import of its parent directory returned exit 1 with zero files added.
The [single-file importer](docbank-add-annex.py) looks up the selected annex key, obtains its local object path from git-annex, and stages a regular file with the checkout name.
The receipt includes the annex key.
The private staging directory is removed after the command.

~~~sh
export DOCBANK_HOME="$fixture/docbank-test-vault" DOCBANK_API_PORT=0
mkdir -p "$fixture/staging"
pixi run --locked python experiments/kenn-lifecycle/docbank-add-annex.py \
  "$fixture/submodule-worktree/payload.bin" --dest /reports \
  --stage-in "$fixture/staging" --docbank "$docbank"
"$docbank" document get /reports/payload.bin "$fixture/verified.bin" --json
cmp "$fixture/submodule-worktree/payload.bin" "$fixture/verified.bin"
"$docbank" daemon stop
~~~

Docbank returned all 39 bytes with SHA-256 `686c7b6cf51b35eb6934356df88cac6511c5ea0e6c3ed5d9849e3cd04b14e1bd`.
In a separate private clone with the same key and no local object, the importer returned exit 1 before creating a vault entry.
Use `datalad get` for the selected file first when its content is available from an authorized source.
The importer reads the recorded annex object.
Save an edited unlocked file first to import its new version.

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
