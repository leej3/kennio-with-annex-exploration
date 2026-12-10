"""Build a separate Ghosthub app for a private local kwt registry on macOS."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shlex
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REFERENCE = json.loads((HERE.parent / "results/ghosthub-0.15.0-inventory.json").read_text())
STAGING = ROOT / "results/local"


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def checkout(name, stage):
    component = ROOT / "components" / name
    revision = run("git", "-C", ROOT, "rev-parse", f"HEAD:components/{name}",
                   capture_output=True, text=True).stdout.strip()
    source = stage / f"{name}-source"
    run("git", "init", "-q", source)
    run("git", "-C", source, "fetch", "--quiet", "--depth=1", component, revision)
    run("git", "-C", source, "checkout", "-q", "--detach", "FETCH_HEAD")
    return source, revision


def build_kwt(stage):
    source, revision = checkout("kwt", stage)
    run("git", "-C", source, "apply", HERE / "kwt-daemon-cwd.patch")
    run("git", "-C", source, "apply", HERE.parent / "candidates/kwt-annex-removal-preflight.patch")
    run("go", "test", "-count=1", "./worktree", "./internal/daemon", "./internal/lifecycle", cwd=source)
    version = f"{revision[:12]}-annex-cwd-guard"
    flags = f"-X go.kenn.io/kwt/internal/cmd.version={version} -X go.kenn.io/kwt/internal/cmd.commit={revision}"
    binary = stage / "kwt-runtime"
    run("go", "build", "-trimpath", "-ldflags", flags, "-o", binary, "./cmd/kwt", cwd=source)
    return binary, revision, version


def build_native(stage, source):
    patch = HERE / "native-session-removal.patch"
    if source is None:
        source, _ = checkout("ghosthub", stage)
        run("git", "-C", source, "apply", patch)
    else:
        expected = run("git", "-C", ROOT, "rev-parse", "HEAD:components/ghosthub", capture_output=True).stdout
        actual = run("git", "-C", source, "rev-parse", "HEAD", capture_output=True).stdout
        changed = run("git", "-C", source, "diff", "HEAD", capture_output=True).stdout
        if actual != expected or changed != patch.read_bytes():
            raise ValueError("Native source must contain the pinned Ghosthub with exactly the removal patch")
    run("make", "build", cwd=source)
    return source / ".build/debug/Ghosthub"


def extract_release(stage, image):
    name = f"Ghosthub_{REFERENCE['ghosthub_release']}_macos_arm64.dmg"
    if image is None:
        image = stage / name
        url = f"https://github.com/kenn-io/ghosthub/releases/download/v{REFERENCE['ghosthub_release']}/{name}"
        run("curl", "--fail", "--location", "--retry", "2", "--output", image, url)
    with image.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != REFERENCE["release_dmg_sha256"]:
            raise ValueError("Release image checksum mismatch")
    run("7zz", "x", "-y", "-o" + str(stage), image, "Ghosthub.app/*", stdout=subprocess.DEVNULL)
    app = stage / "Ghosthub.app"
    run("codesign", "--verify", "--deep", "--strict", app)
    return app


def build_app(args, stage):
    app = extract_release(stage, args.dmg)
    native = build_native(stage, args.native_source)
    shutil.copy2(native, app / "Contents/MacOS/Ghosthub")
    runtime, revision, version = build_kwt(stage)
    helpers = app / "Contents/Helpers"
    shutil.copy2(runtime, helpers / "kwt-runtime")
    helper = helpers / "kwt"
    # Login shells may reorder PATH. Select Git at the application's helper boundary.
    git = shlex.quote(str(args.git))
    lookup = shlex.quote(str(args.git.parent))
    helper.write_text(
        f'#!/bin/sh\nset -eu\nif ! test -x {git}; then\n'
        '    echo "Ghosthub Annex requires its configured Git installation" >&2\n'
        f'    exit 1\nfi\nPATH={lookup}:"$PATH"\nexport PATH\n'
        'exec "$(dirname "$0")/kwt-runtime" "$@"\n'
    )
    helper.chmod(0o755)
    plist = app / "Contents/Info.plist"
    meta = plistlib.loads(plist.read_bytes())
    meta.update(CFBundleIdentifier="org.kennio-annex.ghosthub", CFBundleName="Ghosthub Annex",
                CFBundleDisplayName="Ghosthub Annex", GhosthubKwtVersion=version,
                GhosthubKwtSourceRevision=revision, GhosthubKwtRequiresAbsentLocalSession=True,
                SUAllowsAutomaticUpdates=False,
                SUEnableAutomaticChecks=False,
                LSEnvironment={"GHOSTHUB_CONFIG_HOME": str(args.state / "config"),
                               "GHOSTHUB_STATE_HOME": str(args.state), "KWT_HOME": str(args.state)})
    plist.write_bytes(plistlib.dumps(meta))
    run("codesign", "--force", "--sign", "-", helpers / "kwt-runtime")
    run("codesign", "--force", "--sign", "-", helper)
    run("codesign", "--force", "--sign", "-", app)
    run("codesign", "--verify", "--deep", "--strict", app)
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", required=True, type=Path, help="Absolute path to the scoped candidate Git")
    parser.add_argument("--destination", required=True, type=Path, help="New, unused .app path")
    parser.add_argument("--state", required=True, type=Path, help="Dedicated persistent state directory")
    parser.add_argument("--native-source", type=Path, help="Reuse a matching patched native source and its build cache")
    parser.add_argument("--dmg", type=Path, help="Cached, checksum-verified release image")
    args = parser.parse_args()
    if os.environ.get("DEVELOPER_DIR"):
        os.environ["SDKROOT"] = run("xcrun", "--sdk", "macosx", "--show-sdk-path",
                                    capture_output=True, text=True).stdout.strip()
    if not args.git.is_absolute() or args.git.name != "git":
        parser.error("--git must name an absolute git executable")
    if not args.state.is_absolute():
        parser.error("--state must be absolute")
    if not args.destination.is_absolute() or args.destination.suffix != ".app" or args.destination.exists():
        parser.error("--destination must name a new absolute .app path")
    STAGING.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="gh-build-", dir=STAGING))
    app = build_app(args, stage)
    args.destination.parent.mkdir(parents=True, exist_ok=True)
    # Finish copying and verify on the target filesystem before publishing the app.
    with tempfile.TemporaryDirectory(prefix=".ghosthub-install-", dir=args.destination.parent) as dest:
        copy = Path(dest) / args.destination.name
        run("ditto", app, copy)
        run("codesign", "--verify", "--deep", "--strict", copy)
        if args.destination.exists():
            raise FileExistsError(args.destination)
        copy.rename(args.destination)
    print(f"Installed {args.destination}")


if __name__ == "__main__":
    main()
