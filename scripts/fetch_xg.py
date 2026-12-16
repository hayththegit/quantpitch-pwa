import csv
import datetime
import io
import json
import math
import os
import re
import sys
import time
import urllib.error
import unicodedata
import urllib.request
try:
    from scripts.io_utils import write_json_atomic
except ImportError:  # executed directly from scripts/
    from io_utils import write_json_atomic

OUT_PATH = "public/data/matches.json"
FD_API_KEY = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()

BASE_HEADERS = {
    "User-Agent": "QuantPitchPWA/1.4 (+https://github.com/hayththegit/quantpitch-pwa)",
    "Accept": "application/json, text/plain, */*",
}

# Compétitions ciblées :
# - fd_v4 : code compétition sur api.football-data.org/v4 (si FOOTBALL_DATA_TOKEN est présent)
# - fd_csv : code division sur football-data.co.uk (pour stats observées/estimées)
# - espn_slug : slug scoreboard ESPN en complément public
LEAGUES = [
    {"name": "Premier League",     "fd_v4": "PL",  "fd_csv": "E0",  "espn_slug": "eng.1"},
    {"name": "La Liga",             "fd_v4": "PD",  "fd_csv": "SP1", "espn_slug": "esp.1"},
    {"name": "Bundesliga",          "fd_v4": "BL1", "fd_csv": "D1",  "espn_slug": "ger.1"},
    {"name": "Serie A",             "fd_v4": "SA",  "fd_csv": "I1",  "espn_slug": "ita.1"},
    {"name": "Ligue 1",             "fd_v4": "FL1", "fd_csv": "F1",  "espn_slug": "fra.1"},
    {"name": "Eredivisie",          "fd_v4": "DED", "fd_csv": "N1",  "espn_slug": "ned.1"},
    {"name": "Liga Portugal",       "fd_v4": "PPL", "fd_csv": "P1",  "espn_slug": "por.1"},
    {"name": "Jupiler Pro League",  "fd_v4": None,  "fd_csv": "B1",  "espn_slug": "bel.1"},
    {"name": "Champions League",    "fd_v4": "CL",  "fd_csv": None,  "espn_slug": "uefa.champions"},
    {"name": "Europa League",       "fd_v4": "EL",  "fd_csv": None,  "espn_slug": "uefa.europa"},
    {"name": "Championship",         "fd_v4": "ELC", "fd_csv": "E1",  "espn_slug": "eng.2"},
    {"name": "Scottish Premiership", "fd_v4": None,  "fd_csv": "SC0", "espn_slug": "sco.1"},
    {"name": "Super Lig",            "fd_v4": None,  "fd_csv": "T1",  "espn_slug": "tur.1"},
    {"name": "Brasileirao Serie A",  "fd_v4": "BSA", "fd_csv": "BRA",  "espn_slug": "bra.1"},
    {"name": "Liga Profesional",     "fd_v4": None,  "fd_csv": "ARG",  "espn_slug": "arg.1"},
    {"name": "MLS",                  "fd_v4": None,  "fd_csv": "USA",  "espn_slug": "usa.1"},
    {"name": "Eliteserien",          "fd_v4": None,  "fd_csv": "NOR",  "espn_slug": "nor.1"},
    {"name": "Allsvenskan",          "fd_v4": None,  "fd_csv": "SWE",  "espn_slug": "swe.1"},
]

try:
    from scripts.team_names import team_key as _team_key
except ImportError:  # executed directly as scripts/fetch_xg.py
    from team_names import team_key as _team_key


def norm_team(name: str) -> str:
    return _team_key(name)

def parse_iso_utc(raw_dt: str) -> str | None:
    if not raw_dt or not isinstance(raw_dt, str):
        return None
    s = raw_dt.strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        else:
            dt = dt.astimezone(datetime.timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def http_get_text(url: str, extra_headers: dict | None = None, timeout: int = 15) -> str:
    headers = dict(BASE_HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def season_codes() -> list[str]:
    now = datetime.datetime.now(datetime.timezone.utc)
    start_year = now.year if now.month >= 8 else now.year - 1
    prev_year = start_year - 1
    return [
        f"{str(start_year)[-2:]}{str(start_year + 1)[-2:]}",
        f"{str(prev_year)[-2:]}{str(prev_year + 1)[-2:]}",
    ]


def _finite_number(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None

def load_fd_csv_stats(div_code: str | None, codes: list[str]) -> tuple[dict, float | None, float | None, dict]:
    metadata = {"source": "Football-Data.co.uk", "division": div_code, "seasons": list(codes), "rows_received": 0, "matches": 0, "invalid_rows": 0, "available": False}
    if not div_code:
        return {}, None, None, metadata

    urls = [f"https://www.football-data.co.uk/mmz4281/{sc}/{div_code}.csv" for sc in codes]
    if div_code in {"BRA", "ARG", "USA", "NOR", "SWE"}:
        urls = [f"https://www.football-data.co.uk/new/{div_code}.csv"] + urls
    raw_csv = ""
    for url in urls:
        try:
            candidate = http_get_text(url, timeout=15)
            if ("HomeTeam" in candidate and "AwayTeam" in candidate) or "Home,Away," in candidate or ",Home,Away," in candidate:
                raw_csv = candidate
                metadata["url"] = url
                break
        except Exception:
            continue
    if not raw_csv:
        return {}, None, None, metadata

    teams = {}
    total_home_goals = total_away_goals = 0.0
    played_games = 0
    rows = list(csv.DictReader(io.StringIO(raw_csv)))
    metadata["rows_received"] = len(rows)
    for row in rows:
        home_raw = (row.get("HomeTeam") or row.get("Home") or "").strip()
        away_raw = (row.get("AwayTeam") or row.get("Away") or "").strip()
        hg = _finite_number(row.get("FTHG") if row.get("FTHG") not in (None, "") else row.get("HG"))
        ag = _finite_number(row.get("FTAG") if row.get("FTAG") not in (None, "") else row.get("AG"))
        if not home_raw or not away_raw or hg is None or ag is None or hg < 0 or ag < 0 or not hg.is_integer() or not ag.is_integer():
            metadata["invalid_rows"] += 1
            continue
        total_home_goals += hg
        total_away_goals += ag
        played_games += 1

        nh, na = norm_team(home_raw), norm_team(away_raw)
        h = teams.setdefault(nh, {"home_proxy": 0.0, "home_against": 0.0, "home_n": 0, "home_against_n": 0, "away_proxy": 0.0, "away_against": 0.0, "away_n": 0, "away_against_n": 0})
        a = teams.setdefault(na, {"home_proxy": 0.0, "home_against": 0.0, "home_n": 0, "home_against_n": 0, "away_proxy": 0.0, "away_against": 0.0, "away_n": 0, "away_against_n": 0})
        hs, hst = _finite_number(row.get("HS")), _finite_number(row.get("HST"))
        shots_a, sot_a = _finite_number(row.get("AS")), _finite_number(row.get("AST"))
        if hs is not None and hst is not None and 0 <= hst <= hs:
            h["home_proxy"] += 0.45 * hg + 0.14 * hst + 0.03 * hs
            h["home_n"] += 1
            if shots_a is not None and sot_a is not None and 0 <= sot_a <= shots_a:
                h["home_against"] += 0.45 * ag + 0.14 * sot_a + 0.03 * shots_a
                h["home_against_n"] += 1
        if shots_a is not None and sot_a is not None:
            a["away_proxy"] += 0.45 * ag + 0.14 * sot_a + 0.03 * shots_a
            a["away_n"] += 1
            if hs is not None and hst is not None:
                a["away_against"] += 0.45 * hg + 0.14 * hst + 0.03 * hs
                a["away_against_n"] += 1

    stats_pool = {}
    for key, value in teams.items():
        stats_pool[key] = {
            "home_shot_based_proxy": round(value["home_proxy"] / value["home_n"], 3) if value["home_n"] else None,
            "home_shot_based_proxy_against": round(value["home_against"] / value["home_against_n"], 3) if value["home_against_n"] else None,
            "home_sample_matches": value["home_n"],
            "away_shot_based_proxy": round(value["away_proxy"] / value["away_n"], 3) if value["away_n"] else None,
            "away_shot_based_proxy_against": round(value["away_against"] / value["away_against_n"], 3) if value["away_against_n"] else None,
            "away_sample_matches": value["away_n"],
            "source": "Football-Data.co.uk",
            "metric_type": "shot_based_scoring_proxy_not_xg",
        }
    lh = round(total_home_goals / played_games, 3) if played_games else None
    la = round(total_away_goals / played_games, 3) if played_games else None
    metadata.update({"matches": played_games, "available": played_games > 0, "invalid_rows": metadata["invalid_rows"], "metric_type": "observed_goals_per_match"})
    return stats_pool, lh, la, metadata

UNDERSTAT_SLUGS = {
    "Premier League": "EPL",
    "La Liga": "La_liga",
    "Bundesliga": "Bundesliga",
    "Serie A": "Serie_A",
    "Ligue 1": "Ligue_1",
}

UNDERSTAT_BASE = "https://understat.com"
# Per-league diagnostic of the last Understat collection, published in data_provenance.
UNDERSTAT_STATUS: dict[str, dict] = {}


def _understat_season(now_utc: datetime.datetime | None = None) -> int:
    now_utc = now_utc or datetime.datetime.now(datetime.timezone.utc)
    return now_utc.year if now_utc.month >= 7 else now_utc.year - 1


def _http_get_bytes(url: str, extra_headers: dict | None = None, timeout: int = 15) -> bytes:
    headers = dict(BASE_HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    if raw[:2] == b"\x1f\x8b":
        import gzip
        raw = gzip.decompress(raw)
    return raw


def _understat_teams_from_api(slug: str, season_yr: int):
    """Understat has loaded its data through AJAX endpoints since December 2025;
    league pages no longer embed teamsData. Returns teams dict, or None if the
    answer is not the expected JSON (e.g. a maintenance page)."""
    url = f"{UNDERSTAT_BASE}/getLeagueData/{slug}/{season_yr}"
    raw = _http_get_bytes(url, {
        "X-Requested-With": "XMLHttpRequest",
        "Referer": f"{UNDERSTAT_BASE}/league/{slug}/{season_yr}",
        "Accept": "application/json, text/javascript, */*; q=0.01",
    }, timeout=20)
    try:
        payload = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        return None, url
    teams = payload.get("teams") if isinstance(payload, dict) else None
    return (teams if isinstance(teams, dict) else None), url


def _understat_teams_from_legacy_page(slug: str, season_yr: int):
    url = f"{UNDERSTAT_BASE}/league/{slug}/{season_yr}"
    html = http_get_text(url, timeout=14)
    match = re.search(r"teamsData\s*=\s*JSON\.parse\('([^']+)'\)", html)
    if not match:
        return None, url
    decoded = match.group(1).encode("utf-8").decode("unicode_escape")
    return json.loads(decoded), url


def _understat_pool_from_teams(teams_data: dict, season_yr: int) -> dict:
    pool = {}
    for info in teams_data.values():
        title = info.get("title") or ""
        history = info.get("history") or []
        if not title:
            continue
        home = {"xg": 0.0, "xga": 0.0, "matches": 0}
        away = {"xg": 0.0, "xga": 0.0, "matches": 0}
        for game in history:
            venue = game.get("h_a")
            xg_value, xga_value = _finite_number(game.get("xG")), _finite_number(game.get("xGA"))
            if venue not in ("h", "a") or xg_value is None or xga_value is None or xg_value < 0 or xga_value < 0:
                continue
            bucket = home if venue == "h" else away
            bucket["xg"] += xg_value
            bucket["xga"] += xga_value
            bucket["matches"] += 1
        if not home["matches"] and not away["matches"]:
            continue
        pool[norm_team(title)] = {
            "home_xg": round(home["xg"] / home["matches"], 3) if home["matches"] else None,
            "home_xga": round(home["xga"] / home["matches"], 3) if home["matches"] else None,
            "home_matches": home["matches"],
            "away_xg": round(away["xg"] / away["matches"], 3) if away["matches"] else None,
            "away_xga": round(away["xga"] / away["matches"], 3) if away["matches"] else None,
            "away_matches": away["matches"],
            "source": "Understat",
            "metric_type": "observed_xg_per_match",
            "season": season_yr,
        }
    return pool


def fetch_understat_pool(league_name: str) -> dict:
    slug = UNDERSTAT_SLUGS.get(league_name)
    if not slug:
        return {}
    season_yr = _understat_season()
    status = {"season": season_yr, "status": "payload_not_found", "method": None, "teams": 0}
    UNDERSTAT_STATUS[league_name] = status
    errors = []
    for method, loader in (("ajax_getLeagueData", _understat_teams_from_api), ("legacy_html", _understat_teams_from_legacy_page)):
        try:
            teams_data, url = loader(slug, season_yr)
        except Exception as exc:
            errors.append(f"{method}:{type(exc).__name__}")
            continue
        if not teams_data:
            continue
        pool = _understat_pool_from_teams(teams_data, season_yr)
        status.update({"status": "available" if pool else "no_valid_team_history", "method": method, "url": url, "teams": len(pool)})
        if pool:
            print(f"[UNDERSTAT] {league_name}: {len(pool)} equipes avec historiques xG observés ({method})")
        return pool
    if errors:
        status["errors"] = errors
        if len(errors) == 2:
            status["status"] = "error"
    print(f"[WARN] Understat {league_name} indisponible: {status['status']} {errors}")
    return {}

def _find_in_pool(team_name: str, pool: dict):
    key = norm_team(team_name)
    entry = pool.get(key)
    if entry is not None or len(key) < 5:
        return entry
    matches = [value for candidate, value in pool.items() if len(candidate) >= 5 and (key in candidate or candidate in key)]
    return matches[0] if len(matches) == 1 else None

def lookup_team_stats(team_name: str, pool: dict, us_pool: dict = None) -> dict:
    return {
        "observed_xg": _find_in_pool(team_name, us_pool or {}),
        "estimated_metrics": _find_in_pool(team_name, pool or {}),
    }


def _fixture_metrics(home: str, away: str, pool: dict, us_pool: dict, league_home: float | None, league_away: float | None, league_meta: dict, fixture_source: str, fixture_id: str) -> dict:
    home_stats = lookup_team_stats(home, pool, us_pool)
    away_stats = lookup_team_stats(away, pool, us_pool)
    home_observed, away_observed = home_stats["observed_xg"], away_stats["observed_xg"]
    home_available = bool(home_observed and home_observed.get("home_xg") is not None and home_observed.get("home_xga") is not None)
    away_available = bool(away_observed and away_observed.get("away_xg") is not None and away_observed.get("away_xga") is not None)
    flags = []
    if not home_available:
        flags.append("home_observed_xg_missing")
    elif home_observed.get("home_matches", 0) < 5:
        flags.append("home_observed_xg_low_sample")
    if not away_available:
        flags.append("away_observed_xg_missing")
    elif away_observed.get("away_matches", 0) < 5:
        flags.append("away_observed_xg_low_sample")
    if league_home is None:
        flags.append("league_home_baseline_missing")
    if league_away is None:
        flags.append("league_away_baseline_missing")
    if league_meta.get("invalid_rows", 0):
        flags.append("league_baseline_source_partial")
    home_estimated, away_estimated = home_stats["estimated_metrics"] or {}, away_stats["estimated_metrics"] or {}
    return {
        "home_xg": home_observed.get("home_xg") if home_observed else None,
        "home_xga": home_observed.get("home_xga") if home_observed else None,
        "away_xg": away_observed.get("away_xg") if away_observed else None,
        "away_xga": away_observed.get("away_xga") if away_observed else None,
        "league_home": league_home,
        "league_away": league_away,
        "stats_mode": "observed_understat" if home_available and away_available else ("partial_observed_understat" if home_available or away_available else "missing"),
        "estimated_metrics": {
            "home_shot_based_scoring_proxy": home_estimated.get("home_shot_based_proxy"),
            "home_sample_matches": home_estimated.get("home_sample_matches"),
            "away_shot_based_scoring_proxy": away_estimated.get("away_shot_based_proxy"),
            "away_sample_matches": away_estimated.get("away_sample_matches"),
            "metric_type": "shot_based_scoring_proxy_not_xg",
            "source": "Football-Data.co.uk" if any(value is not None for value in (home_estimated.get("home_shot_based_proxy"), away_estimated.get("away_shot_based_proxy"))) else None,
        },
        "data_provenance": {
            "fixture": {"source": fixture_source, "source_id": fixture_id},
            "team_metrics": {
                "metric": "observed_xg_per_match",
                "home": {"source": home_observed.get("source") if home_available else None, "season": home_observed.get("season") if home_available else None, "sample_matches": home_observed.get("home_matches", 0) if home_available else 0},
                "away": {"source": away_observed.get("source") if away_available else None, "season": away_observed.get("season") if away_available else None, "sample_matches": away_observed.get("away_matches", 0) if away_available else 0},
            },
            "league_baseline": {
                "metric": "observed_goals_per_match",
                "source": league_meta.get("source") if league_meta.get("available") else None,
                "sample_matches": league_meta.get("matches", 0),
                "invalid_rows": league_meta.get("invalid_rows", 0),
                "division": league_meta.get("division"),
                "seasons": league_meta.get("seasons", []),
                "url": league_meta.get("url"),
            },
        },
        "quality_flags": flags,
    }

def fetch_fd_v4_fixtures(comp_code: str, league_name: str, pool: dict, lh: float | None, la: float | None, us_pool: dict = None, league_meta: dict = None) -> list[dict]:
    if not FD_API_KEY or not comp_code:
        return []
    url = f"https://api.football-data.org/v4/competitions/{comp_code}/matches?status=SCHEDULED,TIMED"
    payload = json.loads(http_get_text(url, extra_headers={"X-Auth-Token": FD_API_KEY}, timeout=15))
    out = []
    for match in payload.get("matches") or []:
        home = ((match.get("homeTeam") or {}).get("name") or (match.get("homeTeam") or {}).get("shortName") or "").strip()
        away = ((match.get("awayTeam") or {}).get("name") or (match.get("awayTeam") or {}).get("shortName") or "").strip()
        kickoff_utc = parse_iso_utc(match.get("utcDate") or "")
        if not home or not away or not kickoff_utc:
            continue
        fixture_id = str(match.get("id") or f"{norm_team(home)}-{norm_team(away)}-{kickoff_utc[:10]}")
        fixture = {"id": f"fd4-{fixture_id}", "league": league_name, "kickoff_utc": kickoff_utc,
                   "kickoff": kickoff_utc.replace("T", " ")[:-4], "status": match.get("status") or "SCHEDULED",
                   "home": home, "away": away, "fixture_source": "football-data.org v4"}
        fixture.update(_fixture_metrics(home, away, pool, us_pool or {}, lh, la, league_meta or {}, "football-data.org v4", fixture_id))
        out.append(fixture)
    return out

def fetch_espn_fixtures(slug: str, league_name: str, pool: dict, lh: float | None, la: float | None, us_pool: dict = None, league_meta: dict = None) -> list[dict]:
    if not slug:
        return []
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
    payload = json.loads(http_get_text(url, timeout=15))
    out = []
    for event in payload.get("events") or []:
        status_name = (((event.get("status") or {}).get("type") or {}).get("name") or "").upper()
        if status_name in ("STATUS_FINAL", "STATUS_FULL_TIME", "STATUS_CANCELED", "STATUS_POSTPONED"):
            continue
        kickoff_utc = parse_iso_utc(event.get("date") or "")
        competitions = event.get("competitions") or []
        if not competitions or not kickoff_utc:
            continue
        home = away = ""
        for competitor in (competitions[0] or {}).get("competitors") or []:
            side = (competitor.get("homeAway") or "").lower()
            team = competitor.get("team") or {}
            display_name = (team.get("displayName") or team.get("shortDisplayName") or "").strip()
            if side == "home":
                home = display_name
            elif side == "away":
                away = display_name
        if not home or not away:
            continue
        fixture_id = str(event.get("id") or f"{norm_team(home)}-{norm_team(away)}-{kickoff_utc[:10]}")
        fixture = {"id": f"espn-{fixture_id}", "league": league_name, "kickoff_utc": kickoff_utc,
                   "kickoff": kickoff_utc.replace("T", " ")[:-4], "status": status_name or "SCHEDULED",
                   "home": home, "away": away, "fixture_source": "ESPN Scoreboard"}
        fixture.update(_fixture_metrics(home, away, pool, us_pool or {}, lh, la, league_meta or {}, "ESPN Scoreboard", fixture_id))
        out.append(fixture)
    return out

def dedupe_key(match: dict) -> tuple:
    # Clé basée sur la date UTC (YYYY-MM-DD) et les deux équipes normalisées
    day_utc = (match.get("kickoff_utc") or "")[:10]
    return (day_utc, norm_team(match.get("home", "")), norm_team(match.get("away", "")))


def main() -> None:
    codes = season_codes()
    league_stats: dict[str, tuple[dict, float | None, float | None, dict, dict]] = {}

    for lg in LEAGUES:
        try:
            pool, lh, la, csv_meta = load_fd_csv_stats(lg["fd_csv"], codes)
            us_pool = fetch_understat_pool(lg['name'])
            league_stats[lg["name"]] = (pool, lh, la, us_pool, csv_meta)
            if lg["fd_csv"]:
                print(f"[CSV] {lg['name']} ({lg['fd_csv']}): {len(pool)} equipes | baseline={csv_meta['matches']} matchs")
            time.sleep(0.15)
        except Exception as exc:
            league_stats[lg["name"]] = ({}, None, None, {}, {"source": "Football-Data.co.uk", "division": lg.get("fd_csv"), "matches": 0, "available": False, "seasons": codes})
            print(f"[WARN] CSV {lg['name']}: {exc}")

    seen_keys: set[tuple] = set()
    all_matches: list[dict] = []
    per_league_counts: dict[str, int] = {lg["name"]: 0 for lg in LEAGUES}
    sources_used: set[str] = set()

    for lg in LEAGUES:
        name = lg["name"]
        pool, lh, la, us_pool, csv_meta = league_stats.get(name, ({}, None, None, {}, {"source": "Football-Data.co.uk", "division": lg.get("fd_csv"), "matches": 0, "available": False, "seasons": codes}))
        # Never mix team statistics across competitions: identical club names can refer to different contexts.
        merged_pool = dict(pool)

        league_added = 0

        if FD_API_KEY and lg["fd_v4"]:
            try:
                fd_fx = fetch_fd_v4_fixtures(lg["fd_v4"], name, merged_pool, lh, la, us_pool, csv_meta)
                for m in fd_fx:
                    k = dedupe_key(m)
                    if k not in seen_keys:
                        seen_keys.add(k)
                        all_matches.append(m)
                        league_added += 1
                        sources_used.add("football-data.org v4")
                print(f"[FD-V4] {name}: {len(fd_fx)} recues, {league_added} ajoutes")
                time.sleep(1.2)  # Respecte le rythme de l'API gratuite football-data.org
            except urllib.error.HTTPError as exc:
                print(f"[WARN] FD-V4 {name}: HTTP {exc.code}")
            except Exception as exc:
                print(f"[WARN] FD-V4 {name}: {exc}")

        if lg["espn_slug"]:
            try:
                espn_fx = fetch_espn_fixtures(lg["espn_slug"], name, merged_pool, lh, la, us_pool, csv_meta)
                espn_added = 0
                for m in espn_fx:
                    k = dedupe_key(m)
                    if k not in seen_keys:
                        seen_keys.add(k)
                        all_matches.append(m)
                        espn_added += 1
                        league_added += 1
                        sources_used.add("ESPN Scoreboard")
                print(f"[ESPN] {name}: {len(espn_fx)} recues, +{espn_added} uniques")
                time.sleep(0.25)
            except Exception as exc:
                print(f"[WARN] ESPN {name}: {exc}")

        per_league_counts[name] = league_added

    if not all_matches:
        print("[ERR] Aucune rencontre valide recuperee. public/data/matches.json est conserve intact.")
        sys.exit(1)

    all_matches.sort(key=lambda item: (item["kickoff_utc"], item["league"], item["home"]))

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    output_payload = {
        "schema_version": 2,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": " + ".join(sorted(sources_used)),
        "data_provenance": {
            "fixture_sources": sorted(sources_used),
            "team_metrics_source": "Understat when available; otherwise missing",
            "league_baseline_source": "Football-Data.co.uk observed match goals when available",
            "estimated_metric_definition": "Shot-based scoring proxy is not xG and is never substituted for observed xG.",
            "understat_status": dict(sorted(UNDERSTAT_STATUS.items())),
        },
        "stats_disclaimer": "xG/xGA are historical Understat observations only. Missing values remain null. League baselines are observed goals per match; shot-based proxies are separate estimates, not xG.",
        "competitions_summary": per_league_counts,
        "matches": all_matches,
    }

    try:
        from match_details import load_history_with_metadata, build_details, fetch_club_elo, compute_csv_elo
    except ImportError:
        from scripts.match_details import load_history_with_metadata, build_details, fetch_club_elo, compute_csv_elo

    div_codes = {
        "Premier League": "E0", "La Liga": "SP1", "Bundesliga": "D1",
        "Serie A": "I1", "Ligue 1": "F1", "Eredivisie": "N1",
        "Liga Portugal": "P1", "Jupiler Pro League": "B1",
        "Championship": "E1", "Scottish Premiership": "SC0", "Super Lig": "T1",
    }
    history_seasons = season_codes()
    oldest_start = int(history_seasons[-1][:2]) - 1
    oldest_end = int(history_seasons[-1][2:]) - 1
    history_seasons.append(f"{oldest_start:02d}{oldest_end:02d}")
    hist_cache = {lg: load_history_with_metadata(code, history_seasons) for lg, code in div_codes.items()}

    new_div_codes = {
        "Brasileirao Serie A": "BRA",
        "Liga Profesional": "ARG",
        "MLS": "USA",
        "Eliteserien": "NOR",
        "Allsvenskan": "SWE",
    }
    import csv as _csv, io as _io, datetime as _dt
    history_cutoff = _dt.date(2024, 1, 1)
    from match_details import norm as _norm, parse_dt as _parse_dt

    for lg, code in new_div_codes.items():
        url = f"https://www.football-data.co.uk/new/{code}.csv"
        history_meta = {"source": "Football-Data.co.uk", "division": code, "urls_attempted": [url], "urls_succeeded": [], "rows_received": 0, "valid_matches": 0, "invalid_dates": 0, "invalid_scores": 0, "status": "unavailable"}
        try:
            txt = http_get_text(url, timeout=15)
            if not txt or not txt.strip():
                hist_cache[lg] = ([], {}, history_meta)
                print(f"[WARN] /new/{code}.csv ({lg}): contenu vide")
                continue
            history_meta["urls_succeeded"].append(url)
            reader = _csv.DictReader(_io.StringIO(txt))
            source_rows = list(reader)
            history_meta["rows_received"] = len(source_rows)
            cols = set(reader.fieldnames or [])
            has_home = "Home" in cols or "HomeTeam" in cols
            has_away = "Away" in cols or "AwayTeam" in cols
            has_hg = "HG" in cols or "FTHG" in cols
            has_ag = "AG" in cols or "FTAG" in cols
            if not (has_home and has_away and has_hg and has_ag):
                history_meta["status"] = "schema_mismatch"
                hist_cache[lg] = ([], {}, history_meta)
                print(f"[WARN] /new/{code}.csv ({lg}): colonnes attendues absentes ({sorted(cols)[:8]})")
                continue

            goals = {}
            for r in source_rows:
                h = (r.get("Home") or r.get("HomeTeam") or "").strip()
                a = (r.get("Away") or r.get("AwayTeam") or "").strip()
                hg = r.get("HG") if r.get("HG") not in (None, "") else r.get("FTHG")
                ag = r.get("AG") if r.get("AG") not in (None, "") else r.get("FTAG")
                if not h or not a or hg in (None, "") or ag in (None, ""):
                    history_meta["invalid_scores"] += 1
                    continue
                try:
                    home_value, away_value = float(hg), float(ag)
                    if not math.isfinite(home_value) or not math.isfinite(away_value):
                        history_meta["invalid_scores"] += 1
                        continue
                    if home_value < 0 or away_value < 0 or not home_value.is_integer() or not away_value.is_integer():
                        history_meta["invalid_scores"] += 1
                        continue
                    ih, ia = int(home_value), int(away_value)
                except (TypeError, ValueError):
                    history_meta["invalid_scores"] += 1
                    continue
                d_raw = r.get("Date") or r.get("date") or ""
                dt_parsed = _parse_dt(d_raw)
                if dt_parsed is None:
                    history_meta["invalid_dates"] += 1
                    continue
                if dt_parsed < history_cutoff:
                    continue
                nh, na = _norm(h), _norm(a)
                for k, s, c in ((nh, ih, ia), (na, ia, ih)):
                    g = goals.setdefault(k, {"played": 0, "scored": 0, "conceded": 0})
                    g["played"] += 1; g["scored"] += s; g["conceded"] += c
                rec = {
                    "d": dt_parsed,
                    "h": h, "a": a, "nh": nh, "na": na,
                    "score": f"{ih}-{ia}", "ih": ih, "ia": ia,
                }
                rec["date"] = rec["d"].isoformat()
                goals.setdefault("_records", []).append(rec)

            recs = sorted(goals.pop("_records", []), key=lambda x: x["d"], reverse=True)
            history_meta["valid_matches"] = len(recs)
            history_meta["status"] = "available" if recs else "no_valid_matches"
            hist_cache[lg] = (recs, goals, history_meta)
            if not recs:
                print(f"[WARN] /new/{code}.csv ({lg}): aucune ligne valide exploitable")
        except Exception as exc:
            history_meta["status"] = "unavailable"
            history_meta.setdefault("errors", []).append(type(exc).__name__)
            hist_cache[lg] = ([], {}, history_meta)
            print(f"[WARN] /new/{code}.csv ({lg}) indisponible: {exc}")
    _elo_map, _csv_elo = fetch_club_elo(), {}
    q_counts = {"full": 0, "partial": 0, "missing": 0}
    for m in all_matches:
        recs, goals, history_meta = hist_cache.get(
            m.get("league"),
            ([], {}, {"source": "Football-Data.co.uk", "status": "not_loaded", "valid_matches": 0, "invalid_dates": 0}),
        )
        lg = m.get("league")
        elo_src = _elo_map if _elo_map else _csv_elo.setdefault(lg, compute_csv_elo(recs))
        try:
            det = build_details(
                m.get("home", ""),
                m.get("away", ""),
                recs,
                goals,
                elo_src
            )
            m["details"] = det
            m.setdefault("data_provenance", {})["history"] = history_meta
            if not recs:
                m.setdefault("quality_flags", []).append("history_matches_missing")
            if history_meta.get("invalid_dates", 0):
                m.setdefault("quality_flags", []).append("history_invalid_dates_present")
            if history_meta.get("invalid_scores", 0):
                m.setdefault("quality_flags", []).append("history_invalid_scores_present")
            if history_meta.get("errors"):
                m.setdefault("quality_flags", []).append("history_source_partial")
            if history_meta.get("schema_mismatches") or history_meta.get("status") == "schema_mismatch":
                m.setdefault("quality_flags", []).append("history_schema_mismatch")
            h_cnt = len((det or {}).get("home_recent") or [])
            a_cnt = len((det or {}).get("away_recent") or [])
            if h_cnt >= 5 and a_cnt >= 5:
                q = "full"
            elif h_cnt > 0 or a_cnt > 0:
                q = "partial"
            else:
                q = "missing"
            m["history_quality"] = q
            if h_cnt == 0:
                m.setdefault("quality_flags", []).append("home_history_missing")
            elif h_cnt < 5:
                m.setdefault("quality_flags", []).append("home_history_low_sample")
            if a_cnt == 0:
                m.setdefault("quality_flags", []).append("away_history_missing")
            elif a_cnt < 5:
                m.setdefault("quality_flags", []).append("away_history_low_sample")
            m["quality_flags"] = sorted(set(m.get("quality_flags") or []))
            # Preserve the existing frontend contract: full/partial/missing describes historical form coverage.
            m["data_quality"] = q
            m["overall_quality"] = "complete" if not m["quality_flags"] else "partial_or_missing"
            q_counts[q] += 1
        except Exception as exc:
            m["details"] = {}
            m.setdefault("data_provenance", {})["history"] = history_meta
            m["history_quality"] = "missing"
            m["data_quality"] = "missing"
            m["overall_quality"] = "partial_or_missing"
            m.setdefault("quality_flags", []).append("history_enrichment_failed")
            m["quality_flags"] = sorted(set(m["quality_flags"]))
            q_counts["missing"] += 1
            print(f"[WARN] build_details fail sur {m.get('id')} ({m.get('home')} vs {m.get('away')}): {exc}")
    print(f"[QUALITY] full={q_counts['full']} | partial={q_counts['partial']} | missing={q_counts['missing']}")
    write_json_atomic(OUT_PATH, output_payload)

    print(f"[DONE] {len(all_matches)} matchs valides ecrits dans {OUT_PATH}.")


if __name__ == "__main__":
    main()
