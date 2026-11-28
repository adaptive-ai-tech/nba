#!/bin/bash
# Open an NBA game on the live/game page and fullscreen the window on Omarchy/Hyprland.
# If fullscreen cannot be applied, the same page is still left open so the player
# can be made full screen with one click (or Super+F).
set -u
url=${1-}
case $url in
https://www.nba.com/*) ;;
*) echo "nba-scores: refusing to open a non-nba.com URL" >&2; exit 1 ;;
esac

# Inherit the graphical session when started from a user service / notification.
if [ -z "${WAYLAND_DISPLAY:-}${DISPLAY:-}" ]; then
  while IFS= read -r line; do
    case $line in
    WAYLAND_DISPLAY=*|DISPLAY=*|XDG_RUNTIME_DIR=*|DBUS_SESSION_BUS_ADDRESS=*|HYPRLAND_INSTANCE_SIGNATURE=*)
      export "$line"
      ;;
    esac
  done < <(systemctl --user show-environment 2>/dev/null)
fi
unset LD_LIBRARY_PATH LD_PRELOAD
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

before='[]'
if command -v hyprctl >/dev/null 2>&1; then
  before=$(hyprctl clients -j 2>/dev/null || echo '[]')
fi

if command -v omarchy-launch-webapp >/dev/null 2>&1; then
  omarchy-launch-webapp "$url" --start-fullscreen --new-window &
elif [ -x /opt/brave-bin/brave ]; then
  /opt/brave-bin/brave --app="$url" --start-fullscreen --new-window >/dev/null 2>&1 &
elif command -v brave >/dev/null 2>&1; then
  brave --app="$url" --start-fullscreen --new-window >/dev/null 2>&1 &
elif command -v brave-browser >/dev/null 2>&1; then
  brave-browser --app="$url" --start-fullscreen --new-window >/dev/null 2>&1 &
else
  # Last resort: the default browser on the same live/game page.
  xdg-open "$url" >/dev/null 2>&1 &
  exit 0
fi

# --start-fullscreen is often ignored when the compositor tiles the new window.
# On Omarchy (Hyprland 0.56 Lua dispatchers), ask the compositor to fullscreen it.
command -v hyprctl >/dev/null 2>&1 || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

python3 - "$before" <<'PY'
import json, sys, time, subprocess

try:
    old = {c.get("address") for c in json.loads(sys.argv[1] or "[]") if isinstance(c, dict) and c.get("address")}
except Exception:
    old = set()

def clients():
    try:
        return json.loads(subprocess.check_output(["hyprctl", "clients", "-j"], text=True))
    except Exception:
        return []

def ev(code):
    subprocess.run(["hyprctl", "eval", code], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

addr = None
for _ in range(24):
    time.sleep(0.25)
    cands = []
    for c in clients():
        a = c.get("address")
        if not a or a in old:
            continue
        blob = " ".join(str(c.get(k) or "") for k in ("title", "class", "initialClass", "initialTitle")).lower()
        if "nba.com" in blob or "nba" in blob or "brave" in blob or "chromium" in blob:
            score = (2 if "nba" in blob else 0) + (1 if "live" in blob else 0)
            cands.append((score, a, c))
    if cands:
        cands.sort(key=lambda x: -x[0])
        addr = cands[0][1]
        if cands[0][2].get("fullscreen") not in (0, None, "0"):
            sys.exit(0)
        break

if not addr:
    sys.exit(0)

ev(f'hl.dispatch(hl.dsp.window.fullscreen({{ mode = "fullscreen", window = "address:{addr}" }}))')
time.sleep(0.3)
for c in clients():
    if c.get("address") == addr and c.get("fullscreen") not in (0, None, "0"):
        sys.exit(0)

ev(f'hl.dispatch(hl.dsp.focus({{ window = "address:{addr}" }}))')
time.sleep(0.1)
ev('hl.dispatch(hl.dsp.window.fullscreen({ mode = "fullscreen" }))')
sys.exit(0)
PY
