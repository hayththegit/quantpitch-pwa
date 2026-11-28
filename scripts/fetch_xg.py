import csv, datetime, io, json, os, re, time, urllib.request

OUT_PATH = "public/data/matches.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/128.0.0.0 Safari/537.36"}

LEAGUES = [
    {"fd": "E0",  "tsdb": "4328", "name": "Premier League"},
    {"fd": "SP1", "tsdb": "4335", "name": "La Liga"},
    {"fd": "D1",  "tsdb": "4331", "name": "Bundesliga"},
    {"fd": "I1",  "tsdb": "4332", "name": "Serie A"},
    {"fd": "F1",  "tsdb": "4334", "name": "Ligue 1"},
    {"fd": "N1",  "tsdb": "4337", "name": "Eredivisie"},
    {"fd": "P1",  "tsdb": "4344", "name": "Liga Portugal"},
    {"fd": "B1",  "tsdb": "4338", "name": "Jupiler Pro League"},
    {"fd": None,  "tsdb": "4480", "name": "Champions League"},
    {"fd": None,  "tsdb": "4481", "name": "Europa League"},
]

FALLBACK_MATCHES = [
    {"league": "Premier League", "kickoff": "2026-11-28 15:00", "home": "Arsenal", "away": "Liverpool", "home_xg": 1.88, "home_xga": 0.94, "away_xg": 1.76, "away_xga": 1.05, "league_home": 1.54, "league_away": 1.24},
    {"league": "Premier League", "kickoff": "2026-11-28 17:30", "home": "Manchester City", "away": "Tottenham Hotspur", "home_xg": 2.12, "home_xga": 0.98, "away_xg": 1.55, "away_xga": 1.32, "league_home": 1.54, "league_away": 1.24},
    {"league": "La Liga", "kickoff": "2026-11-28 20:00", "home": "Real Madrid", "away": "Atletico Madrid", "home_xg": 2.05, "home_xga": 0.92, "away_xg": 1.48, "away_xga": 0.96, "league_home": 1.49, "league_away": 1.18},
    {"league": "Bundesliga", "kickoff": "2026-11-28 14:30", "home": "Bayer Leverkusen", "away": "Borussia Dortmund", "home_xg": 1.96, "home_xga": 1.12, "away_xg": 1.72, "away_xga": 1.25, "league_home": 1.62, "league_away": 1.31},
    {"league": "Ligue 1", "kickoff": "2026-11-28 20:05", "home": "Paris Saint-Germain", "away": "Olympique de Marseille", "home_xg": 2.20, "home_xga": 0.88, "away_xg": 1.52, "away_xga": 1.18, "league_home": 1.51, "league_away": 1.21},
    {"league": "Eredivisie", "kickoff": "2026-11-29 13:30", "home": "PSV Eindhoven", "away": "Ajax", "home_xg": 2.18, "home_xga": 0.95, "away_xg": 1.64, "away_xga": 1.15, "league_home": 1.66, "league_away": 1.30},
    {"league": "Liga Portugal", "kickoff": "2026-11-29 20:30", "home": "Sporting CP", "away": "FC Porto", "home_xg": 2.02, "home_xga": 0.85, "away_xg": 1.68, "away_xga": 0.94, "league_home": 1.50, "league_away": 1.16},
    {"league": "Jupiler Pro League", "kickoff": "2026-11-29 17:30", "home": "Club Brugge", "away": "Anderlecht", "home_xg": 1.84, "home_xga": 1.04, "away_xg": 1.46, "away_xga": 1.19, "league_home": 1.53, "league_away": 1.22},
    {"league": "Champions League", "kickoff": "2026-12-01 20:00", "home": "Inter Milan", "away": "RB Leipzig", "home_xg": 1.92, "home_xga": 0.90, "away_xg": 1.44, "away_xga": 1.26, "league_home": 1.56, "league_away": 1.25},
    {"league": "Europa League", "kickoff": "2026-12-03 20:00", "home": "AS Roma", "away": "Real Sociedad", "home_xg": 1.66, "home_xga": 1.08, "away_xg": 1.38, "away_xga": 1.12, "league_home": 1.48, "league_away": 1.20},
]

ALIASES = {
    "manunited": "manchesterunited", "mancity": "manchestercity", "nottmforest": "nottinghamforest",
    "wolves": "wolverhamptonwanderers", "newcastle": "newcastleunited", "tottenham": "tottenhamhotspur",
    "brighton": "brightonhovealbion", "westham": "westhamunited", "athmadrid": "atleticomadrid",
    "athbilbao": "athleticclub", "sociedad": "realsociedad", "betis": "realbetis",
    "leverkusen": "bayerleverkusen", "dortmund": "borussiadortmund", "mgladbach": "borussiamonchengladbach",
    "einfrankfurt": "eintrachtfrankfurt", "inter": "internazionale", "milan": "acmilan",
    "parissg": "parissaintgermain", "stetienne": "saintetienne", "spbraga": "sportingbraga",
}

def norm(name):
    s = re.sub(r"[^a-z0-9]", "", name.lower())
    return ALIASES.get(s, s)

def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")

def season_codes():
    now = datetime.datetime.now(datetime.timezone.utc)
    y = now.year if now.month >= 8 else now.year - 1
    return [f"{str(y)[-2:]}{str(y+1)[-2:]}", f"{str(y-1)[-2:]}{str(y)[-2:]}"]

def load_fd_stats(div_code, codes):
    if not div_code:
        return {}, 1.50, 1.22
    raw = ""
    for sc in codes:
        try:
            txt = http_get(f"https://www.football-data.co.uk/mmz4281/{sc}/{div_code}.csv")
            if "HomeTeam" in txt:
                raw = txt
                break
        except Exception:
            continue
    if not raw:
        return {}, 1.50, 1.22
    rows = list(csv.DictReader(io.StringIO(raw)))
    teams, th, ta, ng = {}, 0.0, 0.0, 0
    for r in rows:
        h, a = r.get("HomeTeam", "").strip(), r.get("AwayTeam", "").strip()
        if not h or not a or not r.get("FTHG") or not r.get("FTAG"):
            continue
        hg, ag = float(r["FTHG"]), float(r["FTAG"])
        hp = 0.45 * hg + 0.14 * float(r.get("HST") or 4) + 0.03 * float(r.get("HS") or 11)
        ap = 0.45 * ag + 0.14 * float(r.get("AST") or 3) + 0.03 * float(r.get("AS") or 9)
        th += hg; ta += ag; ng += 1
        for k in (norm(h), norm(a)):
            teams.setdefault(k, {"hxg": 0.0, "hxga": 0.0, "hn": 0, "axg": 0.0, "axga": 0.0, "an": 0})
        nh, na = norm(h), norm(a)
        teams[nh]["hxg"] += hp; teams[nh]["hxga"] += ap; teams[nh]["hn"] += 1
        teams[na]["axg"] += ap; teams[na]["axga"] += hp; teams[na]["an"] += 1
    lh = round(th / max(ng, 1), 2) or 1.50
    la = round(ta / max(ng, 1), 2) or 1.22
    out = {k: {
        "home_xg": round((v["hxg"] + 3 * lh) / (v["hn"] + 3), 2),
        "home_xga": round((v["hxga"] + 3 * la) / (v["hn"] + 3), 2),
        "away_xg": round((v["axg"] + 3 * la) / (v["an"] + 3), 2),
        "away_xga": round((v["axga"] + 3 * lh) / (v["an"] + 3), 2),
    } for k, v in teams.items()}
    return out, lh, la

def find_team(name, pool):
    key = norm(name)
    if key in pool:
        return pool[key]
    return next((v for k, v in pool.items() if len(key) >= 5 and (key in k or k in key)), None)

def fetch_tsdb(league_id, league_name, pool, lh, la):
    url = f"https://www.thesportsdb.com/api/v1/json/3/eventsnextleague.php?id={league_id}"
    data = json.loads(http_get(url))
    events = data.get("events") or []
    out = []
    for ev in events:
        hn = (ev.get("strHomeTeam") or "").strip()
        an = (ev.get("strAwayTeam") or "").strip()
        if not hn or not an:
            continue
        hs = find_team(hn, pool) or {"home_xg": lh, "home_xga": la}
        as_ = find_team(an, pool) or {"away_xg": la, "away_xga": lh}
        d = ev.get("dateEvent") or ""
        t = (ev.get("strTime") or "15:00")[:5]
        out.append({
            "league": league_name,
            "kickoff": f"{d} {t}".strip(),
            "home": hn,
            "away": an,
            "home_xg": hs["home_xg"],
            "home_xga": hs["home_xga"],
            "away_xg": as_["away_xg"],
            "away_xga": as_["away_xga"],
            "league_home": lh,
            "league_away": la,
        })
    return out

def main():
    codes = season_codes()
    gpool, meta, matches = {}, {}, []
    for lg in LEAGUES:
        if lg["fd"]:
            try:
                p, lh, la = load_fd_stats(lg["fd"], codes)
                gpool.update(p)
                meta[lg["name"]] = (p, lh, la)
                time.sleep(0.2)
            except Exception as e:
                print(f"[WARN] CSV {lg['name']}: {e}")

    for lg in LEAGUES:
        p, lh, la = meta.get(lg["name"], (gpool, 1.50, 1.22))
        try:
            fx = fetch_tsdb(lg["tsdb"], lg["name"], p, lh, la)
            print(f"[FIXTURES] {lg['name']}: {len(fx)} matchs")
            matches.extend(fx)
            time.sleep(0.3)
        except Exception as e:
            print(f"[WARN] TSDB {lg['name']}: {e}")

    source_label = "Football-Data + TheSportsDB"
    if len({m["league"] for m in matches}) < 2:
        existing_keys = {(m["league"], m["home"], m["away"]) for m in matches}
        for fb in FALLBACK_MATCHES:
            if (fb["league"], fb["home"], fb["away"]) not in existing_keys:
                matches.append(fb)
        source_label = f"{source_label} + Multi-League Fallback"

    matches.sort(key=lambda m: (m["kickoff"], m["league"]))
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "source": source_label,
            "matches": matches
        }, f, indent=2, ensure_ascii=False)
    print(f"[DONE] {len(matches)} matchs ecrits ({source_label}).")

if __name__ == "__main__":
    main()
