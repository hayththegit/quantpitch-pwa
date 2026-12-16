import datetime
import json
import math
import os
import re
import urllib.request
try:
    from scripts.io_utils import write_json_atomic
except ImportError:  # executed directly from scripts/
    from io_utils import write_json_atomic

try:
    from match_details import compute_csv_elo, fetch_club_elo, load_history, lookup_elo, norm
except ImportError:
    from scripts.match_details import compute_csv_elo, fetch_club_elo, load_history, lookup_elo, norm

MATCHES_PATH = "public/data/matches.json"
OUT_PATH = "public/data/teams_intel.json"

ESPN_LEAGUES = {
    "Premier League": "eng.1",
    "La Liga": "esp.1",
    "Bundesliga": "ger.1",
    "Serie A": "ita.1",
    "Ligue 1": "fra.1",
    "Eredivisie": "ned.1",
    "Liga Portugal": "por.1",
    "Jupiler Pro League": "bel.1",
    "Championship": "eng.2",
    "Scottish Premiership": "sco.1",
    "Super Lig": "tur.1",
    "Brasileirao Serie A": "bra.1",
    "Liga Profesional": "arg.1",
    "MLS": "usa.1",
    "Eliteserien": "nor.1",
    "Allsvenskan": "swe.1",
    "Champions League": "uefa.champions",
    "Europa League": "uefa.europa",
}

ELO_DIVISIONS = {
    "Premier League": "E0", "La Liga": "SP1", "Bundesliga": "D1",
    "Serie A": "I1", "Ligue 1": "F1", "Eredivisie": "N1",
    "Liga Portugal": "P1", "Jupiler Pro League": "B1", "Championship": "E1",
    "Scottish Premiership": "SC0", "Super Lig": "T1",
    "Brasileirao Serie A": "BRA", "Liga Profesional": "ARG", "MLS": "USA",
    "Eliteserien": "NOR", "Allsvenskan": "SWE",
}
# League feeds and match feeds often use different display labels for the same club.
# Strip only standalone association abbreviations at the beginning/end of a name.
TEAM_LABEL_TOKENS = ("AFC", "FBC", "SSC", "ACF", "CFC", "FC", "CF", "SC", "AC", "AS", "RC", "CD", "UD", "CA", "EC", "CR", "SE")
_TEAM_PREFIX_RE = re.compile(r"^(?:" + "|".join(TEAM_LABEL_TOKENS) + r")\.?\s+", re.IGNORECASE)
_TEAM_SUFFIX_RE = re.compile(r"\s+(?:" + "|".join(TEAM_LABEL_TOKENS) + r")\.?$", re.IGNORECASE)


def club_key(league, team):
    label = str(team or "").strip()
    while label:
        normalized = _TEAM_PREFIX_RE.sub("", label, count=1)
        normalized = _TEAM_SUFFIX_RE.sub("", normalized, count=1)
        if normalized == label:
            break
        label = normalized.strip()
    return norm(league), norm(label)





def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_league_leaders(code):
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/statistics"
    scorers, assists = [], []
    try:
        data = fetch_json(url)
        for cat in (data.get("stats") or data.get("leaders") or []):
            name = (cat.get("name") or cat.get("displayName") or "").lower()
            entries = []
            for item in (cat.get("leaders") or [])[:8]:
                ath = item.get("athlete") or {}
                tm = item.get("team") or ath.get("team") or {}
                entries.append({
                    "player": ath.get("displayName") or ath.get("shortName") or "N/D",
                    "team": tm.get("displayName") or tm.get("shortDisplayName") or "",
                    "value": item.get("displayValue") if item.get("displayValue") is not None else (str(item.get("value")) if item.get("value") is not None else None),
                })
            if "goal" in name or "scor" in name:
                scorers = entries
            elif "assist" in name:
                assists = entries
    except Exception:
        pass
    return scorers, assists


def fetch_league_standings(code):
    url = f"https://site.api.espn.com/apis/v2/sports/soccer/{code}/standings"
    rows = []
    seen = set()
    try:
        data = fetch_json(url)
        children = data.get("children") or [data]
        for child in children:
            entries = ((child.get("standings") or {}).get("entries")) or []
            for entry in entries:
                team_obj = entry.get("team") or {}
                team = (team_obj.get("displayName") or team_obj.get("name") or "").strip()
                if not team:
                    continue
                key = norm(team)
                if key in seen:
                    continue
                seen.add(key)
                stats = {item.get("name"): item.get("value") for item in (entry.get("stats") or [])}
                def optional_int(value):
                    try:
                        number = float(value)
                        return int(number) if number.is_integer() else None
                    except (TypeError, ValueError):
                        return None
                rows.append({
                    "rank": optional_int(stats.get("rank")),
                    "team": team,
                    "played": optional_int(stats.get("gamesPlayed")),
                    "points": optional_int(stats.get("points")),
                    "gd": optional_int(stats.get("pointDifferential")),
                    "source": "ESPN",
                })
    except Exception as exc:
        print(f"[WARN] ESPN standings {code} unavailable: {exc}")
    return sorted(rows, key=lambda row: (row["rank"] is None, row["rank"] or 0, row["team"].casefold()))

def _optional_int(value):
    try:
        number = float(value)
        return int(number) if number.is_integer() and number >= 0 else None
    except (TypeError, ValueError):
        return None


def _optional_float(value):
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError):
        return None


def build_clubs_from_matches(matches):
    clubs = {}
    for match in matches:
        league = match.get("league", "")
        details = match.get("details") or {}
        intel = details.get("intel") or {}
        for side in ("home", "away"):
            name = (match.get(side) or "").strip()
            if not name:
                continue
            key = club_key(league, name)
            goals = details.get(f"{side}_goals") or {}
            trends = details.get(f"{side}_trends") or {}
            split = details.get(f"{side}_split") or {}
            recent = details.get(f"{side}_recent") or []
            played = _optional_int(goals.get("played", goals.get("m"))) or 0
            gf_total = _optional_float(goals.get("scored", goals.get("gf")))
            ga_total = _optional_float(goals.get("conceded", goals.get("ga")))
            trend_count = _optional_int(trends.get("n")) or 0
            candidate = {
                "team": name,
                "league": league,
                "elo": intel.get(f"{side}_elo"),
                "adj_ppm": intel.get(f"{side}_adj_ppm"),
                "form": details.get(f"{side}_form") or [],
                "played": played,
                "has_history": played > 0,
                "gf_pg": round(gf_total / played, 2) if played > 0 and gf_total is not None else None,
                "ga_pg": round(ga_total / played, 2) if played > 0 and ga_total is not None else None,
                "over25_pct": round(100 * trends.get("over25", 0) / trend_count) if trend_count else None,
                "btts_pct": round(100 * trends.get("btts", 0) / trend_count) if trend_count else None,
                "split_goals": split.get("goals") or {},
                "recent": recent[:5],
            }
            current = clubs.get(key)
            if current is None or played >= int(current.get("played", 0) or 0):
                clubs[key] = candidate
    return clubs

def current_elo_seasons():
    now = datetime.datetime.now(datetime.timezone.utc)
    start_year = now.year if now.month >= 8 else now.year - 1
    return [f"{str(year)[-2:]}{str(year + 1)[-2:]}" for year in (start_year, start_year - 1, start_year - 2)]


def load_csv_elo_maps(leagues_data, matches, club_elo):
    missing_leagues = set()
    for league, data in leagues_data.items():
        for row in data.get("standings", []):
            if lookup_elo(row.get("team", ""), club_elo, None) is None:
                missing_leagues.add(league)
    for match in matches:
        league = match.get("league", "")
        for side in ("home", "away"):
            if lookup_elo(match.get(side, ""), club_elo, None) is None and league in ELO_DIVISIONS:
                missing_leagues.add(league)

    csv_elo_maps = {}
    seasons = current_elo_seasons()
    for league in sorted(missing_leagues):
        division = ELO_DIVISIONS.get(league)
        if not division:
            continue
        try:
            records, _ = load_history(division, seasons)
            csv_elo_maps[league] = compute_csv_elo(records)
        except Exception as exc:
            csv_elo_maps[league] = {}
            print(f"[WARN] Elo CSV indisponible pour {league}: {exc}")
    return csv_elo_maps


def resolve_club_elo(team, league, club_elo, csv_elo_maps):
    rating = lookup_elo(team, club_elo, None)
    if rating is not None:
        return round(float(rating), 1), "clubelo"
    rating = lookup_elo(team, csv_elo_maps.get(league, {}), None)
    if rating is not None:
        return round(float(rating), 1), "csv_history_estimate"
    return None, "missing"

def build_club_index(matches, leagues_data, club_elo, csv_elo_maps):
    clubs = build_clubs_from_matches(matches)
    for league, data in leagues_data.items():
        for row in data.get("standings", []):
            team = (row.get("team") or "").strip()
            if not team:
                continue
            key = club_key(league, team)
            club = clubs.setdefault(key, {
                "team": team, "league": league, "elo": None, "adj_ppm": None, "form": [],
                "played": 0, "has_history": False, "gf_pg": None, "ga_pg": None,
                "over25_pct": None, "btts_pct": None, "split_goals": {}, "recent": [],
            })
            club.update({
                "team": team, "league": league, "rank": row.get("rank"),
                "table_played": row.get("played"), "points": row.get("points"), "gd": row.get("gd"),
            })

    result = []
    for club in clubs.values():
        club["elo"], club["elo_source"] = resolve_club_elo(club["team"], club["league"], club_elo, csv_elo_maps)
        club["has_history"] = bool(club.get("played", 0))
        flags = []
        if not club["has_history"]:
            flags.append("match_history_missing")
        if club["elo"] is None:
            flags.append("elo_missing")
        club["quality_flags"] = flags
        club["data_provenance"] = {
            "elo": {
                "source": club["elo_source"],
                "metric": "club_elo_rating",
                "initial_rating_prior": 1650 if club["elo_source"] == "csv_history_estimate" else None,
            }
        }
        result.append(club)
    return sorted(result, key=lambda club: (club.get("elo") is None, -(club.get("elo") or 0), club["league"].casefold(), club["team"].casefold()))

def main():
    matches = []
    if os.path.exists(MATCHES_PATH):
        with open(MATCHES_PATH, encoding="utf-8") as f:
            matches = json.load(f).get("matches", [])

    leagues_data = {}
    for lg, code in ESPN_LEAGUES.items():
        scorers, assists = fetch_league_leaders(code)
        standings = fetch_league_standings(code)
        leagues_data[lg] = {
            "standings": standings,
            "top_scorers": scorers,
            "top_assists": assists,
            "data_provenance": {
                "standings": {"source": "ESPN", "available": bool(standings)},
                "leaders": {"source": "ESPN", "available": bool(scorers or assists)},
            },
        }
        print(f"[INTEL] {lg}: {len(standings)} clubs | {len(scorers)} buteurs | {len(assists)} passeurs")

    club_elo = fetch_club_elo()
    csv_elo_maps = load_csv_elo_maps(leagues_data, matches, club_elo)
    clubs = build_club_index(matches, leagues_data, club_elo, csv_elo_maps)
    payload = {
        "schema_version": 2,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data_provenance": {
            "standings_and_leaders": "ESPN public feeds",
            "elo_primary": "ClubElo",
            "elo_fallback": "Estimated from Football-Data.co.uk historical results; Elo initialization prior 1650",
            "missing_values": "Null when no supported source or sufficient sample is available",
        },
        "quality_summary": {
            "clubs_total": len(clubs),
            "clubs_with_elo": sum(1 for club in clubs if club.get("elo") is not None),
            "clubs_without_elo": sum(1 for club in clubs if club.get("elo") is None),
            "elo_sources": {
                "clubelo": sum(1 for club in clubs if club.get("elo_source") == "clubelo"),
                "csv_history_estimate": sum(1 for club in clubs if club.get("elo_source") == "csv_history_estimate"),
                "missing": sum(1 for club in clubs if club.get("elo_source") == "missing"),
            },
            "leagues_with_standings": sum(1 for league in leagues_data.values() if league["standings"]),
        },
        "clubs": clubs,
        "leagues": leagues_data,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    write_json_atomic(OUT_PATH, payload)
    print(f"[DONE] {len(clubs)} profils clubs ecrits dans {OUT_PATH}")


if __name__ == "__main__":
    main()
