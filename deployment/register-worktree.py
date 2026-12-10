#!/usr/bin/env python3
"""Register an existing linked checkout at its current path in the local Forge profile."""
import argparse
import json
from pathlib import Path
import subprocess
from urllib import error, request

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("checkout", type=Path)
p.add_argument("--port", type=int, default=8093)
args = p.parse_args()
git = Path.home() / ".local/opt/kenn/compat/bin/git"
base = f"http://127.0.0.1:{args.port}/api/v1"


def call(path, body=None):
    req = request.Request(base + path, data=json.dumps(body).encode() if body else None,
                          headers={"Content-Type": "application/json"})
    try:
        with request.urlopen(req, timeout=20) as response:
            return json.load(response)
    except error.HTTPError as exc:
        raise SystemExit(f"Forge returned {exc.code}: {json.load(exc).get('detail')}") from None


def query(repo, *args):
    return subprocess.check_output([git, "-C", repo, *args], text=True).strip()


def common(repo):
    return Path(query(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")).resolve()


checkout = Path(query(args.checkout, "rev-parse", "--show-toplevel")).resolve()
owner = common(checkout)
if owner == Path(query(checkout, "rev-parse", "--absolute-git-dir")).resolve():
    p.error("select a linked checkout")
branch = query(checkout, "branch", "--show-current")
if not branch:
    # Match the label Forge uses when it discovers a detached checkout.
    branch = "detached/" + query(checkout, "rev-parse", "--verify", "HEAD")[:12]
matches = []
for project in call("/projects")["projects"] or []:
    path = Path(project["local_path"])
    if not path.is_dir():
        continue
    try:
        same_repository = common(path) == owner
    except subprocess.CalledProcessError:
        continue
    if same_repository:
        matches.append(project["id"])
if len(matches) != 1:
    p.error("add the main repository to this Forge profile and verify it has one project entry")
row = call(f"/projects/{matches[0]}/worktrees", {"branch": branch, "path": str(checkout)})
print(f"Registered {row['path']} as {row['id']}")
