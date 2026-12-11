"""Compare a saved-branch kwt checkout of ordinary Git and private DataLad datasets."""

import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from ghosthub.check import isolate_tmux


PAYLOAD = b"An original synthetic measurement\n"
EDITED = b"A revised synthetic measurement\n"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def fixture_env(root, git, socket_dir):
    home = root / "home"
    template = root / "git-template"
    fixture_bin = root / "bin"
    for directory in (home, template, fixture_bin):
        directory.mkdir()
    # DataLad initializes its clones before returning. Seed the clone's local
    # config at git-init time, including children installed later by 'get'.
    (template / "config").write_text("[annex]\n\tprivate = true\n")
    # Git's own build-tree wrapper clears GIT_TEMPLATE_DIR when this switch
    # is set. The disposable global policy then selects the same template.
    global_config = home / ".gitconfig"
    for key, value in (("init.templateDir", str(template)), ("annex.private", "true")):
        subprocess.run([git, "config", "--file", global_config, key, value], cwd=root, check=True)
    tmux = shutil.which("tmux")
    if tmux is None:
        raise RuntimeError("Install tmux to test kwt open")
    isolate_tmux(fixture_bin / "tmux", tmux, socket_dir)
    path = os.pathsep.join((str(fixture_bin), str(git.parent), os.environ["PATH"]))
    for profile in (".zprofile", ".bash_profile", ".profile"):
        (home / profile).write_text(f"export PATH={shlex.quote(path)}\n")
    return dict(
        HOME=str(home), XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
        KWT_HOME=str(root / "kwt"), TMUX_TMPDIR=str(socket_dir), TMPDIR=tempfile.gettempdir(),
        PATH=path, TERM="xterm-256color",
        GIT_CONFIG_SYSTEM=os.devnull, GIT_CONFIG_GLOBAL=str(global_config),
        NO_SET_GIT_TEMPLATE_DIR="1", GIT_CEILING_DIRECTORIES=str(root),
        GIT_TEMPLATE_DIR=str(template), GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0",
        GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
        GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
        GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="init.defaultBranch", GIT_CONFIG_VALUE_0="main",
        LC_ALL="C", SHELL="/bin/sh", USER="fixture", DO_NOT_TRACK="1",
    )


def compare(root, env, kwt, git, annex):
    def run(at, *command, ok=True):
        result = subprocess.run(command, cwd=at, env=env, text=True, capture_output=True, timeout=120)
        if ok and result.returncode:
            raise RuntimeError(f"{at.name}: {command!r}\n{result.stdout}{result.stderr}")
        return result

    def git_at(at, *args):
        return run(at, git, *args).stdout.strip()

    def changes():
        return json.loads(run(parent, kwt, "changes", linked, "--json").stdout)["changes"]

    def save(at, name):
        if annex:
            run(at, "datalad", "save", "-m", name)
        else:
            git_at(at, "add", ".")
            git_at(at, "commit", "-m", name)

    def check_private(at):
        check(git_at(at, "config", "--local", "--get", "annex.private") == "true",
              f"Missing private local configuration in {at}")

    root.mkdir()
    parent, child, linked = (root / name for name in ("main", "child-source", "saved branch"))
    for ds in (parent, child):
        ds.mkdir()
        git_at(ds, "init", "-b", "main")
        if annex:
            check_private(ds)
            run(ds, "datalad", "create", "--force", ".")
        (ds / "payload.bin").write_bytes(PAYLOAD)
        if annex:
            git_at(ds, "annex", "add", "--force-large", "--", "payload.bin")
        save(ds, "Record original measurement")
    if annex:
        (parent / "unlocked.bin").write_bytes(PAYLOAD)
        git_at(parent, "annex", "add", "--force-large", "--", "unlocked.bin")
        git_at(parent, "commit", "-m", "Record second measurement")
        git_at(parent, "annex", "unlock", "--", "unlocked.bin")
        git_at(parent, "commit", "-m", "Keep second measurement unlocked")
        check(git_at(parent, "ls-tree", "HEAD", "unlocked.bin").startswith("100644 "),
              "Source did not record an unlocked file")
        (parent / "absent.bin").write_bytes(b"Disposable missing measurement\n")
        git_at(parent, "annex", "add", "--force-large", "--", "absent.bin")
        save(parent, "Record unavailable measurement")
        # The deliberately unavailable key is unique to this generated fixture.
        git_at(parent, "annex", "drop", "--force", "--", "absent.bin")
        run(parent, "datalad", "clone", "-d", ".", child, "child")
        check_private(parent / "child")
        run(parent, "datalad", "get", "-s", "origin", "child/payload.bin")
    else:
        git_at(parent, "submodule", "add", str(child), "child")
        save(parent, "Register child")
    check((parent / "child/payload.bin").read_bytes() == PAYLOAD, "Source child unreadable")
    original_head = git_at(parent, "rev-parse", "HEAD")
    git_at(parent, "branch", "saved")
    run(parent, kwt, "projects", "add", parent, "--json")
    run(parent, kwt, "add", "saved", linked, "--no-launch")
    # Check before any Git, DataLad, annex or status command in the checkout.
    check((linked / "payload.bin").read_bytes() == PAYLOAD, "Existing local content unreadable")
    check(not (linked / "child/.git").exists(), "Checkout installed child without a request")
    if annex:
        check((linked / "unlocked.bin").read_bytes() == PAYLOAD,
              "Committed-unlocked content unreadable on first access")
        check((linked / "absent.bin").is_symlink() and not (linked / "absent.bin").exists(),
              "Missing key unexpectedly materialized")
    check(git_at(linked, "rev-parse", "HEAD") == original_head, "Wrong branch tip")
    inventory = json.loads(run(parent, kwt, "list", "--json").stdout)
    check(any(i["path"] == str(linked) and i["branch"] == "saved" for i in inventory),
          "Saved branch absent from inventory")
    check(changes()["state"] == "clean", "New checkout dirty")
    fresh = root / "new branch"
    run(parent, kwt, "add", "-b", "new-study", fresh, "--no-launch")
    check((fresh / "payload.bin").read_bytes() == PAYLOAD and not (fresh / "child/.git").exists(),
          "New branch did not reproduce the available parent and uninstalled child")
    if annex:
        check((fresh / "unlocked.bin").read_bytes() == PAYLOAD and
              not git_at(fresh, "status", "--porcelain", "--", "unlocked.bin"),
              "Trusted new branch left a resident unlocked file unmaterialized or dirty")
    exclude = parent / ".git/info/exclude"
    exclude.parent.mkdir(exist_ok=True)
    with exclude.open("a") as excludes:
        excludes.write("\n/ignored-cache.bin\n")
    (fresh / "ignored-cache.bin").write_bytes(b"disposable cache\n")
    check(not git_at(fresh, "status", "--porcelain"), "The scratch cache must be ignored")
    run(parent, kwt, "remove", fresh)
    check(not fresh.exists() and git_at(parent, "rev-parse", "new-study") == original_head,
          "Default clean removal failed to retain the new branch")
    conflict = root / "duplicate"
    check(run(parent, kwt, "add", "saved", conflict, "--no-launch", ok=False).returncode != 0
          and not conflict.exists(), "A branch in use was acquired twice")
    scratch = linked / "scratch.txt"
    scratch.write_text("unsaved\n")
    check(changes()["summary"]["untracked"] == 1, "Untracked scratch edit omitted")
    git_at(parent, "config", "--local", "status.showUntrackedFiles", "no")
    check(run(parent, kwt, "remove", linked, ok=False).returncode != 0 and scratch.exists(),
          "Dirty checkout removed")
    git_at(parent, "config", "--local", "--unset", "status.showUntrackedFiles")
    scratch.unlink()

    if annex:
        run(linked, "datalad", "get", "-s", "origin", "child/payload.bin")
        check_private(linked / "child")
    else:
        git_at(linked, "submodule", "update", "--init", "--", "child")
    check((linked / "child/payload.bin").read_bytes() == PAYLOAD, "Child retrieval failed")
    check(git_at(linked, "rev-parse", "HEAD:child") == git_at(linked / "child", "rev-parse", "HEAD"),
          "Installed child differs from recorded revision")
    check(run(parent, kwt, "remove", linked, ok=False).returncode != 0
          and (linked / "child/payload.bin").read_bytes() == PAYLOAD, "Populated child removed")

    if annex:
        # Reproduce the pre-filter checkout on this disposable branch. Preserve
        # a partially staged file while open upgrades the old checkout.
        git_at(linked, "config", "--worktree", "filter.annex.process", "")
        git_at(linked, "config", "--worktree", "filter.annex.required", "false")
        pointer = run(linked, git, "cat-file", "blob", "HEAD:unlocked.bin").stdout
        (linked / "unlocked.bin").write_text(pointer)
        note = linked / "migration-note.txt"
        note.write_text("already staged\n")
        git_at(linked, "add", "--", note.name)
        note.write_text("unsaved edit\n")
    # Trust only this synthetic, empty configuration; start a real blank session.
    config = linked / ".kwt.toml"
    config.write_text("# Synthetic project configuration\n")
    run(linked, kwt, "config", "trust", linked, "--yes")
    endpoint = json.loads(run(linked, kwt, "open", linked, "--layout", "none", "--start-session", "--json").stdout)
    socket_name = endpoint["tmux_socket_name"]
    target = "=" + endpoint["session_name"] + ":"
    pane = run(linked, "tmux", "-u", "-L", socket_name, "display-message", "-p", "-t", target,
               "#{pane_current_path}").stdout.strip()
    check(Path(pane).resolve() == linked, "kwt opened the wrong working directory")
    config.unlink()
    if annex:
        check((linked / "unlocked.bin").read_bytes() == PAYLOAD and
              git_at(linked, "cat-file", "blob", ":migration-note.txt") == "already staged" and
              note.read_text() == "unsaved edit\n", "Migration changed existing edits or left pointer text")
        git_at(linked, "restore", "--staged", "--", note.name)
        note.unlink()
        check(git_at(linked, "config", "--worktree", "--get", "filter.annex.clean") == "",
              "Opening the session restored an unreviewed filter")
        unlocked_key = git_at(linked, "annex", "lookupkey", "unlocked.bin")
        location = git_at(linked, "annex", "contentlocation", unlocked_key)
        check((linked / location).read_bytes() == PAYLOAD, "Committed-unlocked object unreadable")
        check((linked / "unlocked.bin").read_bytes() == PAYLOAD and
              unlocked_key in git_at(linked, "cat-file", "blob", ":unlocked.bin") and
              not git_at(linked, "status", "--porcelain", "--", "unlocked.bin"),
              "Materializing an unlocked file changed the index or status")
        (linked / "unlocked.bin").write_bytes(EDITED)
        original_key = git_at(linked, "annex", "lookupkey", "payload.bin")
        run(linked, "datalad", "unlock", "payload.bin")
    (linked / "payload.bin").write_bytes(EDITED)
    (linked / "child/revision.txt").write_text("Child measurement revision\n")
    check("payload.bin" in {entry["path"] for entry in changes()["files"]}, "Parent edit omitted")
    # Observe the parent summary and verify the file by inspecting the child.
    child_visible = any(entry["path"] == "child" for entry in changes()["files"])
    check("revision.txt" in git_at(linked / "child", "status", "--porcelain"), "Child edit omitted")
    if annex:
        git_at(linked, "add", "--", "payload.bin")
        staged = git_at(linked, "cat-file", "blob", ":payload.bin")
        staged_key = git_at(linked, "annex", "lookupkey", "payload.bin")
        check(staged_key != original_key and staged == "/annex/objects/" + staged_key and
              (linked / git_at(linked, "annex", "contentlocation", staged_key)).read_bytes() == EDITED,
              "git add after open failed to stage an annex reference for the edited bytes")
        run(linked, "datalad", "save", "-r", "-m", "Save parent and child revisions")
        revised_unlocked_key = git_at(linked, "annex", "lookupkey", "unlocked.bin")
        check(revised_unlocked_key != unlocked_key and
              revised_unlocked_key in git_at(linked, "cat-file", "blob", "HEAD:unlocked.bin") and
              (linked / "unlocked.bin").read_bytes() == EDITED,
              "Saving the committed-unlocked data did not record the edited measurement")
        new_key = git_at(linked, "annex", "lookupkey", "payload.bin")
        check(new_key != original_key and new_key in git_at(linked, "cat-file", "blob", "HEAD:payload.bin"),
              "DataLad save did not annex the revised data")
    else:
        save(linked / "child", "Save child revision")
        save(linked, "Save parent and child revisions")
    check((linked / "payload.bin").read_bytes() == EDITED, "Saved parent bytes changed")
    check(git_at(linked, "rev-parse", "HEAD:child") == git_at(linked / "child", "rev-parse", "HEAD"),
          "New child revision missing from parent")
    check(changes()["state"] == "clean" and git_at(parent, "rev-parse", "HEAD") == original_head
          and (parent / "payload.bin").read_bytes() == PAYLOAD, "Original checkout modified")

    clone = root / "independent"
    if annex:
        # Plain bare provider clones contain metadata but start without a local UUID.
        bare = root / "provider.git"
        git_at(root, "clone", "--bare", str(parent), str(bare))
        git_at(bare, "config", "--file", str(bare / "config.worktree"), "core.bare", "true")
        git_at(bare, "config", "--local", "extensions.worktreeConfig", "true")
        git_at(bare, "config", "--local", "--unset", "core.bare")
        check(run(bare, git, "config", "--local", "--get", "annex.uuid", ok=False).returncode != 0,
              "Expected a fresh uninitialized provider clone")
        provider_checkout = root / "provider checkout"
        git_at(bare, "branch", "provider-study", "main")
        run(bare, kwt, "add", "provider-study", provider_checkout, "--no-launch")
        check_private(provider_checkout)
        check(git_at(provider_checkout, "config", "--local", "--get", "annex.uuid") and
              not (provider_checkout / "payload.bin").exists() and
              (provider_checkout / "unlocked.bin").read_bytes().startswith(b"/annex/objects/"),
              "Provider checkout failed to initialize privately or downloaded content")
        git_at(provider_checkout, "annex", "get", "--from", "origin", "--", "unlocked.bin")
        check((provider_checkout / "unlocked.bin").read_bytes() == PAYLOAD,
              "Provider checkout failed explicit retrieval")
        run(root, "datalad", "clone", parent, clone)
        check_private(clone)
        check(not (clone / "payload.bin").exists(), "Independent clone downloaded parent content")
        check(not (clone / "child/.git").exists(), "Independent clone installed child")
        waiting = root / "initially empty annex"
        git_at(clone, "branch", "waiting")
        run(clone, kwt, "add", "waiting", waiting, "--no-launch")
        check(not (waiting / "payload.bin").exists(), "Checkout fetched an absent key")
        run(clone, "datalad", "get", "-s", "origin", "payload.bin", "unlocked.bin", "child/payload.bin")
        run(clone, kwt, "projects", "add", clone, "--json")
        run(clone, kwt, "open", waiting, "--layout", "none", "--start-session", "--json")
        check((waiting / "unlocked.bin").read_bytes() == PAYLOAD,
              "Reopened checkout did not materialize unlocked content later fetched in its primary")
        check((waiting / "payload.bin").read_bytes() == PAYLOAD,
              "Linked checkout did not see content later fetched in its independent primary")
        check_private(clone / "child")
        explicit_get = run(clone, "datalad", "-f", "json", "get", "-s", "origin", "absent.bin", ok=False)
        explicit_result = json.loads(explicit_get.stdout.splitlines()[-1])
        missing = run(clone, "datalad", "get", "absent.bin", ok=False)
        key = git_at(clone, "annex", "lookupkey", "absent.bin")
        location = run(clone, git, "annex", "contentlocation", key, ok=False)
        check(missing.returncode != 0 and location.returncode != 0 and not (clone / "absent.bin").exists(),
              "Missing file unexpectedly available in the independent clone")
    else:
        git_at(root, "clone", str(parent), str(clone))
        check(not (clone / "child/.git").exists(), "Independent clone installed child")
        git_at(clone, "submodule", "update", "--init", "--", "child")
    check((clone / "payload.bin").read_bytes() == (clone / "child/payload.bin").read_bytes() == PAYLOAD,
          "Independent clone did not reproduce saved bytes")
    return {
        "new_branch_resident_content_and_ignored_only_removal_verified": True,
        "saved_branch_resident_content_readable_before_first_annex_command": True,
        "child_uninstalled_until_requested": True, "child_pinned_revision_and_bytes_verified": True,
        "kwt_config_trust_and_open_in_real_tmux": True,
        "kwt_inventory_and_clean_status": True, "branch_checked_out_twice": "refused",
        "untracked_removal_with_status_display_disabled": "refused", "populated_subdataset_removal": "refused",
        "kwt_parent_changes_includes_unsaved_child": child_visible,
        "saved_parent_and_child_on_branch": True, "original_branch_and_bytes_preserved": True,
        "independent_clone_reproduced_parent_and_child": True,
        **({"git_add_after_kwt_open_stages_new_key_and_stores_edited_bytes": True,
            "trusted_new_branch_committed_unlocked_file_readable": True,
            "old_checkout_upgraded_with_staged_and_unstaged_edits_preserved": True,
            "bare_provider_clone_initialized_private_without_transfer": True,
            "locked_content_later_fetched_in_primary_readable_in_linked_checkout": True,
            "unlocked_content_later_fetched_in_primary_readable_after_reopen": True,
            "committed_unlocked_file_on_first_access": "resident bytes, clean status, pointer index",
            "committed_unlocked_edit_saved_as_new_annex_reference": True,
            "edited_payload_saved_as_annex_reference": True, "missing_key_stayed_absent": True,
            "get_unavailable_content_without_named_source": "reported failure",
            "get_unavailable_content_from_named_origin": {
                "exit": explicit_get.returncode, "status": explicit_result["status"],
                "message": explicit_result.get("message"), "content_present": False,
            }, "private_origin": "explicit source"} if annex else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kwt", required=True, type=Path, help="kwt executable to test")
    parser.add_argument("--git", type=Path, default=Path(shutil.which("git") or "git"))
    args = parser.parse_args()
    git, kwt = args.git.absolute(), args.kwt.absolute()
    output = Path("results/local").resolve()
    output.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=output, prefix="scientific-workflows-"))
    # tmux socket paths must fit the host's Unix-domain socket length limit.
    sockets = tempfile.TemporaryDirectory(prefix="kenn-sock-")
    env = fixture_env(root, git, Path(sockets.name))
    report = {}
    try:
        for key, command in (("git", [git, "--version"]), ("git_annex", [git, "annex", "version", "--raw"]),
                             ("datalad", ["datalad", "--version"])):
            report[key] = subprocess.check_output(command, cwd=root, env=env, text=True).strip()
        for kind in ("plain-git", "private-datalad"):
            report[kind] = compare(root / kind, env, kwt, git, kind == "private-datalad")
        (root / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(root / "report.json")
    finally:
        subprocess.run([kwt, "daemon", "stop"], cwd=root, env=env, capture_output=True, timeout=30)
        subprocess.run(["tmux", "-L", "kwt", "kill-server"], cwd=root, env=env, capture_output=True, timeout=15)
        sockets.cleanup()


if __name__ == "__main__":
    main()
