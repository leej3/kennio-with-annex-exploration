#!/bin/sh
# Complete the Git installation and select it for interactive use.
set -eu
build=${1:?Pass the Git source directory produced by git-macos.sh}
prefix="$HOME/.local/opt/kenn/compat"
bin="$HOME/.local/bin"
make -C "$build" prefix="$prefix" NO_RUST=YesPlease NO_GETTEXT=YesPlease NO_TCLTK=YesPlease install-git-credential-osxkeychain
make -C "$build/contrib/subtree" prefix="$prefix" install
make -C "$build/contrib/credential/netrc" prefix="$prefix" install
install -m 755 "$build/contrib/git-jump/git-jump" "$prefix/libexec/git-core/git-jump"
# Carry the workstation's existing Git system settings through the prefix change.
if command -v brew >/dev/null 2>&1; then
    config="$(brew --prefix)/etc/gitconfig"
    if [ -f "$config" ]; then
        mkdir -p "$prefix/etc"
        if ! "$prefix/bin/git" config --file "$prefix/etc/gitconfig" --get-all include.path | grep -Fxq "$config"; then
            "$prefix/bin/git" config --file "$prefix/etc/gitconfig" --add include.path "$config"
        fi
    fi
fi
mkdir -p "$bin"
for name in git git-annex; do
    if [ -e "$bin/$name" ] || [ -L "$bin/$name" ]; then
        test "$(readlink "$bin/$name")" = "$prefix/bin/$name" || { echo "Review existing $bin/$name" >&2; exit 1; }
    else
        ln -s "$prefix/bin/$name" "$bin/$name"
    fi
done
install -m 755 deployment/datalad-macos "$bin/datalad"
install -m 755 deployment/kenn-compat "$bin/kenn-compat"
