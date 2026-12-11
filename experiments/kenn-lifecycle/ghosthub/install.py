"""Install the patched Ghosthub application and kwt CLI on macOS."""

import argparse
import ctypes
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
# The app and standalone CLI include one daemon working-directory fix beyond Forge’s kwt.
GHOSTHUB_KWT = (HERE / "kwt.revision").read_text().strip()


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def checkout(name, stage, revision=None):
    component = ROOT / "components" / name
    if revision is None:
        revision = run("git", "-C", ROOT, "rev-parse", f"HEAD:components/{name}",
                       capture_output=True, text=True).stdout.strip()
    origin = component
    if subprocess.run(["git", "-C", component, "cat-file", "-e", revision],
                      stderr=subprocess.DEVNULL).returncode:
        origin = run("git", "-C", component, "remote", "get-url", "origin",
                     capture_output=True, text=True).stdout.strip()
    source = stage / f"{name}-source"
    run("git", "init", "-q", source)
    run("git", "-C", source, "fetch", "--quiet", "--depth=1", origin, revision)
    run("git", "-C", source, "checkout", "-q", "--detach", "FETCH_HEAD")
    return source, revision


def build_remote_helpers(source, resources, revision):
    # A 40-hex version is part of Ghosthub's remote executable handshake.
    # Preserve the deployed handshake when the source tree is identical.
    tree = run("git", "-C", source, "rev-parse", "HEAD^{tree}", capture_output=True, text=True).stdout.strip()
    flags = f"-s -w -X go.kenn.io/kwt/internal/cmd.version={tree} -X go.kenn.io/kwt/internal/cmd.commit={revision}"
    for system in ("darwin", "linux", "windows"):
        for arch in ("arm64", "amd64"):
            target = resources / f"{system}-{arch}" / "kwt"
            if not target.is_file():
                raise ValueError(f"Missing release resource: {target}")
            env = dict(os.environ, GOOS=system, GOARCH=arch, CGO_ENABLED="0")
            binary = source.parent / f"kwt-{system}-{arch}"
            run("go", "build", "-buildvcs=false", "-trimpath", "-ldflags", flags, "-o", binary,
                "./cmd/kwt", cwd=source, env=env)
            metadata = run("go", "version", "-m", binary, capture_output=True, text=True).stdout
            if f"GOOS={system}\n" not in metadata or f"GOARCH={arch}\n" not in metadata or tree.encode() not in binary.read_bytes():
                raise RuntimeError(f"Remote helper identity mismatch for {system}-{arch}")
            if (system, arch) == ("darwin", "arm64"):
                first = run(binary, "version", capture_output=True, text=True).stdout.splitlines()[0]
                if first != f"kwt version {tree}":
                    raise RuntimeError(f"Unexpected native remote version: {first}")
            shutil.copyfile(binary, target)
            target.chmod(0o644)
    return tree


def build_kwt(stage, resources):
    source, revision = checkout("kwt", stage, GHOSTHUB_KWT)
    run("go", "test", "-count=1", "./worktree", "./internal/daemon", "./internal/discovery", "./internal/lifecycle", cwd=source)
    remote_revision = build_remote_helpers(source, resources, revision)
    version = f"{revision[:12]}-annex-{remote_revision[:12]}"
    flags = f"-X go.kenn.io/kwt/internal/cmd.version={version} -X go.kenn.io/kwt/internal/cmd.commit={revision}"
    binary = stage / "kwt-runtime"
    run("go", "build", "-trimpath", "-ldflags", flags, "-o", binary, "./cmd/kwt", cwd=source)
    return binary, revision, version, remote_revision


def build_native(stage, source):
    if source is None:
        source, _ = checkout("ghosthub", stage)
    else:
        expected = run("git", "-C", ROOT, "rev-parse", "HEAD:components/ghosthub", capture_output=True).stdout
        actual = run("git", "-C", source, "rev-parse", "HEAD", capture_output=True).stdout
        changed = run("git", "-C", source, "status", "--porcelain", capture_output=True).stdout
        if actual != expected or changed:
            raise ValueError("Native source must be clean and match the Ghosthub pin")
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
    runtime, revision, version, remote_revision = build_kwt(stage, app / "Contents/Resources/KwtRemote")
    helpers = app / "Contents/Helpers"
    shutil.copy2(runtime, helpers / "kwt-runtime")
    helper = helpers / "kwt"
    # Login shells may reorder PATH. Select Git at the application's helper boundary.
    git = shlex.quote(str(args.git))
    lookup = shlex.quote(str(args.git.parent))
    helper.write_text(
        f'#!/bin/sh\nset -eu\nif ! test -x {git}; then\n'
        '    echo "Ghosthub requires its configured Git installation" >&2\n'
        f'    exit 1\nfi\nPATH={lookup}:"$PATH"\nexport PATH\n'
        'exec "$(dirname "$0")/kwt-runtime" "$@"\n'
    )
    helper.chmod(0o755)
    plist = app / "Contents/Info.plist"
    meta = plistlib.loads(plist.read_bytes())
    if meta["CFBundleIdentifier"] != "com.ghosthub":
        raise ValueError("Expected the ordinary Ghosthub release bundle identity")
    # Keep the release identity, defaults domain, on-disk state and local registry.
    meta.update(GhosthubKwtVersion=version, GhosthubKwtSourceRevision=revision,
                GhosthubRemoteKwtSourceRevision=remote_revision,
                GhosthubKwtRequiresAbsentLocalSession=True, SUAllowsAutomaticUpdates=False,
                SUEnableAutomaticChecks=False)
    plist.write_bytes(plistlib.dumps(meta))
    run("codesign", "--force", "--sign", "-", helpers / "kwt-runtime")
    run("codesign", "--force", "--sign", "-", helper)
    run("codesign", "--force", "--sign", "-", app)
    run("codesign", "--verify", "--deep", "--strict", app)
    return app


def snapshot_existing(app, commands, backup):
    if not (app.exists() or any(os.path.lexists(path) for path in commands)):
        return
    if backup is None or not backup.is_absolute():
        raise ValueError("Replacing the app or CLI requires an absolute, new --backup-dir")
    backup.mkdir(parents=True, exist_ok=False, mode=0o700)
    if app.exists():
        # A zip keeps Launch Services from discovering a second installed app.
        run("ditto", "-c", "-k", "--keepParent", app, backup / "Ghosthub.zip")
        run("unzip", "-tq", backup / "Ghosthub.zip", stdout=subprocess.DEVNULL)
    originals = []
    for index, command in enumerate(commands):
        if os.path.lexists(command):
            target = backup / f"kwt-{index}"
            shutil.copy2(command, target, follow_symlinks=False)
            originals.append({"original": str(command), "backup": target.name})
    (backup / "cli-originals.json").write_text(json.dumps(originals, indent=2) + "\n")


def install_bundle(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".ghosthub-install-", dir=destination.parent) as dest:
        staged = Path(dest) / destination.name
        run("ditto", source, staged)
        run("codesign", "--verify", "--deep", "--strict", staged)
        if destination.exists():
            # Exchange both directories atomically on the target APFS filesystem.
            libc = ctypes.CDLL(None, use_errno=True)
            if libc.renamex_np(os.fsencode(staged), os.fsencode(destination), 2) != 0:
                raise OSError(ctypes.get_errno(), "Could not exchange application bundles")
        else:
            staged.rename(destination)


def install_cli(command, app):
    command.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".kwt-install-", dir=command.parent) as stage:
        wrapper = Path(stage) / "kwt"
        helper = shlex.quote(str(app / "Contents/Helpers/kwt"))
        wrapper.write_text(f'#!/bin/sh\nexec {helper} "$@"\n')
        wrapper.chmod(0o755)
        run(wrapper, "version", stdout=subprocess.DEVNULL)
        wrapper.replace(command)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", required=True, type=Path, help="Absolute path to the patched Git executable")
    parser.add_argument("--destination", type=Path, default=Path("/Applications/Ghosthub.app"))
    parser.add_argument("--cli", action="append", type=Path, help="kwt path on PATH (repeat for additional launchers)")
    parser.add_argument("--backup-dir", type=Path, help="New directory for an existing app and CLI rollback copies")
    parser.add_argument("--native-source", type=Path, help="Reuse a matching patched native source and its build cache")
    parser.add_argument("--dmg", type=Path, help="Cached, checksum-verified release image")
    args = parser.parse_args()
    commands = args.cli or [Path.home() / ".local/bin/kwt"]
    if os.environ.get("DEVELOPER_DIR"):
        os.environ["SDKROOT"] = run("xcrun", "--sdk", "macosx", "--show-sdk-path",
                                    capture_output=True, text=True).stdout.strip()
    if not args.git.is_absolute() or args.git.name != "git" or not os.access(args.git, os.X_OK):
        parser.error("--git must name an existing absolute git executable")
    if not args.destination.is_absolute() or args.destination.name != "Ghosthub.app" or args.destination.is_symlink():
        parser.error("--destination must be an absolute Ghosthub.app directory")
    if any(not command.is_absolute() or command.name != "kwt" or command.is_dir() for command in commands):
        parser.error("--cli must name an absolute kwt command")
    if args.destination.exists():
        with (args.destination / "Contents/Info.plist").open("rb") as plist:
            if plistlib.load(plist).get("CFBundleIdentifier") != "com.ghosthub":
                parser.error("Existing destination is not the ordinary Ghosthub application")
    STAGING.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix="gh-build-", dir=STAGING))
    app = build_app(args, stage)
    snapshot_existing(args.destination, commands, args.backup_dir)
    install_bundle(app, args.destination)
    for command in commands:
        install_cli(command, args.destination)
    print(f"Installed {args.destination}")
    for command in commands:
        print(f"kwt launcher: {command}")


if __name__ == "__main__":
    main()
