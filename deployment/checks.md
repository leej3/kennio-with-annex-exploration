# Personal deployment checks

Tested on December 10, 2026.
The Mac hosts private workspaces.
The Debian hub hosts the existing Kata 0.26.0 service and a dedicated Docbank 0.20.0 vault.

| Check | Result |
| --- | --- |
| Git, kwt and DataLad | The installed Git 2.56.1 with the repair overlay passed the private DataLad 1.8.0 fixture. This exercised interrupted move recovery, untracked and ignored files, clean removal, a populated child, and opening the saved child revision elsewhere. The locked wheel reports git-annex 10.20260901. [Recorded result](../experiments/kenn-lifecycle/results/personal-lifecycle.json) |
| Ghosthub Annex | The installed Mac app opened the moved checkout in a real tmux pane. With the session live, native removal refused and preserved the pane, ignored file and payload. A second native run removed the clean checkout and preserved its branch and payload. An early fixture read the default tmux inventory. The final replay routed explicit and named sockets to its private server and verified that only the fixture session was present. All 181 Swift tests in the seven selected suites passed. [Native result](../experiments/kenn-lifecycle/results/ghosthub-personal.json) · [Replay](../experiments/kenn-lifecycle/ghosthub/README.md) |
| Forge registration | The installed `kenn-compat register` command preserved the worktree ID of each named-branch and detached checkout after a move in a disposable Forge profile. Repeating the detached registration preserved its ID, HEAD and payload. The candidate browser test also verified the live tmux pane and payload after reload. [Browser check](../experiments/kenn-lifecycle/results/forge-personal-browser.json) · [upgrade check](../experiments/kenn-lifecycle/results/forge-personal-upgrade.json) |
| Running Mac services | The patched Forge returned its candidate revision from `/healthz`. Its repository picker displayed the registered research project. Its Kata connection resolved the migration issue on Debian. Both the existing Mac spoke and the patched profile reported RoboRev available. |
| RoboRev 0.78.0 | The launchd-managed daemon completed a Codex review of the commit that added a locked synthetic annex payload. The patched Forge jobs endpoint and the RoboRev browser dashboard both displayed the completed review on the linked branch. Separate reviews exercised a submodule revision update and the file change inside that revision. [Submodule check](../experiments/kenn-lifecycle/documents-and-reviews.md#roborev) |
| Docbank 0.20.0 and Kata | A Mac client attached the locked annex copy of `personal-lifecycle.json` to the compatibility task and downloaded it through Kata. The 757 bytes compared equal, SHA-256 `dc734641e36ffaaef8c55141ac87683fe633a505df1890fb3dacc68914ccfaf7`. The signed-in vault browser displayed the Kata folder through an SSH tunnel. Both Debian units were active under the user's systemd manager. |

The Git suites passed 37 move and removal cases, 29 repair cases and 10 submodule cases.
Git also reports one pre-existing expected failure in the submodule suite.
The repair regressions include a replacement checkout at the old path.

## Repeat the service checks

Use a new synthetic fixture from the repository root.
Supply the enrolled Kata connection and intended issue separately.
The review invokes the configured agent.

~~~sh
pixi run --locked python experiments/kenn-lifecycle/reproduce.py --fixture-only
# Set linked to the linked path in the JSON printed by the fixture.
roborev review --repo "$linked" --agent codex --wait HEAD
curl -fsS http://127.0.0.1:8093/api/v1/roborev/status
curl -fsS http://127.0.0.1:8093/api/roborev/api/jobs
cp experiments/kenn-lifecycle/results/personal-lifecycle.json "$linked/record.json"
pixi run --locked git -C "$linked" annex add --force-large -- record.json
test -L "$linked/record.json"
kata docbank attachments add "$issue" "$linked/record.json"
# Set attachment to the returned attachment ID.
kata docbank attachments get "$issue" "$attachment" -o "$linked/download.json"
cmp "$linked/record.json" "$linked/download.json"
~~~

The Mac launch agents and Debian user units are configured for subsequent logins or service starts.
The acceptance runs used fresh synthetic repositories.
They covered a release-to-candidate Forge database upgrade on a fixture.
The existing fleet database and workspaces use their prior release.
