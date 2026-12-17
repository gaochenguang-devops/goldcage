#!/bin/sh
# Pin the complete release (including rg, bwrap and the code-mode host).
set -eu
version=0.178.0
case "$1" in
  amd64) arch=x86_64; sha=493626d618ba486c9322d273f475d28ab55d45301c4827f148b702a39377a84d ;;
  arm64) arch=aarch64; sha=bff839b7a3e92e73b3258f3edf5c518ce2c14d25541430f1e74f8bbb2fcaeb5c ;;
  *) echo "Unsupported Codex architecture: $1" >&2; exit 1 ;;
esac
dest=$2
# Optional BuildKit cache, keyed and checked by the pinned archive digest.
cache=${3:-}
archive=$cache/$sha
verify() { printf '%s  %s\n' "$sha" "$1" | sha256sum -c -; }
if [ -z "$cache" ] || [ ! -f "$archive" ] || ! verify "$archive"; then
    tmp=$(mktemp "${cache:-/tmp}/download.XXXXXX")
    trap 'rm -f "$tmp"' EXIT
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 3 --connect-timeout 20 --max-time 600 \
    "https://github.com/openai/codex/releases/download/rust-v$version/codex-package-$arch-unknown-linux-musl.tar.gz" -o "$tmp"
    verify "$tmp"
    if [ -n "$cache" ]; then
        mv "$tmp" "$archive"
    else
        archive=$tmp
    fi
fi
mkdir "$dest"
tar --no-same-owner -xzf "$archive" -C "$dest"
chmod 755 "$dest"/bin/* "$dest/codex-path/rg" "$dest/codex-resources/bwrap"
