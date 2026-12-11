#!/usr/bin/env python3
"""Upgrade an enrolled macOS Forge spoke and move its managed Git storage."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import sqlite3
import stat
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import urlopen


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def loaded(label):
    return subprocess.run(["launchctl", "print", f"{domain}/{label}"],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def ready():
    try:
        with urlopen(f"http://127.0.0.1:{args.port}/healthz", timeout=1) as response:
            health = json.load(response)
        return health.get("status") == "ok" and health.get("version") == version
    except (OSError, ValueError):
        return False


def pending_volume_approval():
    """Identify a live enrolled listener stalled on work-code after a macOS prompt."""
    origin = f"http://127.0.0.1:{args.port}"
    with urlopen(origin + "/livez", timeout=2) as live:
        response = json.load(live)
    if response.get("status") != "ok" or response.get("version") != version:
        return False
    try:
        with urlopen(origin + "/healthz", timeout=2):
            return False
    except HTTPError as err:
        if err.code != 503 or json.load(err).get("details", {}).get("reason") != "starting":
            return False

    job = run("launchctl", "print", f"{domain}/{args.label}", capture_output=True, text=True).stdout
    match = re.search(r"^\s*pid = (\d+)\s*$", job, re.MULTILINE)
    if not match:
        return False
    pid = match.group(1)
    if run("/bin/ps", "-p", pid, "-o", "comm=", capture_output=True, text=True).stdout.strip() != str(binary):
        return False
    listener = run("/usr/sbin/lsof", "-nP", "-a", "-p", pid, f"-iTCP:{args.port}", "-sTCP:LISTEN",
                   "-Fp", capture_output=True, text=True).stdout.splitlines()
    if "p" + pid not in listener:
        return False
    with binary.open("rb") as installed, source.open("rb") as candidate:
        if hashlib.file_digest(installed, "sha256").digest() != hashlib.file_digest(candidate, "sha256").digest():
            return False
    # tccd may keep a single outstanding dialog across restarts at this path.
    predicate = ('subsystem == "com.apple.TCC" AND eventMessage CONTAINS "AUTHREQ_PROMPTING" '
                 'AND eventMessage CONTAINS "kTCCServiceSystemPolicyRemovableVolumes"')
    predicate += f' AND eventMessage CONTAINS "{binary}"'
    def prompted(window):
        events = run("/usr/bin/log", "show", "--last", window, "--style", "compact", "--predicate", predicate,
                     timeout=30, capture_output=True, text=True).stdout
        return f"subject=Sub:{{{binary}}}" in events

    if prompted("1h"):
        return True
    # A previous version at the same path can leave its volume request pending
    # for hours. Confirm the new service actually waits on that volume too.
    if not prompted("1d"):
        return False
    children = subprocess.run(["/usr/bin/pgrep", "-P", pid], capture_output=True, text=True).stdout.splitlines()
    for child in children:
        command = subprocess.run(["/bin/ps", "-p", child, "-o", "comm="], capture_output=True, text=True).stdout.strip()
        if Path(command).name != "git":
            continue
        cwd = subprocess.run(["/usr/sbin/lsof", "-nP", "-a", "-p", child, "-d", "cwd", "-Fn"],
                             capture_output=True, text=True, timeout=6).stdout.splitlines()
        if not any(line.startswith("n" + str(mount) + "/") for line in cwd):
            continue
        sample = subprocess.run(["/usr/bin/sample", child, "1", "10", "-file", "/dev/stdout"],
                                capture_output=True, text=True, timeout=6)
        if sample.returncode == 0 and "strbuf_getcwd " in sample.stdout and "__open_nocancel " in sample.stdout:
            return True
    return False


def bootstrap(path):
    # On macOS, bootout can return while launchd is still retiring its label.
    for attempt in range(25):
        result = subprocess.run(["launchctl", "bootstrap", domain, path], capture_output=True)
        if result.returncode == 0:
            return
        if result.returncode != 5 or attempt == 24:
            raise RuntimeError(result.stderr.decode().strip())
        time.sleep(0.5)


def inventory(tree):
    entries = {}
    for path in tree.rglob("*"):
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            value = os.readlink(path)
        elif stat.S_ISREG(mode):
            with path.open("rb") as src:
                value = hashlib.file_digest(src, "sha256").hexdigest()
        elif stat.S_ISDIR(mode):
            value = None
        else:
            raise ValueError(f"unexpected special file: {path}")
        entries[str(path.relative_to(tree))] = (mode, value)
    return entries


def backup_database(path, backup):
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as source:
        temporary = backup.with_suffix(".partial")
        with sqlite3.connect(temporary) as dest:
            source.backup(dest)
            if dest.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise ValueError(f"incomplete database backup: {backup}")
        os.replace(temporary, backup)


def atomic_copy(source, dest):
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
        temp = Path(out.name)
    try:
        shutil.copy2(source, temp)
        os.replace(temp, dest)
    finally:
        temp.unlink(missing_ok=True)


def attach_storage(name):
    old, new = state / name, storage / name
    if old.is_symlink() and old.resolve(strict=True) == new:
        return
    if old.is_symlink() or new.exists():
        raise ValueError(f"inspect existing storage before migration: {old}, {new}")
    if old.exists():
        staged = backup / (name + ".copy")
        shutil.copytree(old, staged, symlinks=True)
        if inventory(old) != inventory(staged):
            raise ValueError(f"copy verification failed: {staged}")
        staged.rename(new)
        old.rename(local_backup / name)
    else:
        new.mkdir(mode=0o700)
    old.symlink_to(new, target_is_directory=True)


p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--binary", type=Path, required=True)
p.add_argument("--startup-timeout", type=int, default=120, help="seconds to wait for health and macOS removable-volume approval")
p.add_argument("--keep-pending-volume-approval", action="store_true",
               help="keep a verified live candidate at its normal path if macOS is awaiting removable-volume approval")
p.add_argument("--storage", type=Path, required=True, help="external parent for clones and worktrees")
p.add_argument("--label", default="com.kenn.pilot.forge-mac")
p.add_argument("--retire-label", default="com.kenn.personal.forge-annex")
p.add_argument("--port", type=int, default=8092)
args = p.parse_args()
if args.startup_timeout <= 0:
    p.error("--startup-timeout must be positive")
os.umask(0o077)
home = Path.home()
domain = f"gui/{os.getuid()}"
agents = home / "Library/LaunchAgents"
plist = agents / (args.label + ".plist")
old_plist = plist.read_bytes()
job = plistlib.loads(old_plist)
state = Path(job["EnvironmentVariables"]["KENN_FORGE_HOME"]).resolve(strict=True)
storage = args.storage.resolve()
mount = storage.parent
while not mount.is_mount():
    mount = mount.parent
if mount == Path("/"):
    p.error("mount the external work disk before selecting storage")
disk = plistlib.loads(run("diskutil", "info", "-plist", mount, capture_output=True).stdout)
uuid = disk["VolumeUUID"]
if mount != Path("/Volumes/work-code") or uuid.upper() != "36E7473D-5A8C-412B-9429-6787A94E4CAA":
    p.error("work-code volume UUID mismatch")
if not storage.parent.is_dir() or not (state / "forge.db").is_file():
    p.error("missing work disk service directory or enrolled spoke database")
storage.mkdir(mode=0o700, exist_ok=True)
binary = home / ".local/opt/kenn/compat/bin/kenn-forge"
source = args.binary.resolve(strict=True)
version = subprocess.check_output([source, "version"], text=True).split()[1]
if not version.startswith("4d6ec428-annex."):
    p.error("expected the locally verified Forge candidate")
backup = Path(tempfile.mkdtemp(prefix="upgrade-", dir=storage))
local_backup = state / backup.name
local_backup.mkdir(mode=0o700)
shutil.copy2(plist, backup / "spoke.plist")
shutil.copy2(state / "config.toml", backup / "config.toml")
if binary.exists():
    shutil.copy2(binary, backup / "previous-compat-binary")
cmd = job["ProgramArguments"]
# Keep the enrolled spoke's credential loader, flags, private home and public origin.
guard = 'actual=$(/usr/sbin/diskutil info -plist "$1" | /usr/bin/plutil -extract VolumeUUID raw -o - -); [ "$actual" = "$2" ] || exit 1; shift 2; exec "$@"'
if cmd[:3] == ["/bin/sh", "-c", guard]:
    cmd = cmd[6:]
matches = [i for i, part in enumerate(cmd) if Path(part).name == "kenn-forge"]
if len(matches) != 1 or "serve" not in cmd:
    p.error("cannot identify the installed spoke's Forge serve command")
cmd[matches[0]] = str(binary)
job["ProgramArguments"] = ["/bin/sh", "-c", guard, "forge-spoke", str(mount), uuid, *cmd]
env = job["EnvironmentVariables"]
env["PATH"] = ":".join(dict.fromkeys([str(binary.parent), *env["PATH"].split(":")]))
sibling_plist = agents / (args.retire_label + ".plist")
sibling_was_loaded = loaded(args.retire_label)
spoke_was_loaded = loaded(args.label)
if sibling_was_loaded:
    run("launchctl", "bootout", f"{domain}/{args.retire_label}")
if spoke_was_loaded:
    run("launchctl", "bootout", f"{domain}/{args.label}")
switched = False
waiting_for_volume = False
try:
    backup_database(state / "forge.db", backup / "forge.db")
    for name in ("clones", "worktrees"):
        attach_storage(name)
    if source != binary:
        atomic_copy(source, binary)
    (backup / "new.plist").write_bytes(plistlib.dumps(job))
    atomic_copy(backup / "new.plist", plist)
    bootstrap(plist)
    deadline = time.monotonic() + args.startup_timeout
    while time.monotonic() < deadline:
        if ready():
            break
        time.sleep(0.5)
    else:
        waiting_for_volume = args.keep_pending_volume_approval and pending_volume_approval()
        if not waiting_for_volume and not ready():
            raise RuntimeError("upgraded spoke did not pass its health check")
    if sibling_plist.exists():
        shutil.move(sibling_plist, backup / "retired.plist")
    switched = True
finally:
    if not switched:
        if loaded(args.label):
            run("launchctl", "bootout", f"{domain}/{args.label}")
        atomic_copy(backup / "spoke.plist", plist)
        if (backup / "previous-compat-binary").exists():
            atomic_copy(backup / "previous-compat-binary", binary)
        if (backup / "forge.db").exists():
            for suffix in ("", "-wal", "-shm"):
                path = state / ("forge.db" + suffix)
                if path.exists():
                    path.rename(local_backup / path.name)
            atomic_copy(backup / "forge.db", state / "forge.db")
        for name in ("clones", "worktrees"):
            path = state / name
            if (local_backup / name).exists():
                if path.is_symlink():
                    path.unlink()
                (local_backup / name).rename(path)
        if spoke_was_loaded:
            bootstrap(plist)
        if sibling_was_loaded:
            bootstrap(sibling_plist)
status = "waiting for macOS removable-volume approval (readiness HTTP 503)" if waiting_for_volume else "ready"
print(f"Forge {version} on 127.0.0.1:{args.port} is {status}. Backup: {backup}")
