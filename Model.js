// Pure helpers that turn the fetcher cache into bar text.
function parse(text) {
  try { var d = JSON.parse(text); return d && d.games ? d : null } catch (e) { return null }
}
function line(g) {
  return stripLine(g)
}
function barText(d, idx) {
  if (!d) return "NBA"
  var live = d.games.filter(clutch)
  if (live.length) return line(live[idx % live.length])
  // Upcoming tip-off times live in the tooltip/dropdown only, to keep the bar narrow.
  return ""
}
// 22 Nov 2026 (Deep): the bar shows ONLY live Q4 games with under 5:00 left and a score
// gap under 20 points. Other quarters, OT, breaks, finals, Q4 with 5:00 or more, and
// blowouts of 20+ points stay off the bar (still in the tooltip and the dropdown).
function clutch(g) {
  if (!g || g.status !== 2) return false
  var m = String(g.statusText || "").match(/^Q4\s+(\d+):(\d+)/)
  if (!m) return false
  var secs = parseInt(m[1], 10) * 60 + parseInt(m[2], 10)
  if (!(secs > 0 && secs < 300)) return false
  var away = Number(g.awayScore), home = Number(g.homeScore)
  if (!isFinite(away) || !isFinite(home)) return false
  return Math.abs(away - home) < 20
}
// Games for the left "strip" instance: only clutch games (see clutch()). nowSecs/finalSecs kept for compatibility.
function stripGames(d, nowSecs, finalSecs) {
  if (!d || !d.games) return []
  return d.games.filter(clutch)
}
// Tiny period tag for the bar: "Q3", "OT", "HT", "F". Never the clock, tip-off time or date.
function period(g) {
  if (g.status === 3) return "F"
  var t = String(g.statusText || "")
  if (/half/i.test(t)) return "HT"
  var m = t.match(/\b(Q[1-4]|\d?OT\d?)\b/i)
  return m ? m[1].toUpperCase() : ""
}
function stripLine(g) {
  var p = period(g)
  return g.away + " " + g.awayScore + "-" + g.homeScore + " " + g.home + (p ? " " + p : "")
}
// Top scorer pts/reb/ast for one side, when leaders are present.
function topScorer(arr) {
  var p = (arr || [])[0]
  if (!p) return ""
  return p.name + " " + p.pts + "p/" + p.reb + "r/" + p.ast + "a"
}
function tooltipStats(g) {
  if (!g || !g.leaders) return ""
  var a = topScorer(g.leaders.awayTeam), h = topScorer(g.leaders.homeTeam)
  var parts = []
  if (a) parts.push(g.away + " " + a)
  if (h) parts.push(g.home + " " + h)
  return parts.join("  ")
}
// Full details (clock, status, scores and key stats) for every game, in the tooltip only.
function tooltipText(d) {
  if (!d || !d.games) return "NBA scores: waiting for nba-scores.service"
  var rows = d.games.map(function (g) {
    var head = g.status === 1
      ? g.away + " @ " + g.home + "  " + (g.statusText || g.start || "")
      : g.away + " " + g.awayScore + "-" + g.homeScore + " " + g.home + "  " + g.statusText
    var stats = tooltipStats(g)
    return stats ? head + "\n  " + stats : head
  })
  return "NBA scores · updated " + (d.updated || "") + (rows.length ? "\n" + rows.join("\n") : "\nNo games today")
}
// All games at once when they fit (<= perPage), otherwise rotate pages of perPage.
function stripText(games, idx, perPage) {
  if (!games.length) return ""
  var pages = Math.ceil(games.length / perPage)
  var p = idx % pages
  return games.slice(p * perPage, p * perPage + perPage).map(stripLine).join(" · ")
}
function leaderText(g) {
  if (!g.leaders) return ""
  function f(arr) { return (arr || []).map(function (p) { return p.name + " " + p.pts + "p " + p.reb + "r " + p.ast + "a" }).join(" · ") }
  return g.away + ": " + f(g.leaders.awayTeam) + "\n" + g.home + ": " + f(g.leaders.homeTeam)
}

// Live/gamecast page for a match. watchLive=true opens the live player when the
// game is in progress (NBA League Pass sign-in required for video).
function gameWatchUrl(g) {
  if (!g) return ""
  if (!g.gameId) return g.url || ""
  var away = String(g.away || "away").toLowerCase()
  var home = String(g.home || "home").toLowerCase()
  return "https://www.nba.com/game/" + away + "-vs-" + home + "-" + g.gameId + "?watchLive=true"
}
