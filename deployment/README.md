# Use the personal Kenn stack

Open the Forge hub for synced repositories, tasks and pull requests.
Open a PR or file link directly from Kata.
If your hub session has expired, Forge asks you to sign in on that page.
Use the saved Forge hub credential in your password manager and select **Sign in**.
Forge opens the requested page in the same tab, including any linked section.
The browser session lasts up to 24 hours.
On the enrolled Mac, **Kenn Forge Sign In** in Spotlight and `kenn-forge-web '<Forge hub URL>'` also open Safari through the Mac’s fleet enrollment.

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
The installer copies the locked manifests to a versioned directory under `/Volumes/work-code/workspaces/toolchains/kenn-annex` and installs the runtime there.
Moving the research repository afterward leaves the daily commands usable.
For daily work, use the normal shell commands.
The replay scripts also use Pixi’s stock Git as a release control and pass the candidate Git explicitly when testing a patch.

Set `forge_binary` to the built Mac binary and `services` to the existing directory on the work disk.
Run as the user who owns the enrolled spoke.

~~~sh
python3 deployment/forge-macos.py --binary "$forge_binary" --storage "$services/forge-mac" --startup-timeout 900
install -m 755 deployment/register-worktree.py "$HOME/.local/bin/kenn-register-worktree"
install -m 755 deployment/kenn-forge-macos "$HOME/.local/bin/kenn-forge"
install -m 755 deployment/forge-web-macos.py "$HOME/.local/bin/kenn-forge-web"
mkdir -p "$HOME/Applications"
osacompile -o "$HOME/Applications/Kenn Forge Sign In.app" deployment/forge-sign-in.applescript
python3 deployment/install-release.py roborev --cache results/local/downloads
python3 deployment/roborev-macos.py "$services/roborev"
install -m 755 deployment/docbank-web.py "$HOME/.local/bin/kenn-docbank-web"
~~~

The spoke installer backs up the existing database and launch configuration, preserves its enrollment, checks the work disk, relocates its managed Git storage and retires the earlier isolated service.
A rebuilt Forge executable can trigger a new macOS request to access removable volumes.
Choose **Allow** for kenn-forge when installing on this Mac.
Until it has access to work-code, Forge can listen on its port while reporting that it is still starting.
The installer waits for the new version to report healthy and restores its backup if startup times out.
For this rollout the previous binary also stalled on the work disk after rollback.
We used `--keep-pending-volume-approval` on the final installation so the normal service can finish starting after approval.
This option verifies the running executable, its listener and the recent macOS volume prompt, then reports the service as waiting.
Use `/healthz` to verify readiness.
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

Check each Forge host’s `/healthz` against its installed version, open **New workspace** on the Mac, and follow a Kata PR link in a signed-out browser to verify the hub’s sign-in and return to the PR.
Run `git --exec-path`, `git annex version --raw`, `datalad --version`, `kwt version` and `roborev daemon status` on the Mac.
The [deployment checks](checks.md) include the fixture commands and the live service tests.

For Forge rollback, stop its service and use the saved database, launch configuration and binary from the same upgrade.
The Mac installer prints its backup directory.
The hub snapshots live under the service owner's `~/.local/state/kenn-forge-backups`.
Preserve later user work before restoring a snapshot.
Ghosthub has a separate application and launcher backup.
Back up the Debian Docbank vault before changing or retiring the Kata attachment service.
[Docbank backup guide](https://github.com/kenn-io/docbank/blob/v0.20.0/docs/usage/backup.md)
