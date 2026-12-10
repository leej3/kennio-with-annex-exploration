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
The branch and the main checkout's annex content survive clean removal.
If a tmux session is live, the personal app asks you to stop it first.
Once you have saved your work, use **Kill Session…** to stop that session and retry removal.
The helper checks that the session is still absent under the worktree's generation lock.

## Select a private dataset

The workstation keeps annex datasets together under its annex root and excludes them from unattended project registration.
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
backup="/Volumes/work-code/workspaces/kenn-deployment-backups/default-ghosthub-$(date +%Y%m%d-%H%M%S)"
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

The [kwt daemon patch](kwt-daemon-cwd.patch) preserves the workstation's existing behavior of starting the detached daemon in its own state directory.
The [kwt creation and open patch](../candidates/kwt-annex-create.patch) makes locally available annex content readable in the checkout, including files committed in unlocked form.
After opening a saved branch, you can edit an unlocked file and use `git add` to stage its new annex key.
The [kwt removal patch](../candidates/kwt-annex-removal-preflight.patch) checks ignored annex files and submodule administration directories before cleanup.
The [native patch](native-session-removal.patch) connects the app's local confirmation to kwt's session guard. tmux 3.8 can replace field-separating tabs with underscores when `LC_ALL=C`.
The native overlay requests UTF-8 output with `tmux -u` for structured session, pane and client discovery.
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
The deployment tests run the remote installer contracts locally.
They do not enroll hosts or validate a remote annex lifecycle.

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
For `--ui-create`, select **main**, press **⌘⇧N**, enter `native-check`, choose **Create Branch**, and quit after the terminal opens.
For `--ui-existing`, select **main**, press **⌘⇧N**, select the local branch `native-saved`, and choose **Create Worktree**.
Quit once the branch has a terminal window.
Both creation checks verify the private tmux pane and read the locked payload and stored unlocked measurement before running an annex command.
Each then edits the measurement, runs ordinary `git add`, and compares the staged pointer to the SHA-256 of the new bytes.
Use **⌘R** if the initial inventory still shows **Loading workspaces**.
After the app exits, the scripts check the branch and payload for clean removal, or the live pane, ignored file, private socket and saved session inventory for a refused removal.
[Recorded results](../results/ghosthub-personal.json)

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
