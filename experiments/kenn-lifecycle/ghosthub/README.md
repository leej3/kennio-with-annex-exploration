# Ghosthub for local annex worktrees

**Ghosthub Annex** is a separate macOS application with its own project list.
Open it from Applications in your home directory.
Add a local primary checkout with the **+** beside the Mac, expand **Projects**, then select a linked branch to open its terminal.
The ordinary Ghosthub application and shell kwt have their own configurations.

Use the scoped Git to move a checkout.
Refresh Ghosthub with **⌘R** after the move.
To remove a clean linked checkout, choose **Remove Worktree…** in its row and verify the destination path in the confirmation.
The branch and the main checkout's annex content survive clean removal.
If a tmux session is live, the personal app asks you to stop it first.
Once you have saved your work, use **Kill Session…** to stop that session and retry removal.
The helper checks that the session is still absent under the worktree's generation lock.

## Build a side-by-side install

Start from the research repository root on Apple Silicon macOS.
Build the scoped [Git candidate](../../../deployment/git-macos.sh) first.
The native build uses the Xcode, Metal, Zig, Go, uv, and tmux versions in the [candidate replay instructions](../candidates/README.md).
Add 7-Zip `7zz` with nested APFS support to PATH (`26.06` was used).
Set `DEVELOPER_DIR` and `LIBGHOSTTY_ZIG` as in that guide.

~~~sh
git submodule update --init
app="$HOME/Applications/Ghosthub Annex.app"
state="$HOME/.local/share/kenn/ghosthub-annex"
candidate_git="$HOME/.local/opt/kenn/compat/bin/git"
pixi run --locked python experiments/kenn-lifecycle/ghosthub/install.py \
  --git "$candidate_git" --state "$state" --destination "$app"
~~~

The installer requires a new application path.
It verifies the SHA-256 of the Ghosthub 0.15.0 release image, builds the native executable and helper from the submodule pins, then signs and verifies the assembled application locally.
The local helper selects the configured Git even when macOS starts the app without a Terminal PATH.
The installer disables automatic Sparkle updates for this personal build.
Remote helpers retain the upstream release's pin.
The local worktree removal patch applies to this Mac.

Set the dedicated kwt registry's worktree base to the verified annex root for your machine before creating a checkout.
This example uses `ghq.root` as the parent of the existing annex tree.

~~~sh
annex_root="$(git config --get ghq.root)/annex"
test -d "$annex_root" &&
  KWT_HOME="$state" "$app/Contents/Helpers/kwt" config set worktree.basedir "$annex_root" &&
  KWT_HOME="$state" "$app/Contents/Helpers/kwt" config set naming.template '{{.FullPath}}={{.Branch}}'
open "$app"
~~~

The [kwt daemon patch](kwt-daemon-cwd.patch) preserves the workstation's existing behavior of starting the detached daemon in its own state directory.
The [kwt removal patch](../candidates/kwt-annex-removal-preflight.patch) checks ignored annex files and submodule administration directories before cleanup.
The [native patch](native-session-removal.patch) connects the app's local confirmation to kwt's session guard. tmux 3.8 can replace field-separating tabs with underscores when `LC_ALL=C`.
The native overlay requests UTF-8 output with `tmux -u` for structured session, pane and client discovery.
The user's environment keeps its locale.

## Replay the installed application

Quit Ghosthub Annex before the GUI checks so the fixture can start the installed binary with an empty registry.
Each command creates a fresh private DataLad fixture under `results/local/`.
The tmux clients use a short private socket directory for named and absolute-socket lookups.
Each fixture receives new checkout generations and synthetic content.

~~~sh
check=experiments/kenn-lifecycle/ghosthub/check.py
pixi run --locked python "$check" --app "$app" --git "$candidate_git"
pixi run --locked python "$check" --app "$app" --git "$candidate_git" --ui
pixi run --locked python "$check" --app "$app" --git "$candidate_git" --ui-open
~~~

The first command tests inventory after a move, dirty and ignored files, clean removal and a populated subdataset.
For `--ui`, expand **Projects → main**, remove **linked** through its confirmation sheet, and quit.
For `--ui-open`, open **linked** in its terminal, request removal with the terminal running, dismiss the refusal, and quit.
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
