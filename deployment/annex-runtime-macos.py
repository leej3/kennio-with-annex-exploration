#!/usr/bin/env python3
"""Install the locked scientific tools independently of the research checkout."""
import hashlib
import os
from pathlib import Path
import plistlib
import subprocess
import tempfile


def replace_link(link, target):
    if link.is_symlink() and link.readlink() == target:
        return
    with tempfile.TemporaryDirectory(dir=link.parent) as scratch:
        staged = Path(scratch) / "link"
        staged.symlink_to(target)
        os.replace(staged, link)


def install():
    project = Path(__file__).resolve().parents[1]
    disk = Path("/Volumes/work-code")
    info = plistlib.loads(subprocess.check_output(["diskutil", "info", "-plist", disk]))
    if info.get("MountPoint") != str(disk) or info.get("VolumeUUID") != "36E7473D-5A8C-412B-9429-6787A94E4CAA":
        raise SystemExit("Mount the enrolled work-code disk before installing the runtime")
    specs = {name: (project / name).read_bytes() for name in ("pixi.toml", "pixi.lock")}
    digest = hashlib.sha256(b"\0".join(specs.values())).hexdigest()
    store = disk / "workspaces/toolchains/kenn-annex"
    release = store / digest
    release.mkdir(parents=True, exist_ok=True)
    for name, data in specs.items():
        path = release / name
        if not path.exists():
            with tempfile.NamedTemporaryFile(dir=release, delete=False) as new:
                new.write(data)
            os.replace(new.name, path)
        if path.read_bytes() != data:
            raise SystemExit(f"Unexpected installed manifest contents at {path}")
    manifest = release / "pixi.toml"
    subprocess.run(["pixi", "install", "--locked", "--manifest-path", manifest], check=True)
    subprocess.run(["pixi", "run", "--locked", "--manifest-path", manifest,
                    "datalad", "--version"], cwd=release, check=True)
    annex_version = subprocess.check_output(["pixi", "run", "--locked", "--manifest-path", manifest,
                                            "git", "annex", "version", "--raw"], cwd=release, text=True)
    print(f"git-annex {annex_version.strip()}")

    prefix = Path.home() / ".local/opt/kenn/compat"
    (prefix / "bin").mkdir(parents=True, exist_ok=True)
    active = prefix / "annex-runtime"
    if os.path.lexists(active) and (not active.is_symlink() or active.readlink().parent != store):
        raise SystemExit(f"Unexpected runtime already at {active}")
    binaries = Path(".pixi/envs/default/bin")
    links = {}
    for name in ("git-annex", "datalad"):
        path = prefix / "bin" / name
        target = active / binaries / name
        if os.path.lexists(path) and (not path.is_symlink() or
                                      path.readlink() not in (target, project / binaries / name)):
            raise SystemExit(f"Unexpected existing launcher at {path}")
        links[path] = target
    replace_link(active, release)
    for path, target in links.items():
        replace_link(path, target)
    print(f"Installed scientific runtime at {release}")


if __name__ == "__main__":
    install()
