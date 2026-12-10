"""Prepare and launch the two disposable Ghosthub native inventory cases."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "results" / "local"
REFERENCE = json.loads((HERE / "results/ghosthub-0.15.0-inventory.json").read_text())
VERSION = REFERENCE["ghosthub_release"]
REVISION = REFERENCE["bundled_kwt_revision"]
DMG_NAME = f"Ghosthub_{VERSION}_macos_arm64.dmg"
VARIANTS = ("release", "patched")


def call(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def test_environment(case):
    home = case / "home"
    state = case / "state"
    # The GUI inherits no provider credentials, SSH agent, or parent tmux session.
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "CFFIXED_USER_HOME": str(home),
        "ZDOTDIR": str(home),
        "SHELL": "/bin/zsh",
        "GHOSTHUB_CONFIG_HOME": str(case / "config"),
        "GHOSTHUB_STATE_HOME": str(state),
        "KWT_HOME": str(state),
        "TMUX_TMPDIR": str(case.parent / "t"),
        "DO_NOT_TRACK": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "core.hooksPath",
        "GIT_CONFIG_VALUE_0": os.devnull,
        "GIT_AUTHOR_NAME": "Synthetic Fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Synthetic Fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "LC_ALL": "C",
    }


def app_at(run, variant):
    return run / variant / f"Ghosthub-{variant}.app"


def release_app(run):
    url = f"https://github.com/kenn-io/ghosthub/releases/download/v{VERSION}/{DMG_NAME}"
    dmg = run / DMG_NAME
    call("curl", "--fail", "--silent", "--show-error", "--location", "--max-time", "180", "-o", dmg, url)
    if digest(dmg) != REFERENCE["release_dmg_sha256"]:
        raise RuntimeError("Ghosthub release image checksum mismatch")
    # Extract the APFS partition as an archive without mounting a disk image.
    with (run / "extraction.log").open("w") as log:
        call("7zz", "x", "-y", "-orelease-bundle", dmg, "Ghosthub.app/*", cwd=run, stdout=log)
    app = run / "release-bundle/Ghosthub.app"
    call("codesign", "--verify", "--deep", "--strict", app)
    if digest(app / "Contents/Helpers/kwt") != REFERENCE["bundled_kwt_sha256"]:
        raise RuntimeError("Bundled kwt checksum mismatch")
    return app


def patched_helper(run):
    comparison = run / "kwt"
    call("sh", HERE / "compare-kwt.sh", comparison, cwd=ROOT)
    (source,) = comparison.glob("kwt-comparison.*/src")
    flags = f"-X go.kenn.io/kwt/internal/cmd.version={REVISION} -X go.kenn.io/kwt/internal/cmd.commit={REVISION}"
    helper = run / "kwt-patched"
    env = os.environ | {
        "GOCACHE": os.environ.get("GOCACHE", str(comparison / "go-cache")),
        "GOMODCACHE": os.environ.get("GOMODCACHE", str(comparison / "go-modcache")),
    }
    call("go", "build", "-ldflags", flags, "-o", helper, "./cmd/kwt", cwd=source, env=env)
    return helper


def stage_case(run, variant, source, replacement, projects):
    app = app_at(run, variant)
    case = app.parent
    for folder in ("home", "config", "state"):
        (case / folder).mkdir(parents=True, exist_ok=True)
    call("ditto", source, app)
    plist = app / "Contents/Info.plist"
    label = f"Ghosthub Annex {variant.title()}"
    case_id = run.name.replace("_", "-")
    bundle_id = f"org.annexlifecycle.{case_id}.{variant}"
    call("/usr/libexec/PlistBuddy", "-c", f"Set :CFBundleIdentifier {bundle_id}", plist)
    call("/usr/libexec/PlistBuddy", "-c", f"Set :CFBundleName {label}", plist)
    helper = app / "Contents/Helpers/kwt"
    if replacement:
        shutil.copy2(replacement, helper)
        call("codesign", "--force", "--sign", "-", helper)
    call("codesign", "--force", "--sign", "-", app)
    call("codesign", "--verify", "--deep", "--strict", app)
    if not replacement and digest(helper) != REFERENCE["bundled_kwt_sha256"]:
        raise RuntimeError("Test staging changed the public release helper")
    env = test_environment(case)
    if REVISION not in call(helper, "--version", env=env, capture_output=True).stdout:
        raise RuntimeError("Unexpected kwt revision")
    try:
        for path in projects:
            call(helper, "projects", "add", path, "--json", cwd=case, env=env, capture_output=True)
        inventory = subprocess.run(
            [helper, "list", "--json"], cwd=projects[0], env=env, text=True, capture_output=True
        )
        (case / "inventory.json").write_text(inventory.stdout)
        (case / "inventory.log").write_text(inventory.stderr)
        if replacement:
            inventory.check_returncode()
            if "linked" not in {row["branch"] for row in json.loads(inventory.stdout)}:
                raise RuntimeError("Patched kwt did not inventory the annex checkout")
        elif not inventory.returncode or "inventory_failed" not in inventory.stdout + inventory.stderr:
            raise RuntimeError("Expected the released kwt to fail inventory")
        else:
            remove = subprocess.run(
                [helper, "remove", projects[0].parent / "linked"],
                cwd=projects[0], env=env, text=True, capture_output=True,
            )
            (case / "remove.log").write_text(remove.stdout + remove.stderr)
            if not remove.returncode or "worktree belongs to a different repository" not in remove.stderr:
                raise RuntimeError("Expected the released kwt to refuse removal before Git")
    finally:
        subprocess.run([helper, "daemon", "stop"], cwd=case, env=env, capture_output=True)
    return {"bundle_id": bundle_id, "helper_sha256": digest(helper)}


def prepare():
    if (sys.platform, platform.machine()) != ("darwin", "arm64"):
        raise SystemExit("This probe uses the Apple Silicon macOS release.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix="gh-", dir=OUTPUT))
    print(f"Preparing {run.relative_to(ROOT)}", flush=True)
    (run / "t").mkdir()
    fixture = json.loads(call(
        sys.executable, HERE / "reproduce.py", "--fixture-only", "--output", run,
        cwd=ROOT, capture_output=True,
    ).stdout)
    plain = run / "plain-main"
    env = test_environment(run / "release")
    call("git", "init", "-qb", "main", plain, env=env)
    call("git", "-C", plain, "commit", "-qm", "Fixture", "--allow-empty", env=env)
    call("git", "-C", plain, "worktree", "add", "-qb", "plain-linked", run / "plain-linked", env=env)
    annex = Path(fixture["primary"])
    payload = Path(fixture["linked"]) / "payload.bin"
    original_hash = digest(payload)
    source = release_app(run)
    replacement = patched_helper(run)
    cases = {
        variant: stage_case(run, variant, source, replacement if variant == "patched" else None, (annex, plain))
        for variant in VARIANTS
    }
    if digest(payload) != original_hash or digest(annex / "payload.bin") != original_hash:
        raise RuntimeError("Fixture payload changed")
    manifest = {"fixture": fixture, "payload_sha256": original_hash, "cases": cases}
    (run / "probe.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Prepared {run.relative_to(ROOT)}")


def launch(run, variant):
    run = run.resolve(strict=True)
    if run.parent != OUTPUT or not run.name.startswith("gh-") or not (run / "probe.json").is_file():
        raise SystemExit("Use a prepared results/local/gh-* probe directory.")
    app = app_at(run, variant)
    env = test_environment(app.parent)
    log = app.parent / "app.log"
    print(f"Starting isolated {variant} case. Log: {log.relative_to(ROOT)}", flush=True)
    with log.open("w") as stream:
        child = subprocess.Popen([
            app / "Contents/MacOS/Ghosthub",
            "-ApplePersistenceIgnoreState", "YES", "-SUEnableAutomaticChecks", "NO",
            "-ghosthub.settings.application.onboardingCompleted", "YES",
        ], cwd=app.parent, env=env, stdout=stream, stderr=subprocess.STDOUT)
        try:
            return child.wait()
        except KeyboardInterrupt:
            return 130
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            subprocess.run([app / "Contents/Helpers/kwt", "daemon", "stop"],
                           cwd=app.parent, env=env, capture_output=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare")
    start = commands.add_parser("launch")
    start.add_argument("run", type=Path)
    start.add_argument("variant", choices=VARIANTS)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare()
        return 0
    return launch(args.run, args.variant)


if __name__ == "__main__":
    sys.exit(main())
