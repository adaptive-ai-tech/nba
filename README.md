# NBA Scores for Omarchy

Live NBA scores in the Omarchy (Quattro) bar, by [Adaptive AI Technologies](https://adaptiveai.in).
Free for everyone, no account or login needed.

<!-- Screenshot: add preview.png (bar + open dropdown) here -->
<!-- ![NBA Scores](preview.png) -->

## How it works
- A small Python fetcher runs as a **systemd `--user` service** and polls the public NBA CDN
  (today's scoreboard, per-game box scores, season schedule). It writes `~/.cache/nba-scores/scores.json`.
- The bar widget only reads that local file, so the shell never waits on the network.
- Polls every 30 s while games are live and every 10 min otherwise. Times use your system time zone.

## Install
```sh
omarchy plugin add https://github.com/adaptive-ai-tech/nba.git --enable
~/.config/omarchy/plugins/io.github.adaptive-ai-tech.nba/install.sh   # starts the user service, no sudo
```
Recommended placement (next to the clock): `omarchy bar move io.github.adaptive-ai-tech.nba --after omarchy.clock`

Requires `python3`, `systemd --user`, and Brave (`/opt/brave-bin/brave` or Omarchy's `omarchy-launch-webapp`) for game pages and the live-stream pop-up.

## Usage
- **Bar:** only close, late games — live fourth quarter, under 5:00 left, and a score gap under 20 points (`LAL 102-98 BOS Q4`). If none qualify, the bar shrinks to a small 🏀 icon. Other games stay off the bar.
- **Hover the widget (including the icon):** lists every game today with score, status and key stats (top scorer points/rebounds/assists per side, when available).
- **Click the widget (including the icon):** a dropdown under the bar lists today's full match list with score, clock/status and start time.
- **Click a game in the dropdown:** opens that game full screen on its live/gamecast page, `https://www.nba.com/game/<away>-vs-<home>-<gameId>?watchLive=true`. If the window cannot be made full screen automatically, the same page is still opened so one click in the player (or Super+F) will do it.
- **Last-five-minutes pop-up:** the first time a game is in the last five minutes (Q4 or overtime, 5:00 or less left, any score gap) a plain desktop notification appears: title `Last five minutes of this match`, body like `LAL 101 – BOS 99 · Q4 3:12`. One pop-up per game (remembered so a restart does not alert again). This is separate from the bar, which still only shows close Q4 games.
- **Click the pop-up:** opens that game full screen in a Brave app window, aiming at the live stream:
  `https://www.nba.com/game/<away>-vs-<home>-<gameId>?watchLive=true`.
  Live video needs a signed-in NBA League Pass account in the browser. This plugin does not sign in, store credentials, or bypass anything. Without League Pass you get the game page or a sign-in/paywall, not a replay or highlights.
- If notification silencing (Do Not Disturb) is on, the alert is saved to notification history instead of popping up. Open history (Super+Shift+Alt+comma) and click it there. The same click still aims at the live stream.
- **▸ next to a game:** top three scorers per team. **Escape** closes the dropdown.

## Configure
`~/.config/nba-scores/config.json` (created on first run):
```json
{
  "favourites": ["LAL", "GSW"],
  "notify": true,
  "liveInterval": 30,
  "idleInterval": 600,
  "scheduleHours": 12,
  "donateUrl": "upi://pay?..."
}
```
- `notify`: when `true` (default), clutch games get the "Final hours for this match." pop-up, and `favourites` also get tip-off and final alerts.
- `favourites`: team tricodes that get a desktop notification (`notify-send`) at tip-off and at the final.
- `donateUrl`: payment link behind "Open in UPI app" under **♥ Support** (defaults to the maintainer's UPI link; set `""` to hide that link).

Logs: `journalctl --user -u nba-scores -f`

## Logs
Everything stays on your machine.
- Fetcher (fetch latency/source, fetch errors, game state changes): `journalctl --user -u nba-scores -f`
- Widget clicks (open game, box score, support): `~/.local/state/nba-scores/usage.log`, rotated at 512 KB into `usage.log.1` (under 1 MB total).

The bar shows scores only for clutch games (Q4, under 5:00 left, gap under 20) and collapses to a small 🏀 icon otherwise. Hover or click the icon for the rest of the slate.

### Live strip (optional second instance)
Add a second instance with `"mode": "strip"` to lay every qualifying clutch game out at once (e.g. `MIL 88-84 CHI Q4`).
When none qualify it shrinks to a small 🏀 icon; click it any time for the schedule, box scores and Support. In
`~/.config/omarchy/shell.json`, under `bar.layout.left`, after your existing items:

```json
{ "id": "io.github.adaptive-ai-tech.nba", "mode": "strip", "maxGames": 4, "finalSeconds": 600 }
```

With more than `maxGames` games it rotates through pages every 6 s.

## Privacy
No telemetry, no analytics, no accounts. The only network calls are HTTPS GETs for NBA's public JSON files: `cdn.nba.com`, falling back
to NBA's own origin `nba-prod-us-east-1-mediaops-stats.s3.amazonaws.com` where the CDN returns 403.
They are made by the local fetcher. Nothing is sent anywhere else.

## Remove
```sh
~/.config/omarchy/plugins/io.github.adaptive-ai-tech.nba/uninstall.sh   # stops service, deletes cache
omarchy plugin remove io.github.adaptive-ai-tech.nba
rm -rf ~/.config/nba-scores   # optional: your settings
```

## Support / Donate
NBA Scores is free for everyone, with no login. Donations are entirely optional.
If you'd like to support development by [Adaptive AI Technologies](https://adaptiveai.in), scan this
UPI QR (also shown from **♥ Support** in the dropdown footer):

<img src="assets/donate-qr.jpg" alt="UPI donation QR" width="240">


## License
MIT © Adaptive AI Technologies. Not affiliated with the NBA. Team names and data belong to their owners.
