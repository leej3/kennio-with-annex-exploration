#!/usr/bin/env python3
"""Upgrade the existing Debian Forge hub and select its enrolled workspace host."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import shlex
import sqlite3
import subprocess
import tempfile
import time
import tomllib
import urllib.error
import urllib.request

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("binary", type=Path)
parser.add_argument("--sha256", required=True)
parser.add_argument("--version", required=True)
parser.add_argument("--target", required=True, help="enrolled spoke HTTPS origin")
args = parser.parse_args()
os.umask(0o077)
if not re.fullmatch(r"[0-9A-Za-z.-]+", args.version):
    parser.error("invalid build version")
with args.binary.open("rb") as binary:
    if hashlib.file_digest(binary, "sha256").hexdigest() != args.sha256:
        parser.error("binary checksum mismatch")
actual = subprocess.check_output([args.binary.resolve(), "version"], text=True)
if not actual.startswith("kenn-forge " + args.version + " "):
    parser.error("binary version mismatch")

home = Path.home()
state = home / ".local/share/kenn/forge"
cfg = state / "config.toml"
units = home / ".config/systemd/user"
override = units / "kenn-forge.service.d/zz-personal-build.conf"
installed = home / ".local/opt/kenn" / ("forge-" + args.version) / "kenn-forge"
cfg_data = tomllib.loads(cfg.read_text())
fleet = cfg_data["fleet"]
if (fleet.get("role") != "hub" or not fleet.get("enabled")
        or args.target not in {m["base_url"] for m in fleet["members"]}):
    parser.error("target must be a member of the running fleet hub")
if cfg_data.get("host") != "127.0.0.1" or cfg_data.get("port") != 8091:
    parser.error("installer expects the existing loopback hub on 8091")
original = cfg.read_text()
workspace_table = re.compile(r"(?m)^\[workspaces\][ \t]*$")
if len(workspace_table.findall(original)) != 1:
    parser.error("missing or duplicate workspaces table")
# Replace the value inside this table, leaving all other settings in place.
start = workspace_table.search(original).end()
end = re.search(r"(?m)^\[", original[start:])
stop = start + end.start() if end else len(original)
body = original[start:stop]
line = "default_execution_target = " + json.dumps(args.target)
key = re.compile(r"(?m)^\s*default_execution_target\s*=.*$")
updated = original[:start] + (key.sub("\n" + line, body, count=1) if key.search(body)
                              else "\n" + line + body) + original[stop:]
assert tomllib.loads(updated)["workspaces"]["default_execution_target"] == args.target

def service(*cmd):
    subprocess.run(["systemctl", "--user", *cmd], check=True)

def write(path, content, mode=0o600):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(content)
    temp = Path(f.name)
    temp.chmod(mode)
    temp.replace(path)

def install_cli():
    cli = home / ".local/bin/kenn-forge"
    cli.parent.mkdir(parents=True, exist_ok=True)
    marker = "# CLI for the enrolled Forge hub"
    if cli.exists() and (cli.is_symlink() or marker.encode() not in cli.read_bytes()[:120]):
        raise RuntimeError(f"existing CLI differs: {cli}")
    content = ("#!/bin/sh\n" + marker + "\n"
               + 'export KENN_FORGE_HOME="${KENN_FORGE_HOME:-$HOME/.local/share/kenn/forge}"\n'
               + "exec " + shlex.quote(str(installed)) + ' "$@"\n')
    write(cli, content.encode(), 0o755)


def health():
    with urllib.request.urlopen("http://127.0.0.1:8091/healthz", timeout=3) as response:
        return json.load(response)

before = health()
installed.parent.mkdir(parents=True, exist_ok=True)
if installed.exists() and not args.binary.samefile(installed):
    with installed.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != args.sha256:
            parser.error("a different binary already uses that version")
if not installed.exists():
    write(installed, args.binary.read_bytes(), 0o755)
override.parent.mkdir(parents=True, exist_ok=True)
new_unit = ("[Service]\nExecStart=\nExecStart=" + str(installed)
            + " serve --host 127.0.0.1 --port 8091\n").encode()
if (before.get("version") == args.version and original == updated
        and override.exists() and override.read_bytes() == new_unit):
    install_cli()
    print("Hub already serves", args.version)
    raise SystemExit(0)

backups = home / ".local/state/kenn-forge-backups"
backups.mkdir(mode=0o700, parents=True, exist_ok=True)
backup = Path(tempfile.mkdtemp(prefix="hub-", dir=backups))
shutil.copy2(cfg, backup / "config.toml")
if override.exists():
    shutil.copy2(override, backup / override.name)
for filename in ("auth_token", "node_id", "federation-credentials.json", "federation-enrollments.json"):
    shutil.copy2(state / filename, backup / filename)
print("Private rollback snapshot:", backup, flush=True)
service("stop", "kenn-forge")
database = state / "forge.db"
db_backed_up = False
try:
    with sqlite3.connect(database) as src, sqlite3.connect(backup / "forge.db") as dest:
        src.backup(dest)
        if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("database backup failed integrity check")
    db_backed_up = True
    write(cfg, updated.encode())
    write(override, new_unit)
    service("daemon-reload")
    service("start", "kenn-forge")
    for _ in range(45):
        try:
            reply = health()
            if reply.get("status") == "ok" and reply.get("version") == args.version:
                install_cli()
                print("Hub ready:", args.version)
                break
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(1)
    else:
        raise RuntimeError("upgraded hub did not report the expected version")
except BaseException:
    service("stop", "kenn-forge")
    if db_backed_up:
        for suffix in ("-wal", "-shm"):
            Path(str(database) + suffix).unlink(missing_ok=True)
        shutil.copy2(backup / "forge.db", database)
    for saved in backup.iterdir():
        if saved.name not in ("forge.db", override.name):
            shutil.copy2(saved, state / saved.name)
    if (backup / override.name).exists():
        shutil.copy2(backup / override.name, override)
    else:
        override.unlink(missing_ok=True)
    service("daemon-reload")
    service("start", "kenn-forge")
    raise
