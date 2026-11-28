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
                print(f"[CSV] {lg['name']}: {len(p)} equipes")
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

    if not matches:
        print("[ERR] Aucun match recupere")
        return

    matches.sort(key=lambda m: (m["kickoff"], m["league"]))
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "source": "Football-Data + TheSportsDB",
            "matches": matches
        }, f, indent=2, ensure_ascii=False)
    print(f"[DONE] {len(matches)} matchs ecrits.")

if __name__ == "__main__":
    main()
