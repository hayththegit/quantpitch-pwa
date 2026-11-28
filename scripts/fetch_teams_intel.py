import datetime
import json
import os
import urllib.request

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
}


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
    try:
        data = fetch_json(url)
        children = data.get("children") or [data]
        for ch in children:
            entries = ((ch.get("standings") or {}).get("entries")) or []
            for idx, ent in enumerate(entries, 1):
                tm = ent.get("team") or {}
                stats = {s.get("name"): s.get("value") for s in (ent.get("stats") or [])}
                rows.append({
                    "rank": int(stats.get("rank") or idx),
                    "team": tm.get("displayName") or "",
                    "played": int(stats.get("gamesPlayed") or 0),
                    "points": int(stats.get("points") or 0),
                    "gd": int(stats.get("pointDifferential") or 0),
                })
            if rows:
                break
    except Exception:
        pass
    return sorted(rows, key=lambda x: x["rank"])


def build_clubs_from_matches(matches):
    clubs = {}
    for m in matches:
        lg = m.get("league", "")
        det = m.get("details") or {}
        it = det.get("intel") or {}
        for side in ("home", "away"):
            name = m.get(side)
            if not name:
                continue
            g = det.get(f"{side}_goals") or {}
            tr = det.get(f"{side}_trends") or {}
            sp = det.get(f"{side}_split") or {}
            rec = det.get(f"{side}_recent") or []
            played_cnt = int(g.get("played", g.get("m", 0)) or 0)
            gf_tot = float(g.get("scored", g.get("gf", 0)) or 0)
            ga_tot = float(g.get("conceded", g.get("ga", 0)) or 0)
            m_cnt = max(1, played_cnt)
            n_tr = max(1, tr.get("n", 0))
            clubs[name] = {
                "team": name,
                "league": lg,
                "elo": it.get(f"{side}_elo", 1650),
                "adj_ppm": it.get(f"{side}_adj_ppm", 1.5),
                "form": det.get(f"{side}_form") or [],
                "played": played_cnt,
                "gf_pg": round(gf_tot / m_cnt, 2),
                "ga_pg": round(ga_tot / m_cnt, 2),
                "over25_pct": round(100 * tr.get("over25", 0) / n_tr),
                "btts_pct": round(100 * tr.get("btts", 0) / n_tr),
                "split_goals": sp.get("goals") or {},
                "recent": rec[:5],
            }
    return sorted(clubs.values(), key=lambda x: (-x["elo"], x["team"]))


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

    clubs = build_clubs_from_matches(matches)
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
