#!/bin/sh
set -eu
# Microsoft stable 1.151.0, pinned commit and per-platform archive hashes.
commit=b0a88f1ae0e77a6c2f8c67a67ff4f514ab307a97
case "$1" in
  amd64) bytes=364431262; file=code-stable-x64-1797317908; sha=ce460d23c1e556c9f14030c19fbd056ca0224f1028c05b8833fcd9933472eac2 ;;
  arm64) bytes=339777516; file=code-stable-arm64-1797317844; sha=e41f406aa7294882294dc1a91f2e52fb0882e56f632a12e8c5c64fe00ee8cfda ;;
  *) echo "Unsupported VS Code architecture: $1" >&2; exit 1 ;;
esac
dest=$2
cache=${3:-}
if [ -z "$cache" ]; then
    cache=$(mktemp -d)
    trap 'rm -rf "$cache"' EXIT
fi
mkdir -p "$cache"
archive="$cache/$sha"
url="https://vscode.download.prss.microsoft.com/dbazure/download/stable/$commit/$file.tar.gz"
verify() { printf '%s  %s\n' "$sha" "$1" | sha256sum -c -; }
route=${VSCODE_ROUTE:-auto}
connections=${VSCODE_CONNECTIONS:-4}
case "$route" in
    auto|direct|proxy) ;;
    *) echo "Invalid VSCODE_ROUTE: $route" >&2; exit 1 ;;
esac
case "$connections" in
    [1-4]) ;;
    *) echo 'VSCODE_CONNECTIONS must be 1-4' >&2; exit 1 ;;
esac
transfer() {
    curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 600 "$@" "$url"
}
download() {
    if [ "$route" = auto ] && [ -n "${https_proxy:-${HTTPS_PROXY:-${all_proxy:-${ALL_PROXY:-}}}}" ]; then
        # Use the actual transfer as the probe. The first part runs before workers.
        transfer --noproxy '*' --connect-timeout 5 --speed-limit 131072 --speed-time 10 "$@" && return 0
        echo '[VS Code] direct transfer failed or stalled, retrying with build proxy' >&2
        route=proxy
    fi
    if [ "$route" = direct ]; then
        set -- --noproxy '*' "$@"
    fi
    transfer --retry 2 --connect-timeout 15 --speed-limit 1024 --speed-time 30 "$@"
}

# Fixed-size chunks allow interrupted builds to reuse completed ranges.
# A locked BuildKit cache gives this invocation exclusive access to the files.
parts="$archive.parts"
fetch_part() {
    n=$1
    start=$((n * 16777216))
    end=$((start + 16777215))
    if [ "$end" -ge "$bytes" ]; then end=$((bytes - 1)); fi
    len=$((end - start + 1))
    path=$(printf '%s/%03d' "$parts" "$n")
    if [ -f "$path" ] && [ "$(wc -c < "$path")" -eq "$len" ]; then
        echo "[VS Code] cached part $((n+1))/$count"
        return 0
    fi
    download -r "$start-$end" --max-filesize "$len" -o "$path.tmp" || return 1
    [ "$(wc -c < "$path.tmp")" -eq "$len" ] || return 1
    mv "$path.tmp" "$path" || return 1
    echo "[VS Code] downloaded part $((n+1))/$count"
}
parallel_download() {
    mkdir -p "$parts" || return 1
    count=$(((bytes + 16777215) / 16777216))
    # Check range support before starting concurrent transfers.
    fetch_part 0 || return 1
    i=1
    while [ "$i" -lt "$count" ]; do
        pids=""
        slot=0
        while [ "$slot" -lt "$connections" ]; do
            slot=$((slot+1))
            [ "$i" -lt "$count" ] || break
            fetch_part "$i" &
            pids="$pids $!"
            i=$((i+1))
        done
        failed=0
        for pid in $pids; do wait "$pid" || failed=1; done
        [ "$failed" = 0 ] || return 1
    done
    cat "$parts"/[0-9][0-9][0-9] > "$archive.tmp" || return 1
    verify "$archive.tmp" || { rm -rf "$parts"; return 1; }
}

local_package="${4:-}/$file.tar.gz"
if [ -f "$archive" ] && verify "$archive"; then
    echo '[VS Code] verified archive cache hit'
elif [ -n "${4:-}" ] && [ -f "$local_package" ] &&
     cp "$local_package" "$archive.tmp" && verify "$archive.tmp"; then
    mv "$archive.tmp" "$archive"
    rm -rf "$parts"
    echo '[VS Code] verified local archive, skipping download'
else
    echo "[VS Code] Microsoft stable $1 ($bytes bytes), route=$route"
    if [ "$connections" = 1 ] || ! parallel_download; then
        echo '[VS Code] using single connection'
        download -o "$archive.tmp" -w '[VS Code] %{size_download} bytes, %{time_total}s\n'
        verify "$archive.tmp"
    fi
    mv "$archive.tmp" "$archive"
    rm -rf "$parts"
fi
echo "[VS Code] extracting to $dest"
mkdir "$dest"
tar --no-same-owner --strip-components=1 -xzf "$archive" -C "$dest"
test -x "$dest/bin/code" && test -x "$dest/code"
echo '[VS Code] ready'
