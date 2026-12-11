# Changelog

## 1.3.2
- Notification fix: the pop-up now fires for every live game in the last five minutes of the match (Q4 or any overtime, 5:00 or less on the clock), regardless of score gap. Before, it reused the bar filter, so blowouts (gap of 20 or more) and overtime never alerted.
- Pop-up is a plain notify-send: title `Last five minutes of this match`, body `LAL 101 – BOS 99 · Q4 3:12`. Clicking it still opens the live game through Omarchy's notification service.
- A game is only remembered as notified after notify-send succeeded, so a failed send is retried on the next poll.
- The bar filter (Q4 under 5:00, gap under 20) is unchanged.
- Re-run `install.sh` (or restart nba-scores.service after copying the fetcher) to pick this up; the QML update alone does not change the fetcher.

## 1.3.1
- Clicking a game in the dropdown opens its live/gamecast page (`/game/<away>-vs-<home>-<gameId>?watchLive=true`) in a Brave app window and fullscreens it on Hyprland. If the compositor cannot fullscreen the window, the same live page is still left open so the player can be made full screen with one click. Live video still needs a signed-in NBA League Pass account.

## 1.3.0
- The bar shows only live fourth-quarter games with under 5:00 left and a score gap under 20 points. Everything else stays off the bar, including Q4 at 5:00, other quarters, overtime, breaks, finals, and blowouts of 20 or more.
- Hovering the bar (including the idle 🏀 icon) lists every game with its score, status and top scorer stats (points, rebounds, assists) when the box score is available. Clicking the bar opens the full list of matches.
- When a game first becomes clutch, a desktop notification appears: title like `LAL 101-99 BOS · Q4 3:12`, body `Final hours for this match.` One alert per game, remembered across restarts. Set `"notify": false` in `~/.config/nba-scores/config.json` to disable it.
- Clicking the notification opens that game full screen in a Brave app window on nba.com, using the live player URL (`/game/<away>-vs-<home>-<gameId>?watchLive=true`). Live video requires a signed-in NBA League Pass account in the browser; without one you get the game page or a sign-in/paywall, not a replay or highlights.

## 1.2.2
- Bar shows compact scores only (`ORL 98-91 NYK Q4`): no game clock, tip-off times or dates. Finals show `F`.
- Full clock, status and IST start times moved to the tooltip; dropdown unchanged.

## 1.2.1
- Single left strip instance; idle 🏀 icon keeps the dropdown reachable.
