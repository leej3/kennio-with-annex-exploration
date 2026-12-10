"""Install the tested worktree build in a separate Mac Forge profile."""
import argparse
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--binary", required=True, type=Path, help="build-forge.sh output")
p.add_argument("--state", required=True, type=Path, help="new or existing profile on the work disk")
p.add_argument("--kata-home", required=True, type=Path, help="existing Forge service's Kata catalog")
args = p.parse_args()
home = Path.home()
prefix = home / ".local/opt/kenn/compat"
state = args.state.resolve()
catalog = args.kata_home.resolve()
if not (catalog / "config.toml").is_file() or not state.parent.is_dir():
    p.error("check the Kata catalog and mounted profile parent")
if not (prefix / "bin/git").is_file():
    p.error("install the scoped Git first")
version = subprocess.check_output([args.binary.resolve(), "version"], text=True)
if "4d6ec428-annex.2" not in version:
    p.error("expected the patched Forge build")
state.mkdir(mode=0o700, exist_ok=True)
binary = prefix / "bin/kenn-forge"
if binary.exists() and binary.read_bytes() != args.binary.read_bytes():
    p.error("existing Forge binary differs; unload the launch agent and move the old binary aside before retrying")
if not binary.exists():
    with tempfile.NamedTemporaryFile(dir=binary.parent, delete=False) as out:
        with args.binary.open("rb") as src:
            shutil.copyfileobj(src, out)
    os.chmod(out.name, 0o755)
    os.replace(out.name, binary)
config = state / "config.toml"
if not config.exists():
    config.write_text('host = "127.0.0.1"\nport = 8093\ndata_dir = ' + json.dumps(str(state)) +
                      '\n[mcp]\nenabled = false\n[tmux]\ncommand = ["tmux", "-L", "kenn-forge-annex"]\n'
                      '[roborev]\nendpoint = "http://127.0.0.1:7373"\n')
    config.chmod(0o600)
tools_path = ":".join(map(str, [prefix / "bin", home / ".local/bin", "/opt/homebrew/bin",
                               "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin"]))
label = "com.kenn.personal.forge-annex"
plist = home / "Library/LaunchAgents" / (label + ".plist")
settings = {
    "Label": label,
    "ProgramArguments": ["/bin/sh", "-c", 'test -f "$1" || exit 1; shift; exec "$@"',
                         "forge-annex", str(config), str(binary), "serve",
                         "--config", str(config), "--disable-sync"],
    "EnvironmentVariables": {"PATH": tools_path, "KATA_HOME": str(catalog),
                             "KENN_FORGE_HOME": str(state), "KWT_HOME": str(state / "kwt")},
    "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False}, "ThrottleInterval": 30,
    "Umask": 0o077,
    "StandardOutPath": str(home / "Library/Logs" / (label + ".log")),
    "StandardErrorPath": str(home / "Library/Logs" / (label + ".log")),
}
if plist.exists() and plistlib.loads(plist.read_bytes()) != settings:
    p.error(f"existing launch agent differs: {plist}")
if not plist.exists():
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps(settings))
    plist.chmod(0o600)
domain = f"gui/{os.getuid()}"
if subprocess.run(["launchctl", "print", f"{domain}/{label}"],
                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
    subprocess.run(["launchctl", "bootstrap", domain, plist], check=True)
print("Forge annex profile: http://127.0.0.1:8093/workspaces")
