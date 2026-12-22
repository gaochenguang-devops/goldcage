#!/bin/bash
# Run inside isolate.sh (never operate on the user's display).
set -euo pipefail
[[ ${HOME:-} == /tmp/tmp.* && $XDG_RUNTIME_DIR == "$HOME/run" && $DISPLAY != :1.0 ]]
B="$PWD/desktop/root/usr/local/bin"
mkdir -p "$HOME/.config/xfce4/desktop"
echo sentinel > "$HOME/.config/xfce4/desktop/icons.screen9.yaml"
echo sentinel > "$HOME/Desktop/example.desktop"
chmod 644 "$HOME/Desktop/example.desktop"
xfwm4 --compositor=off &
wm=$!
sleep .4
xfsettingsd --no-daemon &
xfce4-panel --disable-wm-check &
xfdesktop &
desk=$!
sleep .7
box-wallpaper
"$B/box-launchers"
"$B/box-launchers"
browser=google-chrome.desktop
command -v google-chrome-stable >/dev/null || browser=chromium.desktop
test "$(XDG_CURRENT_DESKTOP=XFCE xdg-settings get default-web-browser)" = "$browser"
for type in text/html application/xhtml+xml x-scheme-handler/http x-scheme-handler/https; do
  test "$(XDG_CURRENT_DESKTOP=XFCE xdg-mime query default "$type")" = "$browser"
done
grep -Fq "gio launch" "$HOME/.local/share/xfce4/helpers/$browser"
echo "PASS XFCE browser and web link defaults"
test -x "$HOME/Desktop/goldcage-studio.desktop"
test -x "$HOME/Desktop/codex.desktop"
desktop-file-validate "$HOME/Desktop/codex.desktop"
test ! -x "$HOME/Desktop/example.desktop"
grep -qx sentinel "$HOME/.config/xfce4/desktop/icons.screen9.yaml"
if grep -q "example.desktop" "$HOME/.local/state/goldcage-studio/launchers.sha256"; then exit 1; fi
desktop-file-validate "$HOME/Desktop/goldcage-studio.desktop"
echo "PASS launcher idempotence, icon layout retained, user file untouched"
"$B/desktop-resize-watch" --verbose >"$HOME/resize.log" &
watcher=$!
"$B/box-studio" --setup
sleep 2.3
kill -0 "$desk"
echo "BEFORE desktop PID $desk"
xrandr --newmode "1180x760" 75 1180 1200 1250 1300 760 765 768 780
xrandr --addmode screen 1180x760
for size in 1180x760 1440x900 1180x760; do
  xrandr --output screen --mode "$size"
  sleep .07
done
sleep 1
cat "$HOME/resize.log"
[[ $(grep -c ^reload "$HOME/resize.log") == 2 ]]
grep -q '^reload 1180x760' "$HOME/resize.log"
kill -0 "$desk"
echo "PASS resize; AFTER same desktop PID $desk"
xrandr --output screen --mode 1440x900
sleep 1
xdotool key ctrl+alt+g
id=$(timeout 6 xdotool search --sync --onlyvisible --name 'GoldCage Studio' |head -1)
echo "PASS Ctrl+Alt+G window $id"
gio launch "$HOME/Desktop/goldcage-studio.desktop"
sleep .7
[[ $(xdotool search --onlyvisible --name 'GoldCage Studio' |wc -l) == 1 ]]
echo "PASS gio single instance"
xdotool windowactivate --sync "$id" key ctrl+k
sleep .4
palette=$(timeout 5 xdotool search --sync --onlyvisible --name "Command palette" | head -1)
xdotool windowactivate --sync "$palette"
xdotool key Escape
sleep .3
xdotool windowactivate --sync "$id" key ctrl+1
echo "PASS command palette keyboard shortcut"
xdotool windowactivate --sync "$id" key 4
timeout 5 xdotool search --sync --onlyvisible --class 'xfce4-terminal' |head -1
echo "PASS key 4 launched terminal"
# Probe the launcher without using personal credentials or making any requests.
mkdir -p "$HOME/.local/bin"
printf '%s\n' '#!/bin/bash' 'pwd > "$HOME/codex-launched"' > "$HOME/.local/bin/codex"
chmod +x "$HOME/.local/bin/codex"
xdotool windowactivate --sync "$id" key 5
for i in {1..40}; do [[ -s "$HOME/codex-launched" ]] && break; sleep .1; done
grep -qx /workspace/code "$HOME/codex-launched"
echo "PASS key 5 Codex launcher probe in /workspace/code"
xdotool windowactivate --sync "$id"
xdotool key ctrl+k
sleep .4
palette=$(timeout 5 xdotool search --sync --onlyvisible --name "Command palette" | head -1)
xdotool windowactivate --sync "$palette"
xdotool type --delay 40 "$HOME"
xdotool key Return
timeout 5 xdotool search --sync --onlyvisible --class 'Thunar' |head -1
echo "PASS open home directory"
xdotool windowactivate --sync "$id" key Escape
sleep .5
if xdotool search --onlyvisible --name 'GoldCage Studio'; then exit 1; fi
kill "$watcher" "$desk" "$wm"
echo "PASS Esc closes Studio"
