"""Exercise the installed Ghosthub helper on disposable DataLad worktrees."""

import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ghosthub_probe import OUTPUT, ROOT, test_environment


def invoke(env, cwd, *argv, failure=None):
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True)
    if failure is None and result.returncode:
        raise RuntimeError(f"{argv}: {result.stdout}{result.stderr}")
    if failure is not None and (not result.returncode or failure not in result.stdout + result.stderr):
        raise RuntimeError(f"Expected {failure!r} from {argv}: {result.stdout}{result.stderr}")
    return result.stdout


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def isolate_tmux(path, tmux, socket_dir, *, config=None):
    # Both --socket-name (-L) and absolute sockets (-S) occur in a normal
    # Ghosthub attachment. Keep explicit probes on the same disposable server.
    path.write_text(f"""#!{sys.executable}
import os
from pathlib import Path
import sys

directory = {str(socket_dir)!r}
os.environ["TMUX_TMPDIR"] = directory
args = sys.argv[1:]
index = 0
while index < len(args) and args[index].startswith("-"):
    flag = args[index]
    if flag in ("-S", "-L", "-f", "-T", "-c"):
        if index + 1 >= len(args):
            break
        if flag == "-S":
            name = Path(args[index + 1]).name
            if name in ("", ".", ".."):
                raise SystemExit("Invalid fixture socket")
            args[index + 1] = str(Path(directory) / f"tmux-{{os.getuid()}}" / name)
        index += 1
    index += 1
os.execv({tmux!r}, [{tmux!r}, *{(["-f", config] if config else [])!r}, *args])
""")
    path.chmod(0o755)


def fixture(app, git, *, trace_removal=False, helper=None):
    stage = Path(tempfile.mkdtemp(prefix="gh-check-", dir=OUTPUT))
    case = stage / "case"
    for directory in ("home", "state", "config", "bin"):
        (case / directory).mkdir(parents=True)
    # Darwin limits Unix-domain socket paths to 104 bytes.
    socket_dir = Path(tempfile.mkdtemp(prefix="gh-sock-"))
    (stage / "t").symlink_to(socket_dir, target_is_directory=True)
    env = test_environment(case)
    if trace_removal:
        trace_config = case / "home/.gitconfig"
        invoke(env, stage, git, "config", "--file", trace_config, "trace2.eventTarget", stage / "git-events.jsonl")
        env["GIT_CONFIG_GLOBAL"] = str(trace_config)
    # kwt unsets TMUX_TMPDIR for its standard socket. Bind every fixture
    # tmux client to a private socket, including clients launched by login shells.
    tmux = shutil.which("tmux")
    if not tmux:
        raise RuntimeError("Install tmux before running the lifecycle check")
    private_tmux = case / "bin/tmux"
    isolate_tmux(private_tmux, tmux, socket_dir)
    env["PATH"] = f"{case / 'bin'}:{env['PATH']}"
    for profile in (".bash_profile", ".zprofile"):
        (case / "home" / profile).write_text(f"export PATH={shlex.quote(env['PATH'])}\n")
    fixture_json = invoke(env, ROOT, sys.executable, HERE.parent / "reproduce.py",
                          "--output", stage, "--fixture-only")
    info = json.loads(fixture_json)
    main, linked = Path(info["primary"]), Path(info["linked"])
    helper = helper or app / "Contents/Helpers/kwt"
    invoke(env, main, helper, "projects", "add", main, "--json")

    def inventory():
        return json.loads(invoke(env, main, helper, "list", "--json"))

    row = next(row for row in inventory() if Path(row["path"]) == linked)
    head = row["commit_hash"]
    generation = row["generation"]
    payload_hash = digest(linked / "payload.bin")
    moved = linked.parent / "deeper/linked"
    invoke(env, main, git, "worktree", "move", "--", linked, moved)
    rows = inventory()
    moved_row = next(row for row in rows if Path(row["path"]) == moved)
    if (moved_row["generation"] != generation or moved_row["commit_hash"] != head or
            any(Path(row["path"]) == linked for row in rows) or digest(moved / "payload.bin") != payload_hash):
        raise RuntimeError("Inventory, generation, or payload changed unexpectedly after move")
    (stage / "fixture.json").write_text(json.dumps(
        dict(app=str(app), main=str(main), moved=str(moved), git=str(git), head=head,
             generation=generation, payload=payload_hash, session=moved_row["session_name"]), indent=2))
    return stage


def fixture_env(stage):
    if stage.parent != OUTPUT or not stage.name.startswith("gh-check-"):
        raise ValueError("Expected a prepared results/local/gh-check-* directory")
    env = test_environment(stage / "case")
    config = stage / "case/home/.gitconfig"
    if config.exists():
        env["GIT_CONFIG_GLOBAL"] = str(config)
    env["TMUX_TMPDIR"] = str((stage / "t").resolve(strict=True))
    env["PATH"] = f"{stage / 'case/bin'}:{env['PATH']}"
    return env


def verify_private_session_snapshot(stage, session):
    names = {
        entry["name"]
        for snapshot in (stage / "case/state/tmux").glob("*.json")
        for entry in json.loads(snapshot.read_text())["sessions"]
    }
    if names != {session}:
        raise RuntimeError("The saved kwt sessions do not match the isolated fixture")


def check_pane(root, env, session, checkout, helper):
    pane = invoke(env, root, "tmux", "-u", "-L", "kwt", "display-message", "-p", "-t", "=" + session + ":",
                  "#{socket_path}\t#{pane_current_path}").strip().split("\t")
    if (len(pane) != 2 or not Path(pane[0]).is_relative_to(Path(env["TMUX_TMPDIR"]))
            or Path(pane[1]).resolve() != checkout.resolve()):
        raise RuntimeError(f"Unexpected socket or pane after opening {checkout}: {pane!r}")
    if not any((root / "case/state/tmux").glob("*.json")):
        # A quick quit can precede the first periodic session snapshot.
        invoke(env, checkout, helper, "session", "snapshot", "--json")
    verify_private_session_snapshot(root, session)


def prepare_unlocked_measurement(env, main, git):
    unlocked = main / "measurement.bin"
    unlocked.write_bytes(b"Initial native fixture measurement.\n")
    invoke(env, main, git, "annex", "add", "--force-large", "--backend=SHA256E", "--", unlocked.name)
    invoke(env, main, git, "commit", "-qm", "Record measurement", "--", unlocked.name)
    invoke(env, main, git, "annex", "unlock", "--", unlocked.name)
    invoke(env, main, git, "commit", "-qm", "Store measurement unlocked", "--", unlocked.name)
    if not invoke(env, main, git, "ls-tree", "HEAD", unlocked.name).startswith("100644 "):
        raise RuntimeError("Fixture did not commit an unlocked annex pointer")


def verify_unlocked_edit(env, checkout, git):
    measurement = checkout / "measurement.bin"
    if measurement.is_symlink() or measurement.read_bytes() != b"Initial native fixture measurement.\n":
        raise RuntimeError("The opened worktree did not materialize its resident unlocked file")
    edited = b"New native fixture measurement.\n"
    measurement.write_bytes(edited)
    invoke(env, checkout, git, "add", "--", measurement.name)
    staged = invoke(env, checkout, git, "show", f":{measurement.name}").strip()
    key = f"SHA256E-s{len(edited)}--{hashlib.sha256(edited).hexdigest()}.bin"
    if staged != "/annex/objects/" + key or measurement.read_bytes() != edited:
        raise RuntimeError("Git did not stage the edited file as its new annex key")
    return {"opened_unlocked_file": "resident bytes", "ordinary_git_add": "staged new annex key"}


def verify_removal(info):
    main, moved = Path(info["main"]), Path(info["moved"])
    if moved.exists() or digest(main / "payload.bin") != info["payload"]:
        raise RuntimeError("Checkout was not cleanly removed or the original payload changed")
    branch = subprocess.check_output([info["git"], "-C", main, "rev-parse", "refs/heads/linked"], text=True).strip()
    if branch != info["head"]:
        raise RuntimeError("Branch changed during removal")


def exercise(stage, info):
    env = fixture_env(stage)
    main, moved, git = Path(info["main"]), Path(info["moved"]), info["git"]
    helper = Path(info["app"]) / "Contents/Helpers/kwt"
    scratch = moved / "scratch"
    scratch.write_bytes(b"private work in progress\n")
    remove = (helper, "remove", "--if-generation", info["generation"], moved)
    invoke(env, main, *remove, failure="contains modified")
    with (main / ".git/info/exclude").open("a") as excludes:
        excludes.write("\n/scratch\n")
    invoke(env, moved, git, "check-ignore", "--", "scratch")
    invoke(env, main, *remove)
    verify_removal(info)
    registered = json.loads(invoke(env, main, helper, "list", "--json"))
    if any(Path(row["path"]) == moved for row in registered):
        raise RuntimeError("Removed checkout remains visible")

    superproject, checkout = stage / "superproject", stage / "submodule-worktree"
    invoke(env, stage, "datalad", "create", "--no-annex", superproject)
    invoke(env, superproject, helper, "projects", "add", superproject, "--json")
    plain = stage / "ordinary-worktree"
    invoke(env, superproject, helper, "add", "--no-launch", "-b", "ordinary", plain)
    rows = json.loads(invoke(env, superproject, helper, "list", "--json"))
    ordinary = next(row for row in rows if Path(row["path"]) == plain and row["branch"] == "ordinary")
    if (superproject / ".datalad/config").read_bytes() != (plain / ".datalad/config").read_bytes():
        raise RuntimeError("The ordinary checkout lost its DataLad configuration")
    invoke(env, superproject, helper, "remove", "--if-generation", ordinary["generation"], plain)
    if plain.exists() or invoke(env, superproject, git, "rev-parse", "ordinary").strip() != ordinary["commit_hash"]:
        raise RuntimeError("Ordinary checkout removal changed its retained branch")

    child = superproject / "child"
    invoke(env, stage, "datalad", "create", "--no-annex", "-d", superproject, child)
    invoke(env, superproject, git, "worktree", "add", "-b", "control", checkout)
    invoke(env, checkout, git, "-c", "protocol.file.allow=always", "-c", f"submodule.child.url={child}",
           "submodule", "update", "--init", "--", "child")
    rows = json.loads(invoke(env, superproject, helper, "list", "--json"))
    control = next(row for row in rows if Path(row["path"]) == checkout)
    child_head = invoke(env, checkout / "child", git, "rev-parse", "HEAD")
    invoke(env, superproject, helper, "remove", "--if-generation", control["generation"], checkout,
           failure="submodules")
    if child_head != invoke(env, checkout / "child", git, "rev-parse", "HEAD"):
        raise RuntimeError("Refusal changed the populated subdataset")
    return {"inventory_after_move": "passed", "generation_after_move": "preserved",
            "dirty_removal": "refused", "ignored_removal": "removed without force",
            "annex_payload_sha256": info["payload"], "linked_branch": "preserved",
            "ordinary_datalad_worktree": "created, listed, read, removed with branch preserved",
            "populated_subdataset_removal": "refused and subdataset HEAD preserved"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--app", required=True, type=Path)
    p.add_argument("--git", required=True, type=Path)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--ui", action="store_true",
                   help="Launch the installed app on the moved fixture; remove linked in its sidebar and quit")
    modes.add_argument("--ui-open", action="store_true",
                       help="Open linked in the app, try Remove Worktree with its terminal running, then quit")
    modes.add_argument("--ui-create", action="store_true",
                       help="Create native-check from the project's New Worktree sheet, open its terminal, and quit")
    modes.add_argument("--ui-existing", action="store_true",
                       help="Create a worktree for the existing native-saved branch, open its terminal, and quit")
    args = p.parse_args()
    creating = args.ui_create or args.ui_existing
    root = fixture(args.app.resolve(strict=True), args.git.absolute())
    info = json.loads((root / "fixture.json").read_text())
    env = fixture_env(root)
    if creating:
        # Exercise the normal hook policy, including the existing-branch guard.
        # This fixture already has an empty HOME and isolated global/system config.
        for name in ("GIT_CONFIG_COUNT", "GIT_CONFIG_KEY_0", "GIT_CONFIG_VALUE_0"):
            env.pop(name)
    print(f"Fixture: {root.relative_to(ROOT)}", flush=True)
    active_session = info["session"] if args.ui_open else None
    helper = args.app / "Contents/Helpers/kwt"
    try:
        if args.ui or args.ui_open or creating:
            if creating:
                main = Path(info["main"])
                prepare_unlocked_measurement(env, main, info["git"])
                if args.ui_existing:
                    invoke(env, main, info["git"], "branch", "native-saved")
                (main / ".kwt.toml").write_text('[worktree]\nbasedir = ".."\n[naming]\ntemplate = "main={{.Branch}}"\n')
                invoke(env, main, helper, "config", "trust", "--yes", main)
            if args.ui_open:
                with (Path(info["main"]) / ".git/info/exclude").open("a") as exclude:
                    exclude.write("\n/scratch\n")
                (Path(info["moved"]) / "scratch").write_bytes(b"retain this local work\n")
            with (root / "gui.log").open("w") as log:
                subprocess.run([args.app / "Contents/MacOS/Ghosthub", "-ApplePersistenceIgnoreState", "YES",
                                "-SUEnableAutomaticChecks", "NO", "-ghosthub.settings.application.onboardingCompleted",
                                "YES"], env=env, cwd=root, stdout=log, stderr=log, check=True)
            if creating:
                branch = "native-saved" if args.ui_existing else "native-check"
                main = Path(info["main"])
                rows = json.loads(invoke(env, main, helper, "list", "--json"))
                row = next(item for item in rows if item["branch"] == branch)
                checkout = Path(row["path"])
                if checkout.resolve() != (main.parent / ("main=" + branch)).resolve():
                    raise RuntimeError("The new worktree ignored the trusted repository-specific placement")
                active_session = row["session_name"]
                check_pane(root, env, active_session, checkout, helper)
                if invoke(env, checkout, info["git"], "config", "--local", "--get", "annex.private").strip() != "true":
                    raise RuntimeError("The new worktree lost its private annex setting")
                if digest(checkout / "payload.bin") != info["payload"]:
                    raise RuntimeError("The new worktree cannot immediately read the annexed payload")
                edit_result = verify_unlocked_edit(env, checkout, info["git"])
                invoke(env, checkout, info["git"], "annex", "info", "--fast")
                result = {"native_ui_create": "passed", "native_ui_open_created": "passed",
                          "private_socket_and_inventory": "verified", "git_annex_info": "passed",
                          "immediate_payload_sha256": info["payload"], "repository_local_placement": "verified",
                          **edit_result}
            elif args.ui_open:
                check_pane(root, env, active_session, Path(info["moved"]), helper)
                invoke(env, Path(info["main"]), helper, "remove", "--if-generation", info["generation"],
                       "--if-session-name", active_session, "--if-session-absent", info["moved"], failure="session")
                if (Path(info["moved"]) / "scratch").read_bytes() != b"retain this local work\n":
                    raise RuntimeError("Refused UI removal lost an ignored file")
                result = {"native_ui_open": "passed", "pane_cwd": "moved checkout",
                          "native_ui_live_removal": "asked to stop the live session before removal",
                          "kwt_session_absence_condition": "refused while the session was running",
                          "tmux_session": "preserved", "ignored_file_in_live_checkout": "preserved",
                          "private_socket_and_inventory": "verified"}
            else:
                verify_removal(info)
                result = {"native_ui_clean_removal": "passed", "linked_branch": "preserved",
                          "annex_payload_sha256": info["payload"]}
        else:
            result = exercise(root, info)
        (root / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result, indent=2))
    finally:
        if active_session:
            subprocess.run(["tmux", "-L", "kwt", "kill-session", "-t", "=" + active_session],
                           cwd=root, env=env, capture_output=True)
        subprocess.run([args.app / "Contents/Helpers/kwt", "daemon", "stop"], cwd=root,
                       env=env, capture_output=True)
        shutil.rmtree((root / "t").resolve(strict=True))


if __name__ == "__main__":
    main()
