# Use the personal Kenn stack

Open the Forge hub for synced repositories, tasks and pull requests.
New workspaces default to **Mac work-code**.
For a local project registered on the Mac, select **Mac work-code** in the hub host menu, then open **Workspaces → New workspace**.
Each host lists its own local projects.
Use the same entry point for ordinary Git, annexes and DataLad projects.

| To do this | Use |
| --- | --- |
| Find or resume work | Open Kata and select **All open**. **Kenn workflow migration** links the deployment and its separate upstreaming task. In the Mac shell, `kata list --all` and `kata --project kenn-migration show exhq` use the same Debian service. |
| Work on a local scientific project | Choose the Mac host in Forge, then **New workspace → Repository → Filter repositories**. **Kennio reproducibility** is the research project. Add a dataset's main checkout as a local project when you choose to use it. |
| Work in a native terminal | Open **Ghosthub** in Applications. Select a worktree to resume it or use **New Worktree** for a new task branch. The app and the shell share the same kwt helper and project list. [Select a private dataset](../experiments/kenn-lifecycle/ghosthub/README.md#select-a-private-dataset) |
| Review a commit | Run `roborev review HEAD --wait` in the checkout. Open the Mac's [review dashboard](http://127.0.0.1:7374/) or inspect the job in Forge on the Mac. |
| Keep a report with a task | Add an attachment in Kata, or run `kata --project <project> docbank attachments add <task> <path>` on the Mac. Run `kenn-docbank-web <kata-ssh-host>` to open the same vault in the Docbank browser. On Debian, `docbank document tree /` browses that vault. |

## Use a scientific workspace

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
A payload that is absent needs an available source.
If an existing branch recorded its annex file in unlocked form, kwt’s initial checkout can show the pointer text.
After reviewing that path, run `git -c 'filter.annex.process=git-annex filter-process' annex fix -- path/to/file` to materialize its resident bytes.
The replay checked the file contents, index and clean status after this command.
Resume the existing workspace to continue an uncommitted edit or an existing terminal.

**Work in the child revision the project specifies.** A DataLad subdataset is a Git submodule.
Each fresh parent checkout records the child revision, and you can install that child and retrieve just the files needed for this task.
A private source may hold a file without advertising its location.
You can request it with `datalad get -s origin <path>`.
Verify that the file opens before starting analysis.
In a fixture where that origin also lacked the bytes, DataLad 1.8.0 returned success for this command despite the missing file.
An unqualified `datalad get <path>` reported the missing content correctly.

~~~sh
datalad get -n child
datalad get child/data/measurement.tsv
# After editing the file in child, save the child, then record its revision.
(cd child && datalad save -m "Update the measurement" data/measurement.tsv)
datalad save -m "Record the updated measurement dataset" child
git status --short
~~~

For an unlocked annex file in a kwt checkout of an existing branch, use `datalad save` to record changes. kwt disables Git filters when it checks out an existing branch for review.
Those filters stay disabled after `kwt open`.
Plain `git add` in that state can stage the file's full contents in Git.
The fixture verified that `datalad save` stored the edited bytes in the annex and committed the new key.

**Review code and retain data at the right level.** Review the parent commit to check which child revision it selects.
Start a separate RoboRev review inside the child for the change between its old and new revisions.
Retrieve a locked annex report first, then attach its checkout filename through Kata.
The Docbank standalone CLI skips symlinks during import.
The replay includes a single-file importer for the saved annex object.
[Commands and observed results](../experiments/kenn-lifecycle/documents-and-reviews.md)

**Move a workspace only when its location must change.** From the main checkout, run `git worktree move -- "$old" "$new"` and then `kenn-register-worktree "$new"` for a registered Forge project.
Refresh Ghosthub.
If a supported move was interrupted after the directory moved and the old path is vacant, run `git worktree repair "$new"` and verify its branch, contents and session.
Git refuses an in-place move with a populated submodule.
A second checkout is appropriate when you actually want a second task based on saved work.
It leaves the original directory, unsaved child edits and terminal in place.
For retirement, save your work and use ordinary removal, resolving any refusal in the existing checkout.

## Rebuild the fleet

This deployment upgrades an enrolled Debian x86-64 Forge hub and an Apple Silicon Mac spoke.
The Mac holds project worktrees, tmux sessions and RoboRev.
Debian holds provider sync, Kata and the Docbank attachment vault.
Keep the existing fleet origins, login credentials, provider configuration and Kata service directory.
The Mac uses a mounted work disk.

### Mac tools

Use the repository root, a C toolchain, Make, Go, Pixi, Node/npm and tmux. The native app has additional Xcode and Zig requirements in its [installation guide](../experiments/kenn-lifecycle/ghosthub/README.md).
Put `~/.local/bin` before other Git installations in the interactive shell.

~~~sh
git submodule update --init
sh deployment/git-macos.sh
sh experiments/kenn-lifecycle/candidates/build-forge.sh
~~~

Install the normal Ghosthub application and replace the shell kwt launchers using the [native installer](../experiments/kenn-lifecycle/ghosthub/README.md).
The existing registry, names and placement rules carry forward.
The Git installer selects patched Git and the locked git-annex and DataLad in the shell.
It carries forward Homebrew Git's system settings and installs the macOS credential helper.
Keep this checkout and its Pixi environment at a persistent path.
For daily work, use the normal shell commands.
The replay scripts also use Pixi’s stock Git as a release control and pass the candidate Git explicitly when testing a patch.

Set `forge_binary` to the built Mac binary and `services` to the existing directory on the work disk.
Run as the user who owns the enrolled spoke.

~~~sh
python3 deployment/forge-macos.py --binary "$forge_binary" --storage "$services/forge-mac"
install -m 755 deployment/register-worktree.py "$HOME/.local/bin/kenn-register-worktree"
install -m 755 deployment/kenn-forge-macos "$HOME/.local/bin/kenn-forge"
python3 deployment/install-release.py roborev --cache results/local/downloads
python3 deployment/roborev-macos.py "$services/roborev"
install -m 755 deployment/docbank-web.py "$HOME/.local/bin/kenn-docbank-web"
~~~

The spoke installer backs up the existing database and launch configuration, preserves its enrollment, checks the work disk, relocates its managed Git storage and retires the earlier isolated service.
Use the normal Kata CLI with a catalog entry for the Debian daemon and your own authenticated account.
The Mac registers worktrees against this same spoke.

### Debian hub, Kata and Docbank

Build a Linux amd64 Forge executable from the same prepared Forge source tree and patched kwt used for the Mac.
From the Forge build directory printed by the build script, run the following.
Copy the binary and the hub installer to the service owner and pass the SHA-256 recorded on the build host.

~~~sh
version=$("$build_directory/kenn-forge" version | awk '{print $2}')
cd "$build_directory/forge"
revision=$(git rev-parse HEAD)
GOOS=linux GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -mod=mod -modfile=candidate.mod \
    -ldflags="-s -w -X main.version=$version -X main.commit=$revision" \
    -o ../kenn-forge-linux-amd64 ./cmd/kenn-forge
shasum -a 256 ../kenn-forge-linux-amd64
~~~

On Debian, supply the existing spoke's private HTTPS origin, the build version and the verified digest.

~~~sh
python3 deployment/forge-hub-linux.py ./kenn-forge-linux-amd64 \
    --version "$version" --sha256 "$digest" --target "$mac_spoke_origin"
python3 deployment/install-release.py docbank --cache "$HOME/.cache/kenn-releases"
KATA_HOME="$kata_service_home" sh deployment/docbank-kata-linux.sh
systemctl --user is-active kenn-forge kenn-kata kenn-docbank
~~~

The hub installer snapshots its database, enrollment and config, installs a systemd override for the binary and sets the default execution target to the enrolled Mac.
It preserves the provider sync configuration.
The Docbank installer points Kata and the service owner's CLI at the same private vault.
Keep attachments there that are appropriate for Kata users.
[Kata attachment guide](https://github.com/kenn-io/kata/blob/v0.26.0/docs/guide/attachments.md)

## Verify or recover

Check both Forge `/healthz` endpoints for the same version, open **New workspace** on the Mac, and verify a task resolves in Kata.
Run `git --exec-path`, `git annex version --raw`, `datalad --version`, `kwt version` and `roborev daemon status` on the Mac.
The [deployment checks](checks.md) include the fixture commands and the live service tests.

For Forge rollback, stop its service and use the saved database, launch configuration and binary from the same upgrade.
The Mac installer prints its backup directory.
The hub snapshots live under the service owner's `~/.local/state/kenn-forge-backups`.
Preserve later user work before restoring a snapshot.
Ghosthub has a separate application and launcher backup.
Back up the Debian Docbank vault before changing or retiring the Kata attachment service.
[Docbank backup guide](https://github.com/kenn-io/docbank/blob/v0.20.0/docs/usage/backup.md)
