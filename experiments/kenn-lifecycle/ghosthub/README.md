# Ghosthub for local annex worktrees

Open **Ghosthub** from Applications, or run `open -a Ghosthub`.
The app and the shell’s `kwt` use the same patched helper and ordinary kwt project registry.
In the sidebar, expand **Projects** and select a linked branch to open its terminal.
Select a project and use **⌘⇧N** to create a branch and worktree.
To resume a saved branch that has no checkout, select the branch by name in that same sheet and choose **Create Worktree**.
Use the host’s existing placement rules for ordinary and annex repositories.
The private tests below run in separate disposable registries.

Use `git worktree move` with the patched Git to relocate a checkout.
Refresh Ghosthub with **⌘R** after the move.
To remove a clean linked checkout, choose **Remove Worktree…** in its row and verify the destination path in the confirmation.
Ordinary and annex checkouts follow the same rules.
A checkout containing only ignored files uses **Remove Worktree**, which discards those files.
An untracked file changes the confirmation button to **Force Remove Worktree**.
Cancel to keep it.
The branch, the main checkout's annex content, and the shared object permissions survive normal removal.
If a tmux session is live, the personal app asks you to stop it first.
Once you have saved your work, use **Kill Session…** to stop that session and retry removal.
The helper checks that the session is still absent under the worktree's generation lock.

## Select a private dataset

A dataset can be registered explicitly in kwt.
To use a particular dataset, start from its main checkout, check `git config --local --get annex.private` and inspect its `.kwt.toml`.
For an annex family at `…/annex/example.org/group/study`, these repository-local settings place new worktrees alongside `study`.

~~~toml
[worktree]
basedir = ".."

[naming]
template = "study={{.Branch}}"
~~~

Keep other repository-local settings when editing the file. kwt trusts regular files, so store this small configuration file directly in Git if you track it in the dataset.
Review the file, run `kwt config trust .`, and select this dataset explicitly with `kwt projects add "$PWD"`.
Open Ghosthub and refresh its project list.
Select **study** and use **⌘⇧N** to create a worktree under the configured annex family.
The default configuration continues to place other repositories according to their existing settings.

## Install the default app and CLI

Start from the research repository root on Apple Silicon macOS.
Build the scoped [Git candidate](../../../deployment/git-macos.sh) first.
The native build uses the Xcode, Metal, Zig, Go, uv, and tmux versions in the [candidate replay instructions](../candidates/README.md).
Add 7-Zip `7zz` with nested APFS support to PATH (`26.06` was used).
Set `DEVELOPER_DIR` and `LIBGHOSTTY_ZIG` as in that guide.
For an upgrade, quit Ghosthub and run `kwt daemon stop` before replacing the installed app.

~~~sh
git submodule update --init
app="/Applications/Ghosthub.app"
candidate_git="$HOME/.local/opt/kenn/compat/bin/git"
: "${backup:?Set backup to a new directory for the previous app and CLI}"
pixi run --locked python experiments/kenn-lifecycle/ghosthub/install.py \
  --git "$candidate_git" --destination "$app" --backup-dir "$backup" \
  --cli "$HOME/.local/bin/kwt" --cli "$HOME/go/bin/kwt"
~~~

Launch Ghosthub or run `kwt daemon start` to start the upgraded helper.
The installer verifies the Ghosthub 0.15.0 release image, builds the native executable and kwt from their pinned sources, signs the bundle locally, and verifies its signature.
The replacement retains the ordinary bundle identifier (`com.ghosthub`), preferences, app state (`~/.ghosthub`), terminal configuration (`~/.config/ghosthub`) and kwt configuration (`~/.config/kwt`).
Each CLI launcher calls the helper inside the installed application.
The helper selects the specified patched Git even from Finder.
Automatic Sparkle updates are disabled for this locally patched build.

An existing app is saved as `Ghosthub.zip` in the new backup directory.
The installer records the previous CLI files in `cli-originals.json`.
To roll back, quit Ghosthub, stop the kwt daemon, extract the saved application with `ditto -x -k` and restore the CLI files to the paths in that manifest.

The [kwt daemon patch](https://github.com/leej3/kwt/commit/a0ce042ec5711a081eeea7702d43b0242aec946b) preserves the workstation's existing behavior of starting the detached daemon in its own state directory.
The [kwt creation and open patch](https://github.com/leej3/kwt/commit/2c76418706613e99730925bab12ef2bdbd00ec08) makes locally available annex content readable in the checkout, including files committed in unlocked form.
After opening a saved branch, you can edit an unlocked file and use `git add` to stage its new annex key.
The [kwt removal patch](https://github.com/leej3/kwt/commit/cf2cdc7d6783f1539f4699defe8d6b11431ca78d) preserves local submodule repositories during session-guarded removal.
Global inventory uses Git's verified primary or linked classification for worktrees whose `.git` is a directory symlink.
Consumers can request an explicit check for ignored files on either layout.
The [native patch](https://github.com/leej3/ghosthub/commit/21b982d71b5936b6f55ffc43230d8887d2d64c1e) connects the app's local confirmation to kwt's session guard. tmux 3.8 can replace field-separating tabs with underscores when `LC_ALL=C`.
The [tmux discovery commit](https://github.com/leej3/ghosthub/commit/979bdb9ec6451ce0ec3c01ceb4e25305071d5ca6) requests UTF-8 output with `tmux -u` for structured session, pane and client discovery.
The user's environment keeps its locale.

## SSH workspace hosts

Ghosthub includes six patched kwt helpers under `Contents/Resources/KwtRemote`, covering macOS, Linux, and Windows on AMD64 and ARM64.
The installer cross-compiles each helper from the same patched kwt source used on the Mac.
The Git tree ID of those complete sources serves as the 40-character version expected by Ghosthub’s remote installation protocol.
The installer checks each binary’s OS and architecture and executes the Apple Silicon helper to verify the version handshake.

When you choose another workspace host, add it under **Settings → Hosts**.
On macOS or Linux, refresh its inventory.
On Windows, choose **Install Bundled kwt** explicitly.
Ghosthub selects the matching bundled helper, verifies its SHA-256 and reported version during upload, and installs it in a revision-specific directory.
Windows remote project mutations are unavailable in this release.
On a POSIX host, it uses `~/.ghosthub/helpers/kwt/<tree-id>/kwt`.
The local app’s Info.plist records the ID under `GhosthubRemoteKwtSourceRevision`.
The following commands show the installed pin and the six payload checksums.

~~~sh
/usr/libexec/PlistBuddy -c 'Print :GhosthubRemoteKwtSourceRevision' "$app/Contents/Info.plist"
shasum -a 256 "$app"/Contents/Resources/KwtRemote/*/kwt
~~~

Provide compatible Git, git-annex, DataLad and tmux on the selected host before working on an annex dataset there.
The tested native removal safeguard applies on the Mac.
On a remote host, save work and stop the session before removing its checkout.
The remote installer contract tests run locally.
A separate loopback OpenSSH replay transfers the bundled Apple Silicon helper to a disposable SSH endpoint, verifies its digest and version, and runs the same ordinary and private-annex CLI cases there.
The SSH client pins the ephemeral server key and authenticates with a dedicated key for the fixture.
The test removes both keys when it exits.

In the Linux SSH test, the packaged AMD64 helper created an ordinary checkout and reported changes.
Its process guard stopped removal because the SSH user could not inspect every same-user process's working directory.
[Linux SSH results](../results/ghosthub-linux-ssh.json)

## Replay the installed application

Quit Ghosthub before the GUI checks so the fixture can start the installed binary with an empty registry.
Each command creates a fresh private DataLad fixture under `results/local/`.
The tmux clients use a short private socket directory for named and absolute-socket lookups.
Each fixture receives new checkout generations and synthetic content.

~~~sh
check=experiments/kenn-lifecycle/ghosthub/check.py
pixi run --locked python "$check" --app "$app" --git "$candidate_git"
pixi run --locked python "$check" --app "$app" --git "$candidate_git" --ui
pixi run --locked python "$check" --app "$app" --git "$candidate_git" --ui-open
pixi run --locked python "$check" --app "$app" --git "$candidate_git" --ui-create
pixi run --locked python "$check" --app "$app" --git "$candidate_git" --ui-existing
~~~

The first command checks the moved annex checkout, dirty and ignored files, clean removal, an ordinary DataLad worktree, and a populated subdataset.
For `--ui`, expand **Projects → main**, remove **linked** through its confirmation sheet, and quit.
For `--ui-open`, open **linked** in its terminal, request removal with the terminal running, dismiss the refusal, and quit.
The native refusal identifies the running tmux session.
The verifier independently asks kwt to remove the worktree on the condition that this session is absent and checks that the session, its working directory, and the ignored scratch file survive.
For `--ui-create`, select **main**, press **⌘⇧N**, enter `native-check`, choose **Create Branch**, and quit after the terminal opens.
For `--ui-existing`, select **main**, press **⌘⇧N**, select the local branch `native-saved`, and choose **Create Worktree**.
Quit once the branch has a terminal window.
Both creation checks verify the private tmux pane and read the locked payload and stored unlocked measurement before running an annex command.
Each then edits the measurement, runs ordinary `git add`, and compares the staged pointer to the SHA-256 of the new bytes.
Use **⌘R** if the initial inventory still shows **Loading workspaces**.
After the app exits, the scripts check the branch and payload for clean removal, or the live pane, ignored file, private socket and saved session inventory for a refused removal.
[Recorded results](../results/ghosthub-personal.json)

Run these comparisons from the repository root.
The first command exercises local and global `kwt remove`, a generation check and a session-absence check.
The second opens both datasets in the installed app.
Expand **Projects → main** and **ordinary**, confirm the four clean and ignored rows, then cancel **Force Remove Worktree** for both untracked rows and quit.
The third command runs the CLI comparison with the actual bundled SSH helper on loopback.

~~~sh
parity=experiments/kenn-lifecycle/ghosthub/removal.py
pixi run --locked python "$parity" --git "$candidate_git"
pixi run --locked python "$parity" --git "$candidate_git" --ui
pixi run --locked python experiments/kenn-lifecycle/ghosthub/ssh-removal.py --git "$candidate_git"
~~~

Each comparison sets `status.showUntrackedFiles=no`, verifies that retained branch tips match, and uses Git's Trace2 records to confirm that successful native removals omitted `--force`.
It also hashes the shared annex object and compares its mode and the modes of its object-store directories before and after removal.

The native regression run covered 181 Swift tests in seven suites.
To repeat it, set `source_dir` to the patched Ghosthub source produced by the installer, or to the directory passed via `--native-source`.
Build with your existing Swift package cache, then run the compiled tests with an empty login home so interactive shell startup messages cannot change expected command output.

~~~sh
fixture_home="$(mktemp -d "$PWD/results/local/ghosthub-test-home-XXXXXX")"
(
  cd "$source_dir" &&
  swift build --build-tests &&
  env HOME="$fixture_home" sh tools/run_swift_tests.sh swift test --skip-build \
    --filter 'TmuxBinaryResolverTests|TmuxSessionKillerTests|TmuxPaneSplitterTests|WorkspaceWorktreeRemoval|KwtWorktreeClientTests'
)
~~~
