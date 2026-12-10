"""Reproduce linked git-annex worktree lifecycle behavior with synthetic data."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def invoke(argv, env, *, expect=None):
    result = subprocess.run(argv, env=env, capture_output=True, text=True)
    if expect is None:
        if result.returncode:
            raise RuntimeError(f"{argv!r}\n{result.stdout}{result.stderr}")
    elif not result.returncode or expect not in result.stderr:
        raise RuntimeError(f"Expected {expect!r} from {argv!r}\n{result.stdout}{result.stderr}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=Path("results/local"), type=Path,
                        help="Parent for a new fixture and report")
    parser.add_argument("--fixture-only", action="store_true",
                        help="Print a JSON object identifying the new annex fixture")
    parser.add_argument("--git", default="git", help="Git executable used for lifecycle commands")
    parser.add_argument("--patched", action="store_true", help="Expect successful move and clean removal")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="kenn-annex-", dir=args.output.resolve()))
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("GIT_", "DATALAD_"))
    }
    home = root / "home"
    home.mkdir()
    env.update(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / "config"),
        XDG_CACHE_HOME=str(home / "cache"),
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_SYSTEM=os.devnull,
        GIT_AUTHOR_NAME="Synthetic Fixture",
        GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Synthetic Fixture",
        GIT_COMMITTER_EMAIL="fixture@example.invalid",
        GIT_CONFIG_COUNT="1",
        GIT_CONFIG_KEY_0="core.hooksPath",
        GIT_CONFIG_VALUE_0=os.devnull,
        LC_ALL="C",
    )

    def git(path, *argv, custom=False, expect=None):
        return invoke([args.git if custom else "git", "-C", str(path), *argv], env, expect=expect)

    primary = root / "main"
    primary.mkdir()
    git(primary, "init", "-b", "main")
    git(primary, "config", "--local", "annex.private", "true")
    invoke(["datalad", "create", "--force", str(primary)], env)

    payload = b"Synthetic git-annex lifecycle fixture.\n"
    (primary / "payload.bin").write_bytes(payload)
    git(primary, "annex", "add", "--force-large", "--backend=SHA256E", "payload.bin")
    invoke(["datalad", "save", "-d", str(primary), "-m", "Add synthetic payload", str(primary / "payload.bin")], env)

    linked = root / "linked"
    destination = root / "deeper" / "linked"
    destination.parent.mkdir()
    git(primary, "worktree", "add", "-b", "linked", str(linked))
    git(linked, "annex", "info")

    def verify_checkout(path):
        if not (path / ".git").is_symlink() or (path / "payload.bin").read_bytes() != payload:
            raise RuntimeError(f"Annex symlink or payload verification failed at {path}")

    verify_checkout(linked)
    if git(primary, "remote").stdout.strip() or git(primary, "config", "--local", "--get", "annex.private").stdout.strip() != "true":
        raise RuntimeError("Fixture must be private with no remotes")
    if args.fixture_only:
        print(json.dumps({"root": str(root), "primary": str(primary), "linked": str(linked)}))
        return
    head = git(linked, "rev-parse", "HEAD").stdout.strip()
    observations = {}
    if args.patched:
        git(primary, "worktree", "move", "--", str(linked), str(destination), custom=True)
        if linked.exists():
            raise RuntimeError("Source still exists after move")
        verify_checkout(destination)
        scratch = destination / "scratch"
        scratch.write_bytes(b"preserve\n")
        git(primary, "worktree", "remove", "--", str(destination), custom=True, expect="contains modified")
        if scratch.read_bytes() != b"preserve\n":
            raise RuntimeError("Dirty removal destroyed the scratch file")
        with (primary / ".git" / "info" / "exclude").open("a", encoding="utf-8") as excludes:
            excludes.write("\n/scratch\n")
        git(destination, "check-ignore", "scratch")
        git(primary, "worktree", "remove", "--", str(destination), custom=True, expect="contains modified")
        if scratch.read_bytes() != b"preserve\n":
            raise RuntimeError("Removal destroyed the ignored scratch file")
        scratch.unlink()
        git(primary, "worktree", "remove", "--", str(destination), custom=True)
        if destination.exists():
            raise RuntimeError("Checkout still exists after removal")
        observations.update(move="passed", dirty_removal="refused",
                            ignored_removal="refused", clean_removal="passed")
    else:
        git(primary, "worktree", "move", "--", str(linked), str(destination), custom=True, expect="is not a .git file")
        git(primary, "worktree", "remove", "--", str(linked), custom=True, expect="is not a .git file")
        verify_checkout(linked)
        if destination.exists():
            raise RuntimeError("Failed move unexpectedly created its destination")
        observations.update(move="refused: .git is not a file", clean_removal="refused: .git is not a file")

    if (primary / "payload.bin").read_bytes() != payload or git(primary, "rev-parse", "refs/heads/linked").stdout.strip() != head:
        raise RuntimeError("Shared payload or linked branch changed")
    superproject = root / "superproject"
    child = superproject / "child"
    submodule_worktree = root / "submodule-worktree"
    invoke(["datalad", "create", "--no-annex", str(superproject)], env)
    invoke(["datalad", "create", "--no-annex", "-d", str(superproject), str(child)], env)
    git(superproject, "worktree", "add", "-b", "submodule-control", str(submodule_worktree))
    git(
        submodule_worktree,
        "-c", "protocol.file.allow=always",
        "-c", f"submodule.child.url={child}",
        "submodule", "update", "--init", "--", "child",
    )
    linked_child = submodule_worktree / "child"
    if not (linked_child / ".git").is_file():
        raise RuntimeError("Submodule control was not initialized")
    error = "working trees containing submodules cannot be moved or removed"
    git(superproject, "worktree", "move", "--", str(submodule_worktree), str(root / "submodule-moved"), custom=True, expect=error)
    git(superproject, "worktree", "remove", "--", str(submodule_worktree), custom=True, expect=error)
    observations["populated_submodule"] = "move and removal refused"

    report = {
        "datalad": invoke(["datalad", "--version"], env).stdout.strip(),
        "fixture_git": invoke(["git", "--version"], env).stdout.strip(),
        "lifecycle_git": invoke([args.git, "--version"], env).stdout.strip(),
        "git_annex": git(primary, "annex", "version").stdout.splitlines()[0],
        "mode": "patched" if args.patched else "baseline",
        "payload_sha256": hashlib.sha256(payload).hexdigest(),
        "observations": observations,
    }
    (root / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Fixture and result retained at {root}")


if __name__ == "__main__":
    main()
