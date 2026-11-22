#!/usr/bin/env python3
"""NBA Scores fetcher (Adaptive AI Technologies, MIT).
Polls the public NBA data feed (cdn.nba.com, falling back to NBA's S3 origin) and writes ~/.cache/nba-scores/scores.json
for the Omarchy bar widget. No keys, no login, no telemetry."""
import json, os, re, sys, time, threading, subprocess, urllib.request
from datetime import datetime, timezone, timedelta

LOCAL_TZ = datetime.now().astimezone().tzinfo
CACHE = os.path.expanduser(os.environ.get("XDG_CACHE_HOME", "~/.cache") + "/nba-scores")
CONF = os.path.expanduser(os.environ.get("XDG_CONFIG_HOME", "~/.config") + "/nba-scores/config.json")
CLUTCH_SEEN = "clutch-notified.json"
SB = "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json"
BOX = "https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{}.json"
SCHED = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"
DEFAULT = {"favourites": [], "notify": True, "liveInterval": 30, "idleInterval": 600,
           "scheduleHours": 12,
           "donateUrl": "upi://pay?ver=01&mode=01&purpose=00&mc=0000&qrMedium=02&pa=9629734560@hdfc&pn=PRADEEP%20CHANDAR%20T"}

def conf():
    c = dict(DEFAULT)
    try:
        with open(CONF) as f:
            c.update(json.load(f))
    except FileNotFoundError:
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        with open(CONF, "w") as f:
            json.dump(DEFAULT, f, indent=2)
    except Exception:
        pass
    return c

# cdn.nba.com sits behind a CDN that returns 403 in some regions; the same official
# files are served by NBA's own S3 origin, used as a fallback.
def log(msg):
    """One line to stdout; systemd stores it in journald (journalctl --user -u nba-scores)."""
    print(msg, file=sys.stdout, flush=True)

ORIGIN = "https://nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com/NBA"

def get(url, timeout=15):
    name = url.rsplit("/", 1)[-1]
    t0 = time.monotonic()
    try:
        d = _get(url, timeout)
        src = "cdn"
    except Exception as e1:
        try:
            d = _get(url.replace("https://cdn.nba.com/static/json", ORIGIN), timeout)
            src = "s3"
        except Exception as e2:
            log(f"fetch-error {name} cdn={str(e1)[:80]} s3={str(e2)[:80]} ms={int((time.monotonic()-t0)*1000)}")
            raise
    log(f"fetch {name} src={src} ms={int((time.monotonic()-t0)*1000)}")
    return d

def _get(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 omarchy-nba-scores", "Referer": "https://www.nba.com/"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def write(name, data):
    os.makedirs(CACHE, exist_ok=True)
    tmp = os.path.join(CACHE, name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(data, f)
    os.replace(tmp, os.path.join(CACHE, name))

def local(utc):
    try:
        return datetime.fromisoformat(utc.replace("Z", "+00:00")).astimezone(LOCAL_TZ)
    except Exception:
        return None

def tz(t):
    return t.strftime("%Z") if t else ""

def clock(s):  # PT03M12.00S -> 3:12
    try:
        m, sec = s.replace("PT", "").replace("S", "").split("M")
        return f"{int(m)}:{int(float(sec)):02d}"
    except Exception:
        return ""

def leaders(gid):
    try:
        g = get(BOX.format(gid))["game"]
        out = {}
        for side in ("homeTeam", "awayTeam"):
            ps = [p for p in g[side].get("players", []) if p.get("played") == "1"]
            ps.sort(key=lambda p: p["statistics"].get("points", 0), reverse=True)
            out[side] = [{"name": p.get("nameI", p.get("name")), "pts": p["statistics"].get("points", 0),
                          "reb": p["statistics"].get("reboundsTotal", 0), "ast": p["statistics"].get("assists", 0)} for p in ps[:3]]
        return out
    except Exception:
        return None

def _clean_env():
    """Drop AppImage/library overrides so /usr/bin/notify-send links the system libnotify."""
    env = os.environ.copy()
    env.pop("LD_LIBRARY_PATH", None)
    env.pop("LD_PRELOAD", None)
    uid = os.getuid()
    env.setdefault("XDG_RUNTIME_DIR", f"/run/user/{uid}")
    env.setdefault("DBUS_SESSION_BUS_ADDRESS", f"unix:path=/run/user/{uid}/bus")
    return env

def notify(title, body):
    try:
        subprocess.run(["notify-send", "-a", "NBA Scores", title, body], timeout=5, env=_clean_env())
    except Exception:
        pass

# Same three conditions as Model.js clutch(): live, Q4 with 0 < clock < 5:00, score gap < 20.
def is_clutch(g):
    if not g or g.get("status") != 2:
        return False
    m = re.match(r"^Q4\s+(\d+):(\d+)", str(g.get("statusText") or ""))
    if not m:
        return False
    secs = int(m.group(1)) * 60 + int(m.group(2))
    if not (0 < secs < 300):
        return False
    try:
        gap = abs(int(g.get("awayScore")) - int(g.get("homeScore")))
    except (TypeError, ValueError):
        return False
    return gap < 20

def live_watch_url(g):
    """Canonical nba.com game page with watchLive=true, which opens the live player (League Pass required)."""
    away = str(g.get("away") or "away").lower()
    home = str(g.get("home") or "home").lower()
    gid = str(g.get("gameId") or "")
    return f"https://www.nba.com/game/{away}-vs-{home}-{gid}?watchLive=true"

def load_clutch_seen():
    try:
        with open(os.path.join(CACHE, CLUTCH_SEEN)) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def save_clutch_seen(seen):
    write(CLUTCH_SEEN, seen)

def open_live(url):
    """Open the game full screen in the NBA web app (Brave --app), aiming at the live stream."""
    if not url.startswith("https://www.nba.com/"):
        return
    script = r'''
set +e
url="$1"
before="[]"
if command -v hyprctl >/dev/null 2>&1; then
  before=$(hyprctl clients -j 2>/dev/null || echo '[]')
fi
if command -v omarchy-launch-webapp >/dev/null 2>&1; then
  omarchy-launch-webapp "$url" --start-fullscreen &
elif [ -x /opt/brave-bin/brave ]; then
  /opt/brave-bin/brave --app="$url" --start-fullscreen >/dev/null 2>&1 &
elif command -v brave-browser >/dev/null 2>&1; then
  brave-browser --app="$url" --start-fullscreen >/dev/null 2>&1 &
else
  xdg-open "$url" >/dev/null 2>&1 &
fi
if ! command -v hyprctl >/dev/null 2>&1; then
  exit 0
fi
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do
  sleep 0.25
  python3 - "$before" <<'PY' && exit 0
import json, sys, subprocess
try:
    before = json.loads(sys.argv[1] or "[]")
except Exception:
    before = []
old = {c.get("address") for c in before if isinstance(c, dict)}
try:
    clients = json.loads(subprocess.check_output(["hyprctl", "clients", "-j"], text=True))
except Exception:
    sys.exit(1)
cands = []
for c in clients:
    if c.get("address") in old:
        continue
    blob = " ".join(str(c.get(k) or "") for k in ("title", "class", "initialClass", "initialTitle")).lower()
    if "nba.com" in blob or "nba" in blob or "brave" in blob or "chromium" in blob:
        cands.append(c)
if not cands:
    sys.exit(1)
cands.sort(key=lambda c: (0 if "nba" in (str(c.get("title") or "") + str(c.get("initialTitle") or "")).lower() else 1))
c = cands[0]
fs = c.get("fullscreen")
if fs in (True, 1, 2, "1", "2"):
    sys.exit(0)
addr = c.get("address")
if not addr:
    sys.exit(1)
subprocess.run(["hyprctl", "dispatch", "focuswindow", f"address:{addr}"], check=False)
subprocess.run(["hyprctl", "dispatch", "fullscreen", "1"], check=False)
sys.exit(0)
PY
done
'''
    try:
        subprocess.Popen(["bash", "-c", script, "nba-open-live", url], env=_clean_env(), start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        log(f"open-live-error {type(e).__name__}: {str(e)[:200]}")

def _clutch_notify_wait(title, body, url):
    """Show one notification; if the user clicks it, open the live game. Never called on the fetch loop.

    Uses notify-send --action --wait as requested. Also sets Omarchy's
    omarchy-exec-argv hint so a click still works if the wait ends early
    (notification silencing/DND sends the toast straight to history).
    """
    try:
        script = os.path.abspath(__file__)
        exec_argv = json.dumps([sys.executable or "python3", script, "--open-live", url])
        r = subprocess.run(
            ["notify-send", "-a", "NBA Scores", "-u", "normal",
             f"--hint=string:omarchy-exec-argv:{exec_argv}",
             "--action=default=Watch live", "--wait", "--", title, body],
            timeout=3600, capture_output=True, text=True, env=_clean_env())
        action = (r.stdout or "").strip().splitlines()[-1] if (r.stdout or "").strip() else ""
        if r.returncode == 0 and action in ("default", "0", "watch", "Watch live"):
            log(f"clutch-click {action} {url}")
            open_live(url)
        else:
            log(f"clutch-notify-closed action={action!r} rc={r.returncode}")
    except Exception as e:
        log(f"clutch-notify-error {type(e).__name__}: {str(e)[:200]}")

def notify_clutch(g):
    clock_txt = str(g.get("statusText") or "Q4")
    title = f"{g.get('away')} {g.get('awayScore')}-{g.get('homeScore')} {g.get('home')} · {clock_txt}"
    body = "Final hours for this match."
    url = live_watch_url(g)
    t = threading.Thread(target=_clutch_notify_wait, args=(title, body, url), daemon=True, name=f"clutch-{g.get('gameId')}")
    t.start()

def upcoming(c, cache):
    if time.time() - cache.get("t", 0) < float(c["scheduleHours"]) * 3600:
        return cache
    try:
        now = datetime.now(timezone.utc)
        up = []
        for d in get(SCHED, 60)["leagueSchedule"]["gameDates"]:
            for g in d["games"]:
                t = local(g.get("gameDateTimeUTC", ""))
                if t and t > now:
                    up.append({"gameId": g["gameId"], "away": g["awayTeam"]["teamTricode"], "home": g["homeTeam"]["teamTricode"],
                               "start": t.strftime("%a %d %b %H:%M ") + tz(t), "ts": t.timestamp()})
        up.sort(key=lambda x: x["ts"])
        return {"t": time.time(), "upcoming": up[:10]}
    except Exception:
        return cache

def main():
    state, sched, box, seen, boxAt, finals = {}, {}, {}, {}, {}, {}
    clutch_seen = load_clutch_seen()
    log("start")
    while True:
        c = conf()
        live = False
        try:
            sb = get(SB)["scoreboard"]
            fav = set(str(x).upper() for x in c["favourites"])
            games = []
            for g in sb["games"]:
                st, gid = g["gameStatus"], g["gameId"]  # 1 scheduled, 2 live, 3 final
                a, h = g["awayTeam"], g["homeTeam"]
                t = local(g.get("gameTimeUTC", ""))
                if st == 2:
                    live = True
                if st == 3 and seen.get(gid) == 2:
                    finals[gid] = int(time.time())  # only finals we watched happen get a FINAL flash
                if seen.get(gid) != st:
                    log(f"state {a['teamTricode']}@{h['teamTricode']} {gid} {seen.get(gid)}->{st} {a['score']}-{h['score']}")
                    seen[gid] = st
                # Box scores are the slow part (one request per game): refresh live ones at most every 2 min.
                if (st == 2 and time.time() - boxAt.get(gid, 0) >= 120) or (st == 3 and gid not in box):
                    lb = leaders(gid)
                    boxAt[gid] = time.time()
                    if lb:
                        box[gid] = lb
                gst = g.get("gameStatusText", "").strip()
                gc = clock(g.get("gameClock", ""))
                if st == 2:
                    # Breaks (halftime, end of quarter) report a 0:00 clock; NBA's own text ("Half", "End Q2") is clearer.
                    status = f"Q{g['period']} {gc}" if gc and gc != "0:00" else (gst or f"Q{g['period']}")
                elif st == 1:
                    status = (t.strftime("%H:%M ") + tz(t)) if t else gst
                else:
                    status = gst
                rec = {"gameId": gid, "status": st, "statusText": status,
                       "away": a["teamTricode"], "home": h["teamTricode"],
                       "awayScore": a["score"], "homeScore": h["score"],
                       "start": (t.strftime("%H:%M ") + tz(t)) if t else "",
                       "url": f"https://www.nba.com/game/{gid}", "leaders": box.get(gid),
                       "finalAt": finals.get(gid)}
                games.append(rec)
                if c["notify"] and fav & {a["teamTricode"], h["teamTricode"]}:
                    if state.get(gid) is not None and state[gid] != st:
                        if st == 2:
                            notify("Tip-off", f"{a['teamTricode']} @ {h['teamTricode']}")
                        elif st == 3:
                            notify("Final", f"{a['teamTricode']} {a['score']}–{h['score']} {h['teamTricode']}")
                    state[gid] = st
                if c.get("notify") and is_clutch(rec) and gid not in clutch_seen:
                    clutch_seen[gid] = datetime.now(LOCAL_TZ).isoformat()
                    save_clutch_seen(clutch_seen)
                    log(f"clutch-notify {a['teamTricode']}@{h['teamTricode']} {gid} {status} {a['score']}-{h['score']}")
                    notify_clutch(rec)
            if not games or all(x["status"] == 3 for x in games):
                sched = upcoming(c, sched)
            write("scores.json", {"ok": True, "gameDate": sb.get("gameDate"),
                                  "updated": datetime.now(LOCAL_TZ).strftime("%H:%M:%S %Z"),
                                  "live": live, "games": games, "upcoming": sched.get("upcoming", []),
                                  "donateUrl": str(c.get("donateUrl") or "")})
        except Exception as e:
            log(f"error {type(e).__name__}: {str(e)[:200]}")
            try:
                with open(os.path.join(CACHE, "scores.json")) as f:
                    old = json.load(f)
            except Exception:
                old = {"games": [], "upcoming": []}
            old.update({"ok": False, "error": str(e)[:200], "donateUrl": str(c.get("donateUrl") or "")})
            write("scores.json", old)
        time.sleep(max(10, int(c["liveInterval"] if live else c["idleInterval"])))

if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--open-live":
        open_live(sys.argv[2])
        # Give the launcher a moment to detach before this process exits.
        time.sleep(0.2)
        sys.exit(0)
    main()
