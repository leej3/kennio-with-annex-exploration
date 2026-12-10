"""Install one pinned personal-stack release from a verified GitHub archive."""
import argparse
import hashlib
from pathlib import Path
import platform
import shutil
import tarfile
import tempfile
import urllib.request

RELEASES = {
    # component, OS, architecture: version, archive platform, GitHub asset digest
    ("docbank", "Linux", "x86_64"): (
        "0.20.0", "linux_amd64",
        "82204fb033cf5f91c3f444dcec8c77df15bc0d335ee651ec076352a44a674c97",
    ),
    ("roborev", "Darwin", "arm64"): (
        "0.78.0", "darwin_arm64",
        "d532a5490c7ad95504c880919b842d72a399576bbfa4861477486a5c84b06b7f",
    ),
}

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("component", choices=("docbank", "roborev"))
parser.add_argument("--cache", required=True, type=Path)
args = parser.parse_args()
name = args.component
key = (name, platform.system(), platform.machine())
if key not in RELEASES:
    parser.error(f"no pinned release for {key}")
version, target, digest = RELEASES[key]
asset = f"{name}_{version}_{target}.tar.gz"
url = f"https://github.com/kenn-io/{name}/releases/download/v{version}/{asset}"
args.cache.mkdir(parents=True, exist_ok=True)
archive = args.cache / asset
with tempfile.TemporaryDirectory(dir=args.cache) as tmp:
    source = archive
    if not archive.exists():
        source = Path(tmp) / asset
        with urllib.request.urlopen(url, timeout=90) as response, source.open("wb") as download:
            shutil.copyfileobj(response, download)
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise SystemExit(f"checksum mismatch for {source}")
    if source != archive:
        source.replace(archive)
destination = Path.home() / ".local/opt/kenn" / f"{name}-{version}" / name
destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
with tarfile.open(archive) as tar:
    member = tar.getmember(name)
    if not member.isfile():
        raise SystemExit(f"expected regular file {name}")
    binary = tar.extractfile(member).read()
if destination.exists():
    if destination.read_bytes() != binary:
        raise SystemExit(f"installed file differs: {destination}")
else:
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as output:
        output.write(binary)
    installed = Path(output.name)
    installed.chmod(0o755)
    installed.replace(destination)
print(destination)
