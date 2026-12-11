"""Compare ordinary and annex removal through the installed macOS app and CLI."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

from check import digest, fixture, fixture_env, invoke


def shared_object(main):
    payload = main / "payload.bin"
    target = payload.resolve(strict=True)
    base = (main / ".git/annex/objects").resolve(strict=True)
    if not target.is_relative_to(base):
        raise RuntimeError("Fixture payload is outside its shared annex object store")
    paths = [target]
    while paths[-1] != base:
        paths.append(paths[-1].parent)
    return {"sha256": digest(target), "modes": {str(p.relative_to(base)): stat.S_IMODE(p.stat().st_mode) for p in paths}}


def prepare(root, env, helper, git, routes):
    info = json.loads((root / "fixture.json").read_text())
    annex = Path(info["main"])
    ordinary = root / "ordinary"
    invoke(env, root, "datalad", "create", "--no-annex", ordinary)
    (ordinary / "payload.bin").write_bytes((annex / "payload.bin").read_bytes())
    invoke(env, ordinary, "datalad", "save", "-m", "Record sample", "payload.bin")
    invoke(env, ordinary, helper, "projects", "add", ordinary, "--json")
    cases = []
    for kind, main in (("ordinary", ordinary), ("annex", annex)):
        invoke(env, main, git, "config", "--local", "status.showUntrackedFiles", "no")
        with (main / ".git/info/exclude").open("a") as excludes:
            excludes.write("\n/ignored.bin\n")
        head = invoke(env, main, git, "rev-parse", "HEAD").strip()
        for route in routes:
            for state in ("clean", "ignored", "untracked"):
                branch = f"{kind}-{state}" if route == "app" else f"{kind}-{route}-{state}"
                base = Path(env["HOME"]) / ".kwt/worktrees" if route == "global" else root
                base.mkdir(parents=True, exist_ok=True)
                path = base / branch
                invoke(env, main, helper, "add", "-b", branch, path, "--no-launch")
                if state != "clean":
                    (path / f"{state}.bin").write_bytes(b"disposable scratch\n")
                    if invoke(env, path, git, "status", "--porcelain"):
                        raise RuntimeError(f"{state} file was visible in the fixture's configured status")
                cases.append((kind, main, branch, path, head, state, route))
    return annex, cases


def run_cli(env, helper, cases):
    for kind, main, branch, path, head, state, route in cases:
        flags = []
        if route == "global":
            flags = ["--global"]
        elif route in ("generation", "session"):
            rows = json.loads(invoke(env, main, helper, "list", "--json"))
            row = next(row for row in rows if Path(row["path"]) == path)
            flags = ["--if-generation", row["generation"]]
            if route == "session":
                flags.extend(["--if-session-name", row["session_name"], "--if-session-absent"])
        command = [helper, "remove", *flags, path]
        for attempt in range(3):
            result = subprocess.run(command, env=env, cwd=main, capture_output=True, text=True, timeout=60)
            vanished = re.search(r"cannot verify whether process PID (\d+) uses the worktree", result.stderr)
            if not vanished or attempt == 2:
                break
            # The Mac guard may encounter another short-lived process during
            # enumeration. Retry only after observing that exact PID has gone.
            try:
                os.kill(int(vanished[1]), 0)
            except ProcessLookupError:
                continue
            break
        if state == "untracked":
            if not result.returncode or not any(word in result.stderr.lower() for word in ("modified", "dirty", "untracked")):
                raise RuntimeError(f"{route} did not report an untracked-file refusal: {result.stderr}")
        elif result.returncode:
            raise RuntimeError(f"{route} failed on {kind} {state}: {result.stderr}")


def verify(root, env, git, cases):
    removals = {}
    for line in (root / "git-events.jsonl").read_text().splitlines():
        event = json.loads(line)
        args = event.get("argv", [])
        if event["event"] == "start" and "worktree" in args:
            pos = args.index("worktree")
            if args[pos + 1:pos + 2] == ["remove"]:
                removals.setdefault(args[-1], []).append(args[pos + 2:-1])
    results = {}
    for kind, main, branch, path, head, state, route in cases:
        if invoke(env, main, git, "rev-parse", branch).strip() != head:
            raise RuntimeError(f"Removal changed the retained {branch} branch")
        registered = invoke(env, main, git, "worktree", "list", "--porcelain").splitlines()
        present = f"worktree {path}" in registered
        if state == "untracked":
            if not present or (path / "untracked.bin").read_bytes() != b"disposable scratch\n":
                raise RuntimeError(f"The untracked file or registration was lost: {branch}")
            outcome = "explicit force offered and cancelled" if route == "app" else "refused"
        else:
            if path.exists() or present:
                raise RuntimeError(f"The checkout or registration remains: {branch}")
            args = removals.get(str(path), [])
            if not args or any(argv not in ([], ["--"]) for argv in args):
                raise RuntimeError(f"Expected native Git removal without force for {branch}, observed {args!r}")
            outcome = "removed without force"
        results.setdefault(route, {}).setdefault(kind, {})[state] = outcome
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--app", type=Path, default=Path("/Applications/Ghosthub.app"))
    p.add_argument("--git", type=Path, required=True)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--ui", action="store_true", help="Remove the clean and ignored rows; cancel each untracked row's force sheet")
    modes.add_argument("--helper", type=Path, help="Run the CLI cases with this executable, e.g. an installed SSH helper")
    args = p.parse_args()
    app = args.app.resolve(strict=True)
    git = args.git.absolute()
    helper = args.helper or app / "Contents/Helpers/kwt"
    root = fixture(app, git, trace_removal=True, helper=helper)
    env = fixture_env(root)
    print(f"Fixture: {root}", flush=True)
    try:
        routes = ("app",) if args.ui else ("local", "global", "generation", "session")
        annex, cases = prepare(root, env, helper, git, routes)
        original = shared_object(annex)
        if args.ui:
            print("Open Projects, expand main and ordinary, remove clean and ignored, and cancel forced removal of untracked. Quit the app.", flush=True)
            with (root / "gui.log").open("w") as log:
                subprocess.run([app / "Contents/MacOS/Ghosthub", "-ApplePersistenceIgnoreState", "YES",
                                "-SUEnableAutomaticChecks", "NO", "-ghosthub.settings.application.onboardingCompleted",
                                "YES"], env=env, cwd=root, stdout=log, stderr=log, check=True)
        else:
            run_cli(env, helper, cases)
        results = verify(root, env, git, cases)
        if original != shared_object(annex):
            raise RuntimeError("The shared annex object or its directory permissions changed")
        record = {"removal": results, "shared_object_and_directory_modes": "preserved",
                  "shared_object_sha256": original["sha256"], "branch_tips": "preserved"}
        (root / "result.json").write_text(json.dumps(record, indent=2) + "\n")
        print(json.dumps(record, indent=2))
    finally:
        subprocess.run([helper, "daemon", "stop"], env=env, cwd=root, capture_output=True)
        shutil.rmtree((root / "t").resolve(strict=True))


if __name__ == "__main__":
    main()
