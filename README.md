# Kennio with DataLad, git-annex and Git submodules

This repository records a personal Kenn deployment for scientific repositories.
It covers what happens to data, subdatasets and live terminal sessions when a linked checkout moves or is removed.
The [daily-use and deployment guide](deployment/README.md) explains how to use the patched Mac tools, run a review in RoboRev, and attach a document to a task in Kata through Docbank.

## Compatibility by workflow

| Workflow | Observed behavior |
| --- | --- |
| Move or remove a linked git-annex worktree | The patched Git recognizes a verified `.git` directory symlink. A move preserves the branch and payload. Ordinary removal refuses untracked and ignored files. After an interrupted move, `worktree repair` reconnects the moved checkout when the old path is vacant. [Git series](components/git) · [repair patch and regression](experiments/kenn-lifecycle/candidates/git-annex-worktree-repair.patch) |
| Work with a populated subdataset | Git refuses an in-place move or removal. A second linked checkout can initialize the child at its saved revision and read the shared parent payload. Unsaved child edits stay in the original checkout. [DataLad fixture](experiments/kenn-lifecycle/reproduce.py) · [results](experiments/kenn-lifecycle/results/personal-lifecycle.json) |
| List worktrees and protect live sessions | kwt verifies both directions of the Git link before listing a checkout. Its removal check detects ignored annex files and retained submodule repository data before stopping a session. The personal Ghosthub app uses the patched helper. [kwt series](components/kwt) · [removal regressions](experiments/kenn-lifecycle/candidates/kwt-annex-removal-preflight.patch) · [Ghosthub](experiments/kenn-lifecycle/ghosthub/) |
| Follow a moved checkout in Forge | Register the checkout at its new path to retain its record and running tmux pane. The patch rejects a replacement that occupies the original path. The browser test checks the pane ID, process ID and annexed bytes across reload. [Forge overlay](experiments/kenn-lifecycle/candidates/forge-registration.patch) · [browser result](experiments/kenn-lifecycle/results/forge-personal-browser.json) |
| Review and retain scientific work | RoboRev reviewed a linked private annex checkout. Review a submodule's own commit or range to see its file changes directly. Kata uploaded and retrieved an annex-backed report through Docbank. Standalone Docbank skips checkout symlinks, so the supplied importer stages the selected annex object under its logical filename. [Commands and observations](experiments/kenn-lifecycle/documents-and-reviews.md) |

For maintainers, the smallest reproduction is the failing native test in the patch for your component.
Git and kwt can be tested without running the Kenn services.
The Forge browser test adds a live pane to the database and API assertions.
The Ghosthub fixture checks the installed app and its bundled helper together.

## Reproduce or review a change

~~~sh
git clone --recurse-submodules https://github.com/leej3/kennio-with-annex-exploration.git
cd kennio-with-annex-exploration
sh experiments/kenn-lifecycle/candidates/replay.sh personal-lifecycle
~~~

The [candidate guide](experiments/kenn-lifecycle/candidates/README.md) maps the Git, kwt, Forge and Ghosthub forks to their upstream bases, individual patches and regression tests.
The submodules pin the original candidates.
Additional fixes used by the personal deployment are patches in this repository.
The [integration guide](experiments/kenn-lifecycle/README.md) covers the release comparisons and browser replays.

The replay uses Apple Silicon macOS, a C compiler, Make, Go and the locked Pixi environment for Git, DataLad and git-annex.
It creates private synthetic datasets and writes builds, fixtures and raw outputs under ignored `results/local/`.
Tracked result files record the observable behavior.
The [deployment checks](deployment/checks.md) distinguish tests of those fixtures from checks of the running services.
