"""Open a moved DataLad fixture in an isolated copy of Ghosthub."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

from check import OUTPUT, ROOT, isolate_tmux, test_environment


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", type=Path, required=True)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--socket-dir", type=Path, required=True,
                        help="Empty disposable directory with a short absolute path")
    args = parser.parse_args()
    git = args.git.absolute()
    sockets = args.socket_dir.resolve(strict=True)
    if any(sockets.iterdir()) or len(os.fsencode(sockets / "tmux-65535/kwt")) > 103:
        parser.error("--socket-dir must be empty and leave space for the tmux socket name")
    tmux = shutil.which("tmux")
    if not tmux:
        parser.error("tmux is required")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="gh-nested-", dir=OUTPUT))
    case = stage / "case"
    for name in ("home", "config", "state", "bin"):
        (case / name).mkdir(parents=True)
    env = test_environment(case)
    env["TMUX_TMPDIR"] = str(sockets)
    env["PATH"] = os.pathsep.join((str(case / "bin"), str(git.parent), env["PATH"]))
    for name in (".zprofile", ".zshenv"):
        (case / "home" / name).write_text(f"export PATH={shlex.quote(env['PATH'])}\n")
    private_tmux = case / "bin/tmux"
    isolate_tmux(private_tmux, tmux, sockets, config=os.devnull)

    def run(*argv, cwd=case, capture=False):
        return subprocess.run(argv, cwd=cwd, env=env, check=True, capture_output=capture, timeout=120)

    fixture = json.loads(run(
        sys.executable, ROOT / "experiments/kenn-lifecycle/subdataset-move.py",
        "--git", git, "--fixture-only", "--output", stage, cwd=ROOT, capture=True,
    ).stdout)
    main_checkout, linked = (Path(fixture[key]) for key in ("primary", "linked"))
    destination = linked.parent / "deeper/one-more/moved"

    app = case / "Ghosthub Nested Move.app"
    run("/usr/bin/ditto", args.app.absolute(), app)
    plist = app / "Contents/Info.plist"
    bundle = f"org.annexlifecycle.{stage.name}"
    run("/usr/libexec/PlistBuddy", "-c", f"Set :CFBundleIdentifier {bundle}", plist)
    run("/usr/libexec/PlistBuddy", "-c", "Set :CFBundleName Ghosthub Nested Move", plist)
    run("/usr/bin/codesign", "--force", "--sign", "-", app)
    helper = app / "Contents/Helpers/kwt"

    def row():
        rows = json.loads(run(helper, "list", "--json", cwd=main_checkout, capture=True).stdout)
        return next(entry for entry in rows if entry["branch"] == "linked")

    try:
        run(helper, "projects", "add", main_checkout, "--json", capture=True)
        before = row()
        run(git, "-C", main_checkout, "worktree", "move", "--relative-paths", "--", linked, destination)
        after = row()
        assert before["path"] == str(linked) and after["path"] == str(destination)
        assert before["commit_hash"] == after["commit_hash"]

        print("In Ghosthub Nested Move, expand Projects → main and open linked.", flush=True)
        with (stage / "ghosthub.log").open("w") as log:
            process = subprocess.Popen([
                app / "Contents/MacOS/Ghosthub",
                "-ApplePersistenceIgnoreState", "YES", "-SUEnableAutomaticChecks", "NO",
                "-ghosthub.settings.application.onboardingCompleted", "YES",
            ], cwd=case, env=env, stdout=log, stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 240
                while process.poll() is None and time.monotonic() < deadline:
                    panes = subprocess.run([
                        private_tmux, "-L", "kwt", "list-panes", "-a", "-F",
                        "#{session_name} #{pane_current_path}",
                    ], env=env, capture_output=True, text=True, timeout=5)
                    if f"{after['session_name']} {destination}" in panes.stdout.splitlines():
                        print("Ghosthub opened linked in the moved directory.", flush=True)
                        return
                    time.sleep(1)
                raise RuntimeError(f"Ghosthub did not open {destination}; see {stage / 'ghosthub.log'}")
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=10)
    finally:
        for command in ([private_tmux, "-L", "kwt", "kill-server"], [helper, "daemon", "stop"]):
            subprocess.run(command, cwd=case, env=env, capture_output=True, timeout=10)


if __name__ == "__main__":
    main()
