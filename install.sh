#!/usr/bin/env bash
set -euo pipefail

for cmd in curl tar python3; do
    command -v "$cmd" >/dev/null || { echo "Required command: $cmd" >&2; exit 1; }
done

work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
curl -fsSL https://codeload.github.com/slhaf/basic-memory/tar.gz/refs/heads/remote-clients -o "$work/source.tar.gz"
tar -xzf "$work/source.tar.gz" -C "$work" --strip-components=1
# Preserve interactive prompts when the installer itself is piped into bash.
if ( : </dev/tty ) 2>/dev/null; then
    python3 "$work/scripts/connect_remote.py" "$@" </dev/tty
else
    python3 "$work/scripts/connect_remote.py" "$@" </dev/null
fi
