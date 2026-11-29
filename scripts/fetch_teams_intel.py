import datetime
import json
import os
import re
import urllib.request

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
BASE_ELO = 1650.0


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
                    "value": item.get("displayValue") or str(item.get("value", 0)),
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
        for ch in children:
            entries = ((ch.get("standings") or {}).get("entries")) or []
            for idx, ent in enumerate(entries, 1):
                tm = ent.get("team") or {}
                team = (tm.get("displayName") or tm.get("name") or "").strip()
                if not team:
                    continue
                key = norm(team)
                if key in seen:
                    continue
                seen.add(key)
                stats = {s.get("name"): s.get("value") for s in (ent.get("stats") or [])}
                def as_int(value, fallback=0):
                    try:
                        return int(float(value))
                    except (TypeError, ValueError):
                        return fallback
                rows.append({
                    "rank": as_int(stats.get("rank"), idx),
                    "team": team,
                    "played": as_int(stats.get("gamesPlayed")),
                    "points": as_int(stats.get("points")),
                    "gd": as_int(stats.get("pointDifferential")),
                })
    except Exception:
        pass
    return sorted(rows, key=lambda x: (x["rank"], x["team"].casefold()))


def build_clubs_from_matches(matches):
    clubs = {}
    for m in matches:
        league = m.get("league", "")
        det = m.get("details") or {}
        intel = det.get("intel") or {}
        for side in ("home", "away"):
            name = (m.get(side) or "").strip()
            if not name:
                continue
            key = club_key(league, name)
            goals = det.get(f"{side}_goals") or {}
            trends = det.get(f"{side}_trends") or {}
            split = det.get(f"{side}_split") or {}
            recent = det.get(f"{side}_recent") or []
            played = int(goals.get("played", goals.get("m", 0)) or 0)
            gf_total = float(goals.get("scored", goals.get("gf", 0)) or 0)
            ga_total = float(goals.get("conceded", goals.get("ga", 0)) or 0)
            denominator = max(1, played)
            trend_count = max(1, trends.get("n", 0))
            candidate = {
                "team": name,
                "league": league,
                "elo": intel.get(f"{side}_elo", BASE_ELO),
                "adj_ppm": intel.get(f"{side}_adj_ppm", 1.5),
                "form": det.get(f"{side}_form") or [],
                "played": played,
                "has_history": played > 0,
                "gf_pg": round(gf_total / denominator, 2),
                "ga_pg": round(ga_total / denominator, 2),
                "over25_pct": round(100 * trends.get("over25", 0) / trend_count),
                "btts_pct": round(100 * trends.get("btts", 0) / trend_count),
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
        return round(float(rating), 1), "csv_history"
    return BASE_ELO, "base"


def build_club_index(matches, leagues_data, club_elo, csv_elo_maps):
    clubs = build_clubs_from_matches(matches)
    for league, data in leagues_data.items():
        for row in data.get("standings", []):
            team = (row.get("team") or "").strip()
            if not team:
                continue
            key = club_key(league, team)
            club = clubs.setdefault(key, {
                "team": team, "league": league, "adj_ppm": None, "form": [],
                "played": 0, "has_history": False, "gf_pg": None, "ga_pg": None,
                "over25_pct": None, "btts_pct": None, "split_goals": {}, "recent": [],
            })
            club.update({
                "team": team, "league": league, "rank": row.get("rank"),
                "table_played": row.get("played", 0), "points": row.get("points", 0),
                "gd": row.get("gd", 0),
            })

    result = []
    for club in clubs.values():
        club["elo"], club["elo_source"] = resolve_club_elo(
            club["team"], club["league"], club_elo, csv_elo_maps
        )
        club["has_history"] = bool(club.get("played", 0))
        result.append(club)
    return sorted(result, key=lambda c: (-float(c.get("elo", BASE_ELO)), c["league"].casefold(), c["team"].casefold()))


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
        }
        print(f"[INTEL] {lg}: {len(standings)} clubs | {len(scorers)} buteurs | {len(assists)} passeurs")

    club_elo = fetch_club_elo()
    csv_elo_maps = load_csv_elo_maps(leagues_data, matches, club_elo)
    clubs = build_club_index(matches, leagues_data, club_elo, csv_elo_maps)
    payload = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "clubs": clubs,
        "leagues": leagues_data,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"[DONE] {len(clubs)} profils clubs ecrits dans {OUT_PATH}")


if __name__ == "__main__":
    main()
