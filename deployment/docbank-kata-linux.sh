#!/bin/sh
# Run on the systemd user host that owns the existing Kata service.
set -eu
umask 077
: "${KATA_HOME:?Set KATA_HOME to the existing Kata service directory}"
test -f "$KATA_HOME/config.toml"
docbank="$HOME/.local/opt/kenn/docbank-0.20.0/docbank"
test -x "$docbank"
export DOCBANK_HOME="$HOME/.local/share/kenn/kata-attachments"
unitdir="$HOME/.config/systemd/user"
mkdir -p "$DOCBANK_HOME" "$unitdir/kenn-kata.service.d"
stage=$(mktemp -d "$unitdir/.docbank.XXXXXX")
trap 'rm -rf "$stage"' EXIT
cat > "$stage/kenn-docbank.service" <<'UNIT'
[Unit]
Description=Docbank vault for Kata attachments
[Service]
Environment=DOCBANK_HOME=%h/.local/share/kenn/kata-attachments
ExecStart=%h/.local/opt/kenn/docbank-0.20.0/docbank daemon run
UMask=0077
Restart=on-failure
RestartSec=3
[Install]
WantedBy=default.target
UNIT
cat > "$stage/docbank.conf" <<'UNIT'
[Unit]
Wants=kenn-docbank.service
After=kenn-docbank.service
[Service]
Environment=DOCBANK_HOME=%h/.local/share/kenn/kata-attachments
Environment=PATH=%h/.local/opt/kenn/docbank-0.20.0:%h/.local/bin:/usr/local/bin:/usr/bin:/bin
UNIT
copy_unit() {
    if [ -e "$2" ]; then
        cmp -s "$1" "$2" || { echo "Existing unit differs: $2" >&2; exit 1; }
    else
        install -m 600 "$1" "$2"
    fi
}

python3 - "$KATA_HOME/config.toml" <<'PY'
from pathlib import Path
import sys, tomllib
config = tomllib.loads(Path(sys.argv[1]).read_text())
if config.get("docbank") not in (None, {"local": True, "folder": "/kata"}):
    raise SystemExit("Existing Kata Docbank settings differ")
PY
copy_unit "$stage/kenn-docbank.service" "$unitdir/kenn-docbank.service"
copy_unit "$stage/docbank.conf" "$unitdir/kenn-kata.service.d/docbank.conf"
# Offer the same dedicated vault in the service owner's shell.
mkdir -p "$HOME/.local/bin"
cat > "$stage/kenn-docbank" <<'CLI'
#!/bin/sh
export DOCBANK_HOME="${DOCBANK_HOME:-$HOME/.local/share/kenn/kata-attachments}"
exec "$HOME/.local/opt/kenn/docbank-0.20.0/docbank" "$@"
CLI
if [ -e "$HOME/.local/bin/kenn-docbank" ]; then
    cmp "$stage/kenn-docbank" "$HOME/.local/bin/kenn-docbank"
else
    install -m 755 "$stage/kenn-docbank" "$HOME/.local/bin/kenn-docbank"
fi
# Keep the ordinary CLI on the same vault as the Kata attachment service.
cli="$HOME/.local/bin/docbank"
if [ -L "$cli" ] && [ "$(readlink "$cli")" = "$docbank" ]; then
    ln -s "$HOME/.local/bin/kenn-docbank" "$stage/docbank"
    mv -T "$stage/docbank" "$cli"
elif [ ! -e "$cli" ] && [ ! -L "$cli" ]; then
    ln -s "$HOME/.local/bin/kenn-docbank" "$cli"
else
    test "$(readlink "$cli")" = "$HOME/.local/bin/kenn-docbank"
fi
systemctl --user daemon-reload
systemctl --user enable --now kenn-docbank
for _ in 1 2 3 4 5; do
    pid=$(systemctl --user show --value -p MainPID kenn-docbank)
    status=$("$docbank" daemon status 2>/dev/null || true)
    case "$status" in *"running: pid $pid at "*) break ;; esac
    sleep 1
done
case "$status" in *"running: pid $pid at "*) ;; *) echo "Docbank service failed to start" >&2; exit 1 ;; esac
"$docbank" document tree / >/dev/null
# Kata's documented local integration follows Docbank's rotating runtime key.
# Have systemd own the restart so the original Kata unit and environment apply.
changed=$(python3 - "$KATA_HOME/config.toml" <<'PY'
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib
path = Path(sys.argv[1])
original = path.read_bytes()
if "docbank" not in tomllib.loads(original.decode()):
    backup = path.with_name("config.toml.before-docbank")
    if not backup.exists():
        shutil.copy2(path, backup)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as updated:
        updated.write(original.rstrip() + b'\n\n[docbank]\nlocal = true\nfolder = "/kata"\n')
    os.replace(updated.name, path)
    print("changed")
PY
)
kata_pid=$(systemctl --user show --value -p MainPID kenn-kata)
if [ "$changed" = changed ] || ! tr '\0' '\n' < "/proc/$kata_pid/environ" | grep -Fqx "DOCBANK_HOME=$DOCBANK_HOME"; then
    systemctl --user restart kenn-kata
fi
systemctl --user is-active kenn-docbank
systemctl --user is-active kenn-kata
