#!/usr/bin/env python3
"""Open the Kata attachment vault from a Mac over its existing SSH connection."""
import argparse
from pathlib import Path
import re
import subprocess
import urllib.parse

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("ssh_host", help="SSH alias for the Kata host")
args = parser.parse_args()
if not re.fullmatch(r"[A-Za-z0-9][\w.@-]*", args.ssh_host):
    parser.error("supply an SSH host name")
ssh = ["ssh", "-o", "BatchMode=yes", "-o", "AddressFamily=any"]
remote = ('DOCBANK_HOME="$HOME/.local/share/kenn/kata-attachments" '
          '"$HOME/.local/opt/kenn/docbank-0.20.0/docbank" web --no-browser')
# Browser credentials stay in a private pipe from Docbank to Launch Services.
url = subprocess.check_output([*ssh, args.ssh_host, remote], text=True).strip()
target = urllib.parse.urlsplit(url)
if (target.scheme != "http" or target.username or target.password or not target.port
        or not re.fullmatch(r"docbank-[0-9a-f]+\.docbank\.localhost", target.hostname or "")
        or not target.fragment):
    raise SystemExit("Docbank did not return its expected loopback browser URL")
state = Path.home() / ".local/state/kenn-docbank-web"
state.mkdir(parents=True, mode=0o700, exist_ok=True)
port = str(target.port)
master = [*ssh, "-S", str(state / f"{args.ssh_host}-{port}.sock")]
if subprocess.run([*master, "-O", "check", args.ssh_host], capture_output=True).returncode:
    subprocess.run([*master, "-M", "-fN", "-o", "ExitOnForwardFailure=yes",
                    "-o", "ControlPersist=8h", "-L", f"127.0.0.1:{port}:127.0.0.1:{port}",
                    args.ssh_host], check=True)
open_url = """ObjC.import('AppKit')
const data = $.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile
const url = $.NSString.alloc.initWithDataEncoding(data, $.NSUTF8StringEncoding)
if (!$.NSWorkspace.sharedWorkspace.openURL($.NSURL.URLWithString(url))) throw Error('Cannot open Docbank')
"""
subprocess.run(["/usr/bin/osascript", "-l", "JavaScript", "-e", open_url],
               input=url, text=True, check=True)
