#!/usr/bin/env python3
"""Run Forge Delete with a disposable submodule whose data comes from Aneksajo."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "https://hub.centerforopenneuroscience.org/leej3/codex-push-demo-20261013.git"
REVISION = "a568c722d705f9868d8750847e34a48d2264f4fa"
DIGEST = "88f3250343b9318865d9183acc314d29238a36ca3c1155a07196c6517f100859"
FILE = "annex-demo.txt"


def run(binary, test_agent):
    output = Path(__file__).resolve().parents[2] / "results/local"
    output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=output, prefix="forge-hub-"))
    print(f"Fixture at {root}", flush=True)
    # Give the fixture its own Forge profile, project registry and tmux server.
    # The optional Codex check uses the current user's normal CLI sign-in.
    with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"], prefix="fh-") as sockets:
        tmux = [shutil.which("tmux"), "-f", "/dev/null", "-S", str(Path(sockets) / "s")]
        env = dict(PATH=os.environ["PATH"], HOME=str(Path.home()) if test_agent else str(root / "home"),
                   SHELL="/bin/sh", USER="fixture", TERM="xterm-256color",
                   LANG="en_US.UTF-8", TMPDIR=sockets, KENN_FORGE_HOME=str(root / "profile"),
                   KWT_HOME=str(root / "registry"), GIT_CONFIG_GLOBAL="/dev/null",
                   GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
                   GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
                   GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid")
        (root / "home").mkdir()
        git = shutil.which("git")

        def command(args, cwd=root):
            return subprocess.check_output(args, cwd=cwd, env=env, text=True).strip()

        def child_checkout(path):
            command([git, "clone", "-q", "--no-checkout", "-c", "annex.private=true", URL, path])
            command([git, "-c", "core.hooksPath=/dev/null", "checkout", "-q", "--detach", REVISION], path)
            assert command([git, "config", "--local", "--get", "annex.private"], path) == "true"
            command([git, "annex", "init", "--quiet"], path)
            doc = path / FILE
            assert doc.is_symlink() and not doc.exists()
            key = command([git, "annex", "lookupkey", FILE], path)
            command([git, "annex", "checkpresentkey", key, "origin"], path)
            command([git, "annex", "get", "--from=origin", "--", FILE], path)
            assert hashlib.sha256(doc.read_bytes()).hexdigest() == DIGEST
            assert command([git, "remote"], path) == "origin"

        parent = root / "parent"
        command([git, "init", "-qb", "main", parent])
        (parent / ".gitmodules").write_text(f'[submodule "child"]\n\tpath = child\n\turl = {URL}\n')
        command([git, "add", ".gitmodules"], parent)
        command([git, "update-index", "--add", "--cacheinfo", f"160000,{REVISION},child"], parent)
        command([git, "commit", "-qm", "Record synthetic demo child"], parent)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        config = root / "config.toml"
        config.write_text(f'host = "127.0.0.1"\nport = {port}\ndata_dir = {json.dumps(str(root / "data"))}\n'
                          f'[mcp]\nenabled = false\n[tmux]\ncommand = {json.dumps(tmux)}\n')

        def api(path, data=None, method=None):
            body = json.dumps(data).encode() if data is not None else None
            req = Request(origin + path, data=body, headers={"Content-Type": "application/json"}, method=method)
            try:
                with urlopen(req, timeout=60) as response:
                    return json.loads(response.read() or "null")
            except HTTPError as exc:
                if path == "/healthz" and exc.code == 503:
                    raise
                raise RuntimeError(f"Forge returned {exc.code}: {exc.read().decode()}") from exc

        with (root / "forge.log").open("w") as log, subprocess.Popen(
            [binary, "serve", "--config", config, "--disable-sync"], env=env, cwd=root, stdout=log, stderr=log,
        ) as server:
            try:
                for _ in range(80):
                    if server.poll() is not None:
                        raise RuntimeError("Forge exited during startup")
                    try:
                        if api("/healthz")["status"] == "ok":
                            break
                    except URLError:
                        pass
                    time.sleep(.5)
                else:
                    raise RuntimeError("Forge never became ready")
                project = api("/api/v1/projects", {"local_path": str(parent), "display_name": "Hosted demo child"})
                workspace = api("/api/v1/projects/" + project["id"] + "/workspaces", {"branch": "review"})
                path = "/api/v1/workspaces/" + workspace["id"]
                for _ in range(80):
                    workspace = api(path)
                    if workspace["status"] == "ready":
                        break
                    if workspace["status"] == "error":
                        raise RuntimeError(workspace.get("error_message"))
                    time.sleep(.5)
                else:
                    raise RuntimeError("Workspace never became ready")
                checkout = Path(workspace["worktree_path"]).resolve()
                assert checkout.is_relative_to(root)
                child_checkout(checkout / "child")
                if test_agent:
                    agent_reply(api, path, tmux, command, checkout)
                api(path, method="DELETE")
                assert parent.is_dir() and not checkout.exists()
                assert "refs/heads/review" not in command([git, "for-each-ref", "--format=%(refname)"], parent).splitlines()
                child_checkout(root / "recovered")
                print("Forge Delete completed. A fresh private clone recovered 166 bytes from origin with SHA-256 " + DIGEST)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                subprocess.run([*tmux, "kill-server"], env=env, capture_output=True)


def agent_reply(api, path, tmux, command, checkout):
    target = next(t for t in api(path + "/runtime")["launch_targets"] if t["key"] == "codex")
    assert target["available"] and target["source"] == "builtin"
    session = api(path + "/runtime/sessions", {"target_key": "codex"})
    spec = api(path + "/runtime/sessions/" + session["key"] + "/attach-spec")
    assert spec["session_key"] == session["key"] and spec["target_key"] == "codex"
    tmux_target = "=" + spec["tmux_session"] + ":"
    payload = (checkout / "child" / FILE).read_bytes()
    assert hashlib.sha256(payload).hexdigest() == DIGEST
    nonce = secrets.token_hex(16)
    proof = hashlib.sha256(nonce.encode("ascii") + payload).hexdigest()[:24]
    prompt = (
        'Run /usr/bin/python3 "$HOME/.codex/skills/work-code-storage/scripts/check_work_code.py" '
        f'--path "$PWD/child/{FILE}". If it reports ready, use Python to read child/{FILE} in binary mode. '
        f'Compute its byte count, full SHA-256, and the first 24 hex digits of SHA-256 of the ASCII '
        f'string {nonce} immediately followed by the unchanged file bytes. Use the file on disk. '
        'Make no edits. Use the KENN-READ marker only for your final reply. Give one plain line '
        'with these space-separated fields: '
        'KENN-READ, byte count in decimal, full lowercase SHA-256, and the 24-digit proof.'
    )
    # A fresh proof checks that the agent opened the payload even though the
    # annex symlink itself contains the file size and the ordinary digest.
    answer = f"KENN-READ{len(payload)}{DIGEST}{proof}"
    deadline = time.monotonic() + 240
    submitted = False
    while time.monotonic() < deadline:
        for line in command([*tmux, "list-panes", "-t", tmux_target, "-F", "#{pane_id}\t#{pane_current_path}"]).splitlines():
            pane, cwd = line.split("\t", 1)
            if Path(cwd).resolve() != checkout:
                continue
            screen = command([*tmux, "capture-pane", "-p", "-S", "-100", "-t", pane])
            lower = screen.lower()
            if "hooks need review" in lower and "esc skip" in lower and not submitted:
                command([*tmux, "send-keys", "-t", pane, "Escape"])
                time.sleep(1)
            elif ("update available" in lower or "update is available" in lower) and "skip" in lower and not submitted:
                command([*tmux, "send-keys", "-t", pane, "Down", "Enter"])
                time.sleep(1)
            elif "trust" in lower and "folder" in lower and "enter" in lower and not submitted:
                # This is a newly created fixture with our own parent commit and a public text sample.
                command([*tmux, "send-keys", "-t", pane, "Enter"])
                time.sleep(1)
            elif not submitted and "codex" in lower and ("context" in lower or "gpt-" in lower):
                reply = api(path + "/runtime/agent-handoffs", {"session_key": session["key"], "message": prompt})
                assert reply["initial_message"]["state"] == "delivered"
                submitted = True
                print("Forge delivered the prompt to the Codex session.", flush=True)
            if submitted and "•" + answer in "".join(screen.split()):
                receipt = {"target": session["target_key"], "byte_count": len(payload), "sha256": DIGEST,
                           "challenge_ascii": nonce, "challenge_sha256_prefix": proof}
                print("Verified Forge agent file read:", json.dumps(receipt, sort_keys=True), flush=True)
                return receipt
        time.sleep(1)
    raise RuntimeError("Codex did not return the expected file digest and fresh byte challenge")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--test-agent", action="store_true", help="also start the signed-in, built-in Codex CLI")
    args = parser.parse_args()
    run(args.binary.resolve(strict=True), args.test_agent)
