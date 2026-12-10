"""Import the local content of one annex key into a Docbank vault."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Annexed file to import under its checkout name")
    parser.add_argument("--dest", required=True, help="Docbank virtual directory")
    parser.add_argument("--stage-in", type=Path, required=True,
                        help="Existing directory with space for a temporary copy")
    parser.add_argument("--docbank", default="docbank", help="Path to the Docbank CLI")
    args = parser.parse_args()
    parent = args.file.parent.resolve(strict=True)
    git = ["git", "-C", str(parent), "annex"]
    key = subprocess.run([*git, "lookupkey", "--", args.file.name], stdout=subprocess.PIPE)
    if key.returncode or not key.stdout:
        parser.exit(1, f"No annex key found for {args.file}\n")
    key_name = os.fsdecode(key.stdout).removesuffix("\n")
    location = subprocess.run([*git, "contentlocation", "--", key_name], stdout=subprocess.PIPE)
    if location.returncode or not location.stdout:
        parser.exit(1, f"No local object available for {args.file} ({key_name}). Retrieve it first.\n")

    with tempfile.TemporaryDirectory(dir=args.stage_in, prefix="docbank-annex-") as stage:
        staged = Path(stage).resolve() / args.file.name
        source = parent / os.fsdecode(location.stdout).removesuffix("\n")
        shutil.copyfile(source, staged)
        result = subprocess.run([args.docbank, "document", "add", str(staged),
                                 "--dest", args.dest, "--json"], stdout=subprocess.PIPE)
        if result.returncode:
            if result.stdout:
                print(os.fsdecode(result.stdout), end="")
            raise SystemExit(result.returncode)
        print(json.dumps({"annex_key": key_name, "source": str(args.file),
                          "docbank": json.loads(result.stdout)}, indent=2))


if __name__ == "__main__":
    main()
