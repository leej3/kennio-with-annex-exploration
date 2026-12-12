"""Compare stock and deployed Git worktree removal in fresh, local fixtures."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


def run(argv, *, cwd, env, failure=None):
    p = subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True)
    if failure is None and p.returncode != 0:
        raise RuntimeError(f"{argv} failed in {cwd}: {p.stderr}")
    if failure is not None and (not p.returncode or failure not in p.stderr):
        raise RuntimeError(f"{argv} expected failure containing {failure!r}: {p.stderr}")
    return p.stdout.strip()


def sample(root, git, *, annex, patched):
    root.mkdir()
    home = root / "home"
    home.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "DATALAD_", "ANNEX_"))}
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
               PATH=str(git.parent) + os.pathsep + env["PATH"], GIT_CONFIG_NOSYSTEM="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
               GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid", LC_ALL="C")
    main = root / "main"
    main.mkdir()

    def g(*args, cwd=main, failure=None):
        return run([git, *args], cwd=cwd, env=env, failure=failure)

    g("init", "-q", "-b", "main")
    g("config", "core.hooksPath", os.devnull)
    if annex:
        g("config", "--local", "annex.private", "true")
        g("annex", "init", "private-matrix")
        assert g("config", "--local", "annex.private") == "true" and not g("remote")

    data = b"Disposable reference measurement.\n"
    (main / ".gitignore").write_text("generated/\n")
    (main / "tracked.txt").write_text("Saved.\n")
    (main / "payload.bin").write_bytes(data)
    if annex:
        g("annex", "add", "--force-large", "--backend=SHA256E", "--", "payload.bin")
        assert (main / "payload.bin").is_symlink()
        key = g("annex", "lookupkey", "payload.bin")
        obj = main / g("annex", "contentlocation", key)
    else:
        g("add", "--", "payload.bin")
    g("add", "--", ".gitignore", "tracked.txt")
    g("commit", "-qm", "Add disposable files")
    if not annex:
        oid = g("rev-parse", "HEAD:payload.bin")
        obj = main / ".git/objects" / oid[:2] / oid[2:]
    assert obj.is_file()
    ancestors = [obj]
    store = main / (".git/annex/objects" if annex else ".git/objects")
    while ancestors[-1] != store:
        ancestors.append(ancestors[-1].parent)
        assert ancestors[-1].is_relative_to(store)
    modes = [stat.S_IMODE(p.stat().st_mode) for p in ancestors]
    digest = hashlib.sha256(obj.read_bytes()).hexdigest()
    def check_shared():
        assert [stat.S_IMODE(p.stat().st_mode) for p in ancestors] == modes
        assert hashlib.sha256(obj.read_bytes()).hexdigest() == digest
        assert (main / "payload.bin").read_bytes() == data

    observations = {}
    def checkout(name, *, relative=False):
        path = root / name
        argv = ["worktree", "add"]
        if relative:
            argv.append("--relative-paths")
        g(*argv, "-b", name, str(path))
        if annex:
            g("annex", "info", cwd=path)
            assert (path / ".git").is_symlink()
        else:
            assert (path / ".git").is_file() and not (path / ".git").is_symlink()
        assert (path / "payload.bin").read_bytes() == data
        return path

    def admin(path):
        return main / ".git/worktrees" / path.name

    def remove(path, *flags, failure=None):
        g("worktree", "remove", *flags, "--", str(path), failure=failure)
        if failure is None:
            assert not path.exists() and not admin(path).exists()
        check_shared()

    for name, setting, kind in [
        ("clean", None, "clean"), ("ignored", None, "ignored"),
        ("ignored-hidden", "no", "ignored"), ("tracked", None, "modified"),
        ("staged", None, "staged"), ("untracked", None, "untracked"),
        ("untracked-hidden", "no", "untracked"),
    ]:
        path = checkout(name)
        head = g("rev-parse", f"refs/heads/{name}")
        if setting:
            g("config", "status.showUntrackedFiles", setting)
        if kind == "ignored":
            sentinel = path / "generated/scratch.bin"
            sentinel.parent.mkdir()
            sentinel.write_bytes(data)
            g("check-ignore", "generated/scratch.bin", cwd=path)
        if kind in ("modified", "staged", "untracked"):
            sentinel = path / ("new.bin" if kind == "untracked" else "tracked.txt")
            sentinel.write_bytes(data)
            if kind == "staged":
                g("add", "--", "tracked.txt", cwd=path)
        refuses = kind in ("modified", "staged", "untracked") and not (
            kind == "untracked" and setting == "no" and not patched)
        if refuses:
            remove(path, failure="modified or untracked files")
            assert sentinel.read_bytes() == data and admin(path).is_dir()
            remove(path, "--force")
            observations[name] = "refused; explicit force removed checkout"
        else:
            remove(path)
            observations[name] = "removed"
        assert g("rev-parse", f"refs/heads/{name}") == head
        if setting:
            g("config", "--unset", "status.showUntrackedFiles")

    locked = checkout("locked")
    g("worktree", "lock", "--reason", "disposable lock", str(locked))
    for flags in ((), ("--force",)):
        remove(locked, *flags, failure="locked working tree")
        assert (locked / "payload.bin").read_bytes() == data and admin(locked).is_dir()
    remove(locked, "--force", "--force")
    observations["locked"] = "default and single force refused; double force removed checkout"

    path = checkout("moved", relative=True)
    registration = admin(path)
    dest = root / "deeper/path/moved"
    dest.parent.mkdir(parents=True)
    (path / "local-only.txt").write_bytes(data)
    g("worktree", "move", "--relative-paths", "--", str(path), str(dest))
    assert not path.exists() and (dest / ".git").is_symlink() == annex
    backlink = Path((registration / "gitdir").read_text().strip())
    assert not backlink.is_absolute() and backlink.name == ".git"
    assert (registration / backlink.parent).resolve() == dest.resolve()
    assert g("rev-parse", "--absolute-git-dir", cwd=dest) == str(registration)
    assert g("symbolic-ref", "--short", "HEAD", cwd=dest) == "moved"
    assert (dest / "local-only.txt").read_bytes() == data and (dest / "payload.bin").read_bytes() == data
    (dest / "local-only.txt").unlink()
    g("worktree", "remove", "--", str(dest))
    assert not dest.exists() and not registration.exists()
    check_shared()
    observations["normal_move"] = "relative backlink updated; .git representation, local edit, branch and payload preserved"

    path = checkout("wrong-target")
    sibling = checkout("sibling")
    entry = path / ".git"
    original = entry.readlink() if annex else entry.read_bytes()
    entry.unlink()
    if annex:
        entry.symlink_to(admin(sibling), target_is_directory=True)
    else:
        entry.write_text(f"gitdir: {admin(sibling)}\n")
    for flags in ((), ("--force",)):
        remove(path, *flags, failure="does not point back")
    assert admin(path).is_dir() and admin(sibling).is_dir() and sibling.exists()
    entry.unlink()
    if annex:
        entry.symlink_to(original, target_is_directory=True)
    else:
        entry.write_bytes(original)
    backlink_file = admin(path) / "gitdir"
    original_backlink = backlink_file.read_bytes()
    backlink_file.write_text(str(root / "unregistered/.git") + "\n")
    remove(path, "--force", failure="not a working tree")
    assert entry.exists() and admin(path).is_dir()
    if annex:
        backlink_file.write_text(str(path) + "\n")
        remove(path, "--force", failure="invalid worktree backlink")
        g("worktree", "move", str(path), str(root / "invalid-move"), failure="invalid worktree backlink")
        assert entry.is_symlink() and not (root / "invalid-move").exists()
    backlink_file.write_bytes(original_backlink)
    remove(path)
    remove(sibling)
    observations["identity"] = "wrong admin and displaced backlink refused, including force"
    if annex:
        observations["malformed_backlink"] = "checkout directory without /.git refused on force removal and move"

    # A read-only parent inside the checkout tests Git's real deletion error.
    # Keep the marker inside an ignored directory so the native removal runs.
    path = checkout("permissions")
    guard = path / "generated"
    guard.mkdir()
    marker = guard / "retained"
    marker.write_bytes(data)
    guard.chmod(0o555)
    try:
        if os.access(guard, os.W_OK):
            raise RuntimeError("Permission probe requires a non-root user with ordinary filesystem permissions")
        remove(path, failure="failed to delete")
        assert marker.read_bytes() == data and stat.S_IMODE(guard.stat().st_mode) == 0o555
        assert not admin(path).exists()
    finally:
        guard.chmod(0o755)
    observations["permission_error"] = "nonzero; residual file retained; Git removed the administrative entry"

    child = root / "child-source"
    child.mkdir()
    g("init", "-q", "-b", "main", cwd=child)
    (child / "measurement.txt").write_bytes(data)
    g("add", "measurement.txt", cwd=child)
    g("commit", "-qm", "Save child measurement", cwd=child)
    g("-c", "protocol.file.allow=always", "submodule", "add", str(child), "child")
    g("commit", "-qm", "Record child commit")
    path = checkout("with-child")
    g("-c", "protocol.file.allow=always", "submodule", "update", "--init", cwd=path)
    error = "working trees containing submodules cannot be moved or removed"
    if patched:
        remove(path, failure="working trees containing submodules cannot be removed")
        g("worktree", "move", str(path), str(root / "child-move"))
        path = root / "child-move"
    else:
        remove(path, failure=error)
        g("worktree", "move", str(path), str(root / "child-move"), failure=error)
    assert (path / "child/measurement.txt").read_bytes() == data
    remove(path, "--force")
    assert (child / "measurement.txt").read_bytes() == data
    observations["populated_submodule"] = ("move passed" if patched else "move refused") + ", ordinary removal refused, original child intact after force"

    observations["shared_store"] = "object bytes and file/directory modes unchanged"
    observations["retained_branches"] = sorted(g("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines())
    return observations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, default=Path(".pixi/envs/default/bin/git"))
    parser.add_argument("--output", type=Path, default=Path("results/local"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="git-removal-", dir=args.output.resolve()))
    # Preserve each binary's invocation path, including build-tree wrappers.
    baseline, candidate = args.baseline.absolute(), args.candidate.absolute()
    result = {"baseline_git": subprocess.check_output([baseline, "--version"], text=True).strip(),
              "candidate_git": subprocess.check_output([candidate, "--version"], text=True).strip(),
              "git_annex": subprocess.check_output([shutil.which("git-annex"), "version", "--raw"], text=True).strip()}
    for name, executable, annex, patched in [("stock_plain", baseline, False, False),
                                             ("deployed_plain", candidate, False, True),
                                             ("deployed_private_annex", candidate, True, True)]:
        result[name] = sample(root / name, executable, annex=annex, patched=patched)
    (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"All comparisons passed. Fixtures and result retained at {root}")


if __name__ == "__main__":
    main()
