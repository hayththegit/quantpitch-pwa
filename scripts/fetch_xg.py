import datetime
import json
import os
import re
import time
import urllib.request

OUT_PATH = "public/data/matches.json"

LEAGUES = [
    {"slug": "EPL", "of": "en.1", "name": "Premier League"},
    {"slug": "La_liga", "of": "es.1", "name": "La Liga"},
    {"slug": "Bundesliga", "of": "de.1", "name": "Bundesliga"},
    {"slug": "Serie_A", "of": "it.1", "name": "Serie A"},
    {"slug": "Ligue_1", "of": "fr.1", "name": "Ligue 1"},
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
}


def http_get(url: str, extra_headers=None, timeout: int = 15) -> str:
    hdrs = dict(HEADERS)
    if extra_headers:
        hdrs.update(extra_headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def get_season_info():
    now = datetime.datetime.now(datetime.timezone.utc)
    start_year = now.year if now.month >= 8 else now.year - 1
    end_short = str(start_year + 1)[-2:]
    return start_year, f"{start_year}-{end_short}"


def fetch_understat(slug: str, league_name: str, season: int) -> list:
    api_url = f"https://understat.com/getLeagueData/{slug}/{season}"
    raw = http_get(
        api_url,
        {
            "X-Requested-With": "XMLHttpRequest",
            "Referer": f"https://understat.com/league/{slug}/{season}",
        },
    )
    data = json.loads(raw)
    teams_data = data.get("teams", {})
    dates_data = data.get("dates", [])
    if not teams_data or not dates_data:
        return []

    team_stats = {}
    th_goals, th_games, ta_goals, ta_games = 0, 0, 0, 0

    for t in teams_data.values():
        title = t.get("title", "")
        hist = t.get("history", [])
        hg = [m for m in hist if m.get("h_a") == "h"]
        ag = [m for m in hist if m.get("h_a") == "a"]

        h_xg = sum(float(m.get("xG", 0)) for m in hg) / len(hg) if hg else 1.45
        h_xga = sum(float(m.get("xGA", 0)) for m in hg) / len(hg) if hg else 1.15
        a_xg = sum(float(m.get("xG", 0)) for m in ag) / len(ag) if ag else 1.20
        a_xga = sum(float(m.get("xGA", 0)) for m in ag) / len(ag) if ag else 1.40

        th_goals += sum(int(m.get("scored", 0)) for m in hg)
        th_games += len(hg)
        ta_goals += sum(int(m.get("scored", 0)) for m in ag)
        ta_games += len(ag)

        team_stats[title] = {
            "home_xg": round(h_xg, 2),
            "home_xga": round(h_xga, 2),
            "away_xg": round(a_xg, 2),
            "away_xga": round(a_xga, 2),
        }

    league_home = round(th_goals / max(th_games, 1), 2) or 1.52
    league_away = round(ta_goals / max(ta_games, 1), 2) or 1.22

    now = datetime.datetime.now(datetime.timezone.utc)
    w_start = now - datetime.timedelta(hours=4)
    w_end = now + datetime.timedelta(days=7)

    matches = []
    for item in dates_data:
        if item.get("isResult"):
            continue
        dt_str = item.get("datetime", "")
        try:
            dt = datetime.datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
        if not (w_start <= dt <= w_end):
            continue

        home = item.get("h", {}).get("title", "")
        away = item.get("a", {}).get("title", "")
        if home not in team_stats or away not in team_stats:
            continue

        matches.append({
            "league": league_name,
            "kickoff": dt_str,
            "home": home,
            "away": away,
            "home_xg": team_stats[home]["home_xg"],
            "home_xga": team_stats[home]["home_xga"],
            "away_xg": team_stats[away]["away_xg"],
            "away_xga": team_stats[away]["away_xga"],
            "league_home": league_home,
            "league_away": league_away,
        })
    return matches


def fetch_openfootball(of_code: str, league_name: str, season_str: str) -> list:
    url = f"https://raw.githubusercontent.com/openfootball/football.json/master/{season_str}/{of_code}.json"
    data = json.loads(http_get(url))
    raw_matches = data.get("matches", [])

    stats = {}
    th_g, ta_g, played_count = 0, 0, 0

    for m in raw_matches:
        ft = (m.get("score") or {}).get("ft")
        if not ft or len(ft) != 2:
            continue
        h, a = m["team1"], m["team2"]
        hg, ag = int(ft[0]), int(ft[1])
        th_g += hg
        ta_g += ag
        played_count += 1

        stats.setdefault(h, {"hg": 0, "hga": 0, "hn": 0, "ag": 0, "aga": 0, "an": 0})
        stats.setdefault(a, {"hg": 0, "hga": 0, "hn": 0, "ag": 0, "aga": 0, "an": 0})
        stats[h]["hg"] += hg
        stats[h]["hga"] += ag
        stats[h]["hn"] += 1
        stats[a]["ag"] += ag
        stats[a]["aga"] += hg
        stats[a]["an"] += 1

    league_home = round(th_g / max(played_count, 1), 2) or 1.50
    league_away = round(ta_g / max(played_count, 1), 2) or 1.22

    today = datetime.datetime.now(datetime.timezone.utc).date()
    end_date = today + datetime.timedelta(days=7)

    upcoming = []
    for m in raw_matches:
        ft = (m.get("score") or {}).get("ft")
        if ft and len(ft) == 2:
            continue
        d_str = m.get("date", "")
        try:
            m_date = datetime.date.fromisoformat(d_str)
        except ValueError:
            continue
        if not (today <= m_date <= end_date):
            continue

        h, a = m["team1"], m["team2"]
        hs = stats.get(h, {"hg": 0, "hga": 0, "hn": 0, "ag": 0, "aga": 0, "an": 0})
        as_ = stats.get(a, {"hg": 0, "hga": 0, "hn": 0, "ag": 0, "aga": 0, "an": 0})

        # Lissage bayesien (3 matchs fictifs a la moyenne ligue) pour stabiliser les estimations
        h_xg = round((hs["hg"] + 3 * league_home) / (hs["hn"] + 3), 2)
        h_xga = round((hs["hga"] + 3 * league_away) / (hs["hn"] + 3), 2)
        a_xg = round((as_["ag"] + 3 * league_away) / (as_["an"] + 3), 2)
        a_xga = round((as_["aga"] + 3 * league_home) / (as_["an"] + 3), 2)

        upcoming.append({
            "league": league_name,
            "kickoff": f"{d_str} {m.get('time', '15:00')}:00",
            "home": h,
            "away": a,
            "home_xg": h_xg,
            "home_xga": h_xga,
            "away_xg": a_xg,
            "away_xga": a_xga,
            "league_home": league_home,
            "league_away": league_away,
        })
    return upcoming


def main():
    season, season_str = get_season_info()
    all_matches = []
    used_sources = set()

    for lg in LEAGUES:
        found = []
        try:
            found = fetch_understat(lg["slug"], lg["name"], season)
            if found:
                used_sources.add(f"Understat {season}/{season + 1}")
        except Exception:
            found = []

        if not found:
            try:
                found = fetch_openfootball(lg["of"], lg["name"], season_str)
                if found:
                    used_sources.add(f"OpenFootball {season_str}")
            except Exception as exc:
                print(f"[WARN] {lg['name']}: {exc}")

        print(f"[OK] {lg['name']}: {len(found)} matchs a venir")
        all_matches.extend(found)
        time.sleep(0.5)

    if not all_matches:
        print("[INFO] Aucun match trouve — conservation du fichier existant.")
        return

    all_matches.sort(key=lambda m: (m["kickoff"], m["league"]))
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)

    payload = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source": " + ".join(sorted(used_sources)),
        "matches": all_matches,
    }
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print(f"[DONE] {len(all_matches)} matchs ecrits dans {OUT_PATH}")


if __name__ == "__main__":
    main()
