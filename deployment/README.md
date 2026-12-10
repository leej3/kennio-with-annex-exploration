# Use the personal Kenn stack

Kata holds the task list on Debian.
The Mac runs the worktrees, their terminals, and RoboRev so all three see the same checkout paths.
Docbank runs beside Kata and stores the file versions attached to issues.

| To do this | Start here |
| --- | --- |
| See outstanding work | Open the existing Kata dashboard and select **All open**. Open **Kenn workflow migration** for the rollout and its upstreaming task. |
| Use an existing PR or fleet workspace | Open the existing Forge hub and select the host that owns the workspace. |
| Use a local repository with the patched lifecycle | Open [Forge workspaces on the Mac](http://127.0.0.1:8093/workspaces). Choose **New workspace → Filter repositories → Kennio reproducibility** for this repository. This profile has its own database and tmux server and reads the existing Kata catalog. |
| Open a native terminal for an annex checkout | Open **Ghosthub Annex** from the user's Applications folder. Its separate local project list is opt-in. Register only the specific repository you intend to use there. |
| Review a commit | Run `roborev review HEAD --wait` in its checkout. Open [Reviews on the Mac](http://127.0.0.1:7374/) to inspect jobs. Both Mac Forge profiles can reach the same review daemon. |
| Keep a document with a task | Open the task in Kata and add an attachment. For the full vault browser, run `kenn-docbank-web <kata-ssh-host>` on the Mac. It opens a signed-in browser over a private SSH tunnel. |

## Work with scientific repositories

Use `kenn-compat git`, `kenn-compat datalad` and `kenn-compat kwt` from the checkout.
The launcher selects the same Git used by Ghosthub Annex and the local Forge profile.
It selects the separate Ghosthub Annex registry for kwt.
The DataLad command runs with the repository's locked Pixi environment.

- **Move a linked annex checkout.** From its main repository run `kenn-compat git worktree move -- "$old" "$new"`.
  Run `kenn-compat register "$new"` to update the checkout path in Forge.
  The main repository must already be a project in this profile.
  The command also accepts a detached checkout.
  Forge labels it with `detached/` and the first 12 characters of its commit ID.
  The stored record and its running pane follow the verified Git marker.
  Ghosthub picks up the move when the project refreshes.
  The native app exposes removal in its sidebar.
- **Recover an interrupted move.** If the directory reached its destination but Git still points to the old location, run `kenn-compat git worktree repair "$new"` from the main repository.
  The tested case has a vacant old path.
  Verify `git worktree list`, the branch tip, and the annexed bytes before continuing.
- **Open a workspace with populated submodules or DataLad subdatasets.** Create a second linked checkout on a new branch at the saved superproject commit.
  Initialize the child at its recorded commit there, then retrieve the needed content.
  Keep working copies with unsaved changes at their original paths.
  The [fixture](../experiments/kenn-lifecycle/reproduce.py) shows this with a private local child source.
  Git protects populated children from in-place move and ordinary removal.
- **Remove a checkout.** Use the ordinary removal action once local work is saved.
  The Git patch refuses deletion when an annex checkout contains untracked or ignored files.
  Conditional removal in kwt also checks for retained submodule repository data before it stops a session.
  Ghosthub Annex asks you to stop an attached terminal yourself before you remove the checkout.
  Review any other refusal while the checkout is still available.
- **Attach annex-backed documentation.** Retrieve the file with DataLad first.
  Upload its checkout path with `kata docbank attachments add <task> <path>` using the existing Kata connection.
  A round trip with a locked annex report returned the same filename and SHA-256.
  For a standalone Docbank import or a RoboRev review that spans a subdataset, see the [tested commands](../experiments/kenn-lifecycle/documents-and-reviews.md).

## Rebuild on the same topology

The commands assume an Apple Silicon Mac for workspaces, a Debian x86-64 user service named `kenn-kata`, and an existing working Kata catalog.
Use Python 3.11+, Git, Make, a C toolchain, Go, Pixi, Node/npm, tmux, and the Ghosthub build prerequisites in the [candidate replay guide](../experiments/kenn-lifecycle/candidates/README.md).
The browser tests also use Playwright Chromium.
Keep the installed Mac tool prefix available at `~/.local/opt/kenn/compat` and the checkout and service data on persistent storage.

### Mac workspaces and reviews

From the repository root, set `services` to a directory on the mounted work disk and `catalog` to the existing Forge service's Kata catalog directory.
Set `forge_binary` to the executable printed by the Forge build.

~~~sh
git submodule update --init
sh deployment/git-macos.sh
sh experiments/kenn-lifecycle/candidates/build-forge.sh
python3 deployment/forge-macos.py --binary "$forge_binary" \
    --state "$services/forge-annex" --kata-home "$catalog"
python3 deployment/install-release.py roborev --cache results/local/downloads
python3 deployment/roborev-macos.py "$services/roborev"
install -m 755 deployment/register-worktree.py "$HOME/.local/opt/kenn/compat/register-worktree"
install -m 755 deployment/kenn-compat "$HOME/.local/bin/kenn-compat"
install -m 755 deployment/docbank-web.py "$HOME/.local/bin/kenn-docbank-web"
~~~

With the [Ghosthub build prerequisites](../experiments/kenn-lifecycle/ghosthub/README.md) available, install the app at the path used by the launcher.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/ghosthub/install.py \
    --git "$HOME/.local/opt/kenn/compat/bin/git" \
    --destination "$HOME/Applications/Ghosthub Annex.app" \
    --state "$HOME/.local/share/kenn/ghosthub-annex"
~~~

Set the new app's worktree base to the annex directory as described in the [native installation guide](../experiments/kenn-lifecycle/ghosthub/README.md#build-a-side-by-side-install).
The scoped git-annex and DataLad executables point to the locked Pixi environment in this checkout.
If you relocate the research repository, rebuild the environment and update those two links before using the tools.

The launch agents start the review daemon and the local Forge profile at login.
Forge uses loopback port 8093, tmux socket name `kenn-forge-annex`, and local projects with provider sync disabled.
Use **Add local repository** for projects you want in this profile.
RoboRev uses loopback port 7373 for its API and 7374 for its browser dashboard.
It uses the Mac user's Codex login.
Reviews can run on demand.
The deployment adds no review hook to existing repositories.

### Debian task attachments

Run these commands on the Kata host as its service owner, with a copy of the deployment scripts.
Set `KATA_HOME` to the *running service's* configuration directory.
The installer verifies the pinned Linux archive.
The setup script saves the previous Kata configuration, installs a dedicated Docbank unit, and restarts the Kata user service to load the attachment settings.

~~~sh
python3 deployment/install-release.py docbank --cache "$HOME/.cache/kenn-releases"
KATA_HOME="$KATA_HOME" sh deployment/docbank-kata-linux.sh
systemctl --user is-active kenn-kata && systemctl --user is-active kenn-docbank
~~~

On Debian the service owner can run `~/.local/bin/kenn-docbank document tree /` to browse the same vault.
The dedicated vault lives in `~/.local/share/kenn/kata-attachments` on Debian.
Limit this vault to documents appropriate for Kata users.
Kata can read versions across the configured vault.
Its local connector follows Docbank's rotating daemon key.
[Kata attachment guide](https://github.com/kenn-io/kata/blob/v0.26.0/docs/guide/attachments.md)

### Check the deployment

~~~sh
kenn-compat git --exec-path
kenn-compat datalad --version
roborev daemon status
curl -fsS http://127.0.0.1:8093/healthz
curl -fsS http://127.0.0.1:8093/api/v1/roborev/status
sh experiments/kenn-lifecycle/candidates/replay.sh personal-lifecycle
~~~

On the Kata connection, add a sample file to the intended task, download it with `kata docbank attachments get <task> <attachment-id> -o <new-file>`, and compare the two files.
The [deployment checks](checks.md) identify the actual tests and their outcomes.

### Stop the added services

Quit Ghosthub Annex to close its app window.
On the Mac, `launchctl bootout "gui/$(id -u)/com.kenn.personal.forge-annex"` and `launchctl bootout "gui/$(id -u)/com.kenn.personal.roborev"` stop the two added launch agents.
Move their plists out of `~/Library/LaunchAgents/` if they should stay stopped after login.
Preserve the profile directories for the next start.
Before upgrading the local Forge build, unload its launch agent, back up its database, and move `~/.local/opt/kenn/compat/bin/kenn-forge` aside.
Then run the installer with the new verified binary.
For rollback, restore a matching binary and database together.

On Debian, first back up the Docbank vault if you have retained attachments.
Remove the added `[docbank]` table from the active Kata config and remove the `kenn-kata.service.d/docbank.conf` drop-in.
Reload systemd's user manager, restart Kata, and disable and stop `kenn-docbank.service`.
Keep its data directory if any attachment should be available again.
[Docbank backup guide](https://github.com/kenn-io/docbank/blob/v0.20.0/docs/usage/backup.md)
