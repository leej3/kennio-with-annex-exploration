#!/usr/bin/env python3
"""Exercise a nested worktree move without a remote content source."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile


CHILD = Path("installed/child")
GRANDCHILD = CHILD / "grandchild"
EMBEDDED = Path("embedded")
ABSENT = Path("uninstalled")
INSTALLED = (Path("."), CHILD, GRANDCHILD, EMBEDDED)
EDITED = b"Uncommitted edit to the unlocked measurement.\n"


class Fixture:
    def __init__(self, root, git):
        self.root = root
        self.git_binary = git
        home = root / "home"
        template = root / "template"
        home.mkdir()
        template.mkdir()
        (template / "config").write_text("[annex]\n\tprivate = true\n")
        self.env = {
            "HOME": str(home),
            "PATH": os.pathsep.join((str(git.parent), os.environ["PATH"])),
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_AUTHOR_NAME": "Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
            "NO_SET_GIT_TEMPLATE_DIR": "1",
            "LC_ALL": "C",
            "DO_NOT_TRACK": "1",
        }
        self.git(root, "config", "--global", "init.templateDir", template)
        self.git(root, "config", "--global", "annex.private", "true")
        self.git(root, "config", "--global", "init.defaultBranch", "main")
        self.primary = root / "main"
        self.linked = root / "linked"
        self.sibling = root / "sibling"
        self.destination = root / "deeper" / "one-more" / "moved"
        self.destination.parent.mkdir(parents=True)

    def run(self, at, *argv, allowed=(0,)):
        result = subprocess.run(argv, cwd=at, env=self.env, capture_output=True, timeout=120)
        if result.returncode not in allowed:
            message = result.stderr.decode(errors="replace")
            raise RuntimeError(f"{at}: {argv}: {result.returncode}\n{message}")
        return result

    def git(self, at, *args, allowed=(0,)):
        return self.run(at, self.git_binary, *args, allowed=allowed).stdout

    def add_payload(self, at, name, content):
        (at / name).write_bytes(content)
        self.git(at, "annex", "add", "--force-large", "--backend=SHA256E", name)

    def connect(self, at, source, path, name):
        self.git(at, "submodule", "add", "--name", name, source, path)
        self.git(at, "commit", "-m", f"Register {path}")

    def create(self):
        grandchild_source = self.root / "grandchild-source"
        child_source = self.root / "child-source"
        uninstalled_source = self.root / "uninstalled-source"
        for ds in (self.primary, child_source, grandchild_source, uninstalled_source):
            self.run(self.root, "datalad", "create", ds)
            assert self.git(ds, "config", "--local", "annex.private").strip() == b"true"
            (ds / "notes").write_text("saved\n")
            (ds / ".gitignore").write_text("/ignored.log\n")
            self.git(ds, "add", "notes", ".gitignore")
            self.git(ds, "commit", "-m", "Add notes and ignore rule")

        self.connect(child_source, grandchild_source, "grandchild", "inner")
        self.connect(self.primary, child_source, CHILD, "named-child")
        self.connect(self.primary, uninstalled_source, ABSENT, "optional")
        self.run(self.primary, "datalad", "clone", "-d", ".", uninstalled_source, EMBEDDED)
        self.add_payload(self.primary, "payload.bin", b"Shared root payload.\n")
        self.git(self.primary, "commit", "-m", "Add root annex payload")

        self.git(self.primary, "worktree", "add", "-b", "linked", self.linked)
        self.git(self.linked, "annex", "info")
        self.git(self.primary, "worktree", "add", "--detach", self.sibling)
        self.git(self.sibling, "annex", "info")
        self.git(self.linked, "submodule", "update", "--init", "--recursive", "--", CHILD, ABSENT)
        self.git(self.linked, "submodule", "deinit", "-f", "--", ABSENT)
        self.git(self.linked, "config", "submodule.named-child.active", "false")

        self.run(self.linked, "datalad", "clone", uninstalled_source, EMBEDDED)
        dotgit = self.linked / EMBEDDED / ".git"
        assert dotgit.is_dir() and not dotgit.is_symlink(), "Expected DataLad's real .git directory"

        grandchild = self.linked / GRANDCHILD
        assert self.git(grandchild, "config", "--local", "annex.private").strip() == b"true"
        self.git(grandchild, "annex", "init", "private fixture")
        dotgit = grandchild / ".git"
        gitdir = Path(os.fsdecode(self.git(grandchild, "rev-parse", "--absolute-git-dir").strip()))
        if not dotgit.is_symlink():
            assert dotgit.is_file()
            dotgit.unlink()
            dotgit.symlink_to(os.path.relpath(gitdir, grandchild), target_is_directory=True)
        assert (self.linked / CHILD / ".git").is_file()

        self.add_payload(grandchild, "sole-copy.bin", b"Only this private grandchild has these bytes.\n")
        self.add_payload(grandchild, "unlocked.bin", b"Saved measurement.\n")
        self.add_payload(grandchild, "missing.bin", b"Intentionally absent after drop.\n")
        self.git(grandchild, "commit", "-m", "Record local grandchild measurements")
        self.git(grandchild, "annex", "drop", "--force", "--", "missing.bin")
        self.git(grandchild, "annex", "unlock", "--", "unlocked.bin")
        self.git(grandchild, "commit", "-m", "Keep one measurement unlocked")
        (grandchild / "unlocked.bin").write_bytes(EDITED)

        for path in INSTALLED:
            ds = self.linked / path
            (ds / "notes").write_text("staged\n")
            self.git(ds, "add", "notes")
            (ds / "notes").write_text("working copy\n")
            (ds / "untracked").write_text("untracked\n")
            (ds / "ignored.log").write_text("ignored\n")
        for ds in (self.linked, self.linked / CHILD):
            with (ds / ".gitmodules").open("a") as modules:
                modules.write("\n# Local edit to the submodule declarations\n")

        # Keep the original refs and registration, but make every source
        # unreachable during the move and all comparisons.
        for source in (grandchild_source, child_source, uninstalled_source):
            source.rename(source.with_suffix(".offline"))
        self.env["GIT_ALLOW_PROTOCOL"] = ""

    def payloads(self, checkout):
        grandchild = checkout / GRANDCHILD
        absent = grandchild / "missing.bin"
        locked = grandchild / "sole-copy.bin"
        assert (grandchild / "unlocked.bin").read_bytes() == EDITED
        assert locked.is_symlink()
        assert absent.is_symlink() and not absent.exists()
        assert not (checkout / ABSENT / ".git").exists()
        assert (checkout / CHILD / ".git").is_file()
        assert (checkout / GRANDCHILD / ".git").is_symlink()
        assert (checkout / EMBEDDED / ".git").is_dir()
        assert not (checkout / EMBEDDED / ".git").is_symlink()
        return {
            "sole_copy_sha256": hashlib.sha256(locked.read_bytes()).hexdigest(),
            "sole_copy_permissions": oct(stat.S_IMODE(locked.stat().st_mode)),
            "unlocked_sha256": hashlib.sha256(EDITED).hexdigest(),
            "root_sha256": hashlib.sha256((checkout / "payload.bin").read_bytes()).hexdigest(),
            "sibling_sha256": hashlib.sha256((self.sibling / "payload.bin").read_bytes()).hexdigest(),
            "sole_copy_key": locked.resolve().name,
            "missing_key": Path(os.readlink(absent)).name,
        }

    def git_state(self, checkout):
        state = {}
        for path in INSTALLED:
            ds = checkout / path
            assert os.fsdecode(self.git(ds, "rev-parse", "--show-toplevel").strip()) == str(ds)
            gitdir = Path(os.fsdecode(self.git(ds, "rev-parse", "--absolute-git-dir").strip()))
            state[str(path)] = (
                self.git(ds, "symbolic-ref", "-q", "HEAD", allowed=(0, 1)),
                self.git(ds, "rev-parse", "HEAD"),
                self.git(ds, "ls-tree", "-r", "HEAD"),
                self.git(ds, "ls-files", "--stage"),
                self.git(ds, "status", "--porcelain=v1", "--ignored", "--untracked-files=all",
                         "--ignore-submodules=none"),
                self.git(ds, "config", "--local", "annex.uuid", allowed=(0, 1)),
                tuple((ds / name).read_bytes() for name in ("notes", "untracked", "ignored.log")),
                gitdir.resolve().relative_to(checkout) if gitdir.resolve().is_relative_to(checkout)
                else gitdir.resolve(),
                (ds / ".gitmodules").read_bytes() if (ds / ".gitmodules").exists() else None,
            )
        return state

    def verify(self):
        before_bytes = self.payloads(self.linked)
        before_git = self.git_state(self.linked)
        for src, dest, mode in (
            (self.linked, self.destination, "--relative-paths"),
            (self.destination, self.linked, "--no-relative-paths"),
        ):
            self.git(self.primary, "worktree", "move", mode, "--", src, dest)
            assert not src.exists()
            # Read actual files before any Git, DataLad or annex command.
            assert self.payloads(dest) == before_bytes
            assert self.git_state(dest) == before_git

        # Simulate exit immediately after the directory rename. The deployed
        # repair implementation cannot repair an annex .git directory symlink.
        self.linked.rename(self.destination)
        repair = self.run(self.primary, self.git_binary, "worktree", "repair",
                          self.destination, allowed=(1,))
        assert b".git is not a file" in repair.stderr
        assert os.fsencode(self.linked) in self.git(self.primary, "worktree", "list", "--porcelain")
        failure = self.run(self.destination / CHILD, self.git_binary, "rev-parse", "--show-toplevel",
                           allowed=(128,))
        assert b"gitfile does not point to a valid repository" in failure.stderr
        self.destination.rename(self.linked)
        assert self.payloads(self.linked) == before_bytes
        assert self.git_state(self.linked) == before_git
        # A staged gitlink deletion can leave an installed child on disk.
        self.git(self.linked, "update-index", "--force-remove", CHILD)
        deleted_gitlink = self.git_state(self.linked)
        self.git(self.primary, "worktree", "move", "--", self.linked, self.destination)
        assert self.payloads(self.destination) == before_bytes
        assert self.git_state(self.destination) == deleted_gitlink
        return {
            "git": self.git(self.root, "--version").decode().strip(),
            "datalad": self.run(self.root, "datalad", "--version").stdout.decode().strip(),
            "git_annex": self.git(self.root, "annex", "version", "--raw").decode().strip(),
            "out_and_back": "all four installed checkouts and absent sibling verified",
            "staged_gitlink_deletion": "installed child and deletion both survived",
            "interrupted_move": "repair refused the annex symlink; renaming back restored all checkouts",
            **before_bytes,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("results/local"))
    parser.add_argument("--fixture-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="nested-", dir=args.output.resolve()))
    fixture = Fixture(root, args.git.absolute())
    fixture.create()
    if args.fixture_only:
        result = {"root": str(root), "primary": str(fixture.primary), "linked": str(fixture.linked)}
    else:
        result = fixture.verify()
        (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
