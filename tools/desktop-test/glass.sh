#!/bin/bash
set -eu
[[ $HOME == /tmp/tmp.* && $XDG_RUNTIME_DIR == "$HOME/run" ]]
xfwm4 --compositor=on &
wm=$!
trap 'kill "$wm" 2>/dev/null || true' EXIT
sleep .6
/usr/bin/python3 -B tools/desktop-test/glass.py
