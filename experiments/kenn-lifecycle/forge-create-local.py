#!/usr/bin/env python3
"""Run the New Workspace browser check against a private local Forge process."""
import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("binary", type=Path)
args = p.parse_args()
binary = args.binary.resolve(strict=True)
output = Path("results/local").resolve(strict=True)
root = Path(tempfile.mkdtemp(dir=output, prefix="fn-"))
(root / "home").mkdir()
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
origin = f"http://127.0.0.1:{port}"
# macOS limits the entire Unix socket path to about 100 bytes.
socket_dir = tempfile.TemporaryDirectory(prefix="fs-", dir=os.environ["TMPDIR"])
tmux = ["tmux", "-f", "/dev/null", "-S", str(Path(socket_dir.name) / "tmux")]
config = root / "config.toml"
config.write_text(f'host = "127.0.0.1"\nport = {port}\ndata_dir = {json.dumps(str(root / "data"))}\n'
                  f'[mcp]\nenabled = false\n[tmux]\ncommand = {json.dumps(tmux)}\n')
env = dict(PATH=os.environ["PATH"], HOME=str(root / "home"), SHELL="/bin/sh",
           USER="fixture", TMPDIR=str(root), KENN_FORGE_HOME=str(root / "profile"),
           KWT_HOME=str(root / "kwt"), GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
with (root / "forge.log").open("w") as log, subprocess.Popen(
    [binary, "serve", "--config", config, "--disable-sync"], env=env, cwd=root, stdout=log, stderr=log,
) as server:
    try:
        for _ in range(90):
            if server.poll() is not None:
                raise RuntimeError(f"Forge exited. See {root / 'forge.log'}")
            try:
                with urlopen(origin + "/healthz", timeout=1) as health:
                    if json.load(health)["status"] == "ok":
                        break
            except (URLError, TimeoutError):
                pass
            time.sleep(.5)
        else:
            raise RuntimeError(f"Forge never became ready. See {root / 'forge.log'}")
        test_env = os.environ.copy()
        test_env.pop("KENN_FORGE_HOME", None)
        test_env["KENN_FORGE_TEST_ORIGIN"] = origin
        subprocess.run(["npx", "--no-install", "playwright", "test", "forge-create", "--output", root / "browser"],
                       env=test_env, check=True)
        print(f"Browser observation: {root / 'browser'}")
    finally:
        server.terminate()
        try:
            server.wait(timeout=12)
        except subprocess.TimeoutExpired:
            server.kill()
        subprocess.run([*tmux, "kill-server"], env=env, capture_output=True)
        socket_dir.cleanup()
