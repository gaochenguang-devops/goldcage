#!/bin/bash
# Run a test on a private X server, private home and private D-Bus.
set -euo pipefail
xvfb=$(command -v Xvfb || echo /opt/selkies/libexec/selkies/Xvfb)
test -x "$xvfb"
tmp=$(mktemp -d)
trap 'if [[ -n ${pid:-} ]]; then kill "$pid" 2>/dev/null || :; wait "$pid" || :; fi; sleep .5; rm -rf -- "$tmp"' EXIT
export HOME="$tmp" XDG_CONFIG_HOME="$tmp/.config" XDG_CACHE_HOME="$tmp/.cache" XDG_DATA_HOME="$tmp/.local/share" XDG_RUNTIME_DIR="$tmp/run" XAUTHORITY="$tmp/.Xauthority"
mkdir -m700 -p "$XDG_RUNTIME_DIR" "$XDG_CONFIG_HOME/xfce4/xfconf/xfce-perchannel-xml" "$HOME/Desktop"
cp /defaults/xfce/*.xml "$XDG_CONFIG_HOME/xfce4/xfconf/xfce-perchannel-xml/"
unset DBUS_SESSION_BUS_ADDRESS SESSION_MANAGER WAYLAND_DISPLAY LD_PRELOAD GTK_IM_MODULE
export GDK_BACKEND=x11 GDK_SCALE="${TEST_SCALE:-1}" NO_AT_BRIDGE=1
touch "$XAUTHORITY"
cookie=$(mcookie)
xauth add :100 . "$cookie"
"$xvfb" -displayfd 3 -auth "$XAUTHORITY" -nolisten tcp -screen 0 "${TEST_SIZE:-1440x900}x24" 3>"$tmp/n" &
pid=$!
for i in {1..60}; do [[ -s "$tmp/n" ]] && break; sleep .05; done
export DISPLAY=":$(cat "$tmp/n")"
[[ "$DISPLAY" =~ ^:[0-9]+$ ]]
xauth add "$DISPLAY" . "$cookie"
xdpyinfo >/dev/null
dbus-run-session -- "$@"
