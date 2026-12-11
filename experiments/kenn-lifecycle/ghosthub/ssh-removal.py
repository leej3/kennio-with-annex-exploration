"""Transfer the bundled Darwin helper over authenticated loopback SSH and replay removal."""

import argparse
import getpass
import hashlib
import os
from pathlib import Path
import plistlib
import shlex
import socket
import subprocess
import sys
import tempfile
import time

from check import OUTPUT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=Path("/Applications/Ghosthub.app"))
    parser.add_argument("--git", type=Path, required=True)
    args = parser.parse_args()
    contents = args.app / "Contents"
    package = contents / "Resources/KwtRemote/darwin-arm64/kwt"
    revision = plistlib.loads((contents / "Info.plist").read_bytes())["GhosthubRemoteKwtSourceRevision"]
    stage = Path(tempfile.mkdtemp(prefix="gh-ssh-check-", dir=OUTPUT))
    print("SSH fixture:", stage, flush=True)
    (stage / "home").mkdir()
    target = stage / "home/.ghosthub/helpers/kwt" / revision / "kwt"
    target.parent.mkdir(parents=True)
    payload = package.read_bytes()
    sha = hashlib.sha256(payload).hexdigest()
    with tempfile.TemporaryDirectory(dir=stage) as secret_dir:
        auth = Path(secret_dir)
        for name in ("server", "client"):
            subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", auth / name], check=True)
        with socket.socket() as bound:
            bound.bind(("127.0.0.1", 0))
            port = bound.getsockname()[1]
        (auth / "known_hosts").write_text(f"[127.0.0.1]:{port} " + (auth / "server.pub").read_text())
        handler = auth / "endpoint"
        quote = shlex.quote
        command = shlex.join([sys.executable, str(Path(__file__).with_name("removal.py").resolve()),
                              "--app", str(args.app), "--helper", str(target), "--git", str(args.git)])
        handler.write_text(f"""#!/bin/sh
set -eu
cd {quote(str(stage))}
export HOME={quote(str(stage / 'home'))}
export TMPDIR={quote(tempfile.gettempdir())}
export PATH={quote(str(args.git.parent) + ':' + os.environ['PATH'])}
case "$SSH_ORIGINAL_COMMAND" in
  install)
    cat >{quote(str(target) + '.tmp')}
    actual=$(/usr/bin/shasum -a 256 {quote(str(target) + '.tmp')} | /usr/bin/cut -d ' ' -f 1)
    test "$actual" = {sha}
    chmod 700 {quote(str(target) + '.tmp')}
    mv {quote(str(target) + '.tmp')} {quote(str(target))}
    ;;
  verify)
    {quote(str(target))} version | /usr/bin/head -n 1 | /usr/bin/grep -Fx 'kwt version {revision}'
    exec {command}
    ;;
  *) exit 1 ;;
esac
""")
        handler.chmod(0o700)
        config = auth / "sshd_config"
        config.write_text(f"""ListenAddress 127.0.0.1
Port {port}
HostKey {auth}/server
PidFile {auth}/pid
AllowUsers {getpass.getuser()}
AuthorizedKeysFile none
AuthorizedKeysCommand /bin/cat {auth}/client.pub
AuthorizedKeysCommandUser {getpass.getuser()}
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
DisableForwarding yes
PermitUserRC no
UsePAM no
ForceCommand /bin/sh {quote(str(handler))}
""")
        client = ["/usr/bin/ssh", "-F", "/dev/null", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                  "-o", "IdentityAgent=none", "-o", "StrictHostKeyChecking=yes", "-o", "GlobalKnownHostsFile=/dev/null",
                  "-o", f"UserKnownHostsFile={auth / 'known_hosts'}", "-o", "ConnectTimeout=5", "-i", auth / "client",
                  "-p", str(port), f"{getpass.getuser()}@127.0.0.1"]
        with (stage / "server.log").open("w") as log:
            server = subprocess.Popen(["/usr/sbin/sshd", "-D", "-e", "-f", config], stderr=log)
            try:
                for _ in range(50):
                    if server.poll() is not None:
                        raise RuntimeError(f"SSH server failed; see {stage / 'server.log'}")
                    if (auth / "pid").exists():
                        break
                    time.sleep(0.1)
                subprocess.run([*client, "install"], input=payload, check=True, timeout=90)
                subprocess.run([*client, "verify"], check=True, timeout=300)
            finally:
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=10)
    print("Verified pinned SSH host, helper digest and version:", sha, revision)


if __name__ == "__main__":
    main()
