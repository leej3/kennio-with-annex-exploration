"""Configure the review daemon on a Mac that already has the pinned CLI."""
import argparse
import os
from pathlib import Path
import plistlib
import shlex
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("data", type=Path, help="persistent directory on the work disk")
args = parser.parse_args()
data = args.data.resolve()
if not data.parent.is_dir():
    parser.error("create the parent on the mounted work disk first")
home = Path.home()
binary = home / ".local/opt/kenn/roborev-0.78.0/roborev"
if not os.access(binary, os.X_OK):
    parser.error("install the pinned RoboRev release first")


def provision(path, content, mode):
    if path.exists() or path.is_symlink():
        if path.is_symlink() or path.read_bytes() != content:
            raise SystemExit(f"existing settings differ: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        os.fchmod(stream.fileno(), mode)
        stream.write(content)


data.mkdir(mode=0o700, exist_ok=True)
config = data / "config.toml"
if not config.exists():
    provision(config, b'default_agent = "codex"\n\n[web]\nlisten = "127.0.0.1:7374"\n', 0o600)
env_path = ":".join(map(str, [
    home / ".local/opt/kenn/compat/bin", home / ".local/bin",
    "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin",
]))
cli = home / ".local/bin/roborev"
script = f"""#!/bin/sh
export ROBOREV_DATA_DIR={shlex.quote(str(data))}
if [ ! -f "$ROBOREV_DATA_DIR/config.toml" ]; then
    echo "Mount the RoboRev data volume first." >&2
    exit 1
fi
exec {shlex.quote(str(binary))} "$@"
"""
provision(cli, script.encode(), 0o755)
label = "com.kenn.personal.roborev"
plist = home / "Library/LaunchAgents" / f"{label}.plist"
settings = {
    "Label": label,
    "ProgramArguments": [str(cli), "daemon", "run", "--addr", "127.0.0.1:7373"],
    "EnvironmentVariables": {"PATH": env_path},
    "RunAtLoad": True,
    "KeepAlive": {"SuccessfulExit": False},
    "ThrottleInterval": 30,
    "Umask": 0o077,
    "StandardOutPath": str(home / "Library/Logs/com.kenn.personal.roborev.log"),
    "StandardErrorPath": str(home / "Library/Logs/com.kenn.personal.roborev.log"),
}
provision(plist, plistlib.dumps(settings), 0o600)
domain = f"gui/{os.getuid()}"
if subprocess.run(["launchctl", "print", f"{domain}/{label}"],
                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
    subprocess.run(["launchctl", "bootstrap", domain, plist], check=True)
print(f"{cli} daemon status")
