import csv, datetime, io, json, os, re, time, urllib.request

OUT_PATH = "public/data/matches.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/128.0.0.0 Safari/537.36"}

LEAGUES = [
    {"fd": "E0", "espn": "eng.1", "name": "Premier League"},
    {"fd": "SP1", "espn": "esp.1", "name": "La Liga"},
    {"fd": "D1", "espn": "ger.1", "name": "Bundesliga"},
    {"fd": "I1", "espn": "ita.1", "name": "Serie A"},
    {"fd": "F1", "espn": "fra.1", "name": "Ligue 1"},
    {"fd": "N1", "espn": "ned.1", "name": "Eredivisie"},
    {"fd": "P1", "espn": "por.1", "name": "Liga Portugal"},
    {"fd": "B1", "espn": "bel.1", "name": "Jupiler Pro League"},
    {"fd": None, "espn": "uefa.champions", "name": "Champions League"},
    {"fd": None, "espn": "uefa.europa", "name": "Europa League"},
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
    return f"{str(y)[-2:]}{str(y+1)[-2:]}", f"{str(y-1)[-2:]}{str(y)[-2:]}"
def load_fd_stats(div_code, codes):
    if not div_code:
        return {}, 1.50, 1.22
    raw = ""
    for sc in codes:
        try:
            raw = http_get(f"https://www.football-data.co.uk/mmz4281/{sc}/{div_code}.csv")
            if "HomeTeam" in raw:
                break
        except Exception:
            continue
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

def fetch_espn(espn_code, league_name, pool, lh, la):
    now = datetime.datetime.now(datetime.timezone.utc)
    d1, d2 = now.strftime("%Y%m%d"), (now + datetime.timedelta(days=7)).strftime("%Y%m%d")
    data = json.loads(http_get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{espn_code}/scoreboard?dates={d1}-{d2}"))
    out = []
    for ev in data.get("events", []):
        if ((ev.get("status") or {}).get("type") or {}).get("state") == "post":
            continue
        comps = ((ev.get("competitions") or [{}])[0]).get("competitors", [])
        if len(comps) != 2:
            continue
        ho = next((c for c in comps if c.get("homeAway") == "home"), comps[0])
        ao = next((c for c in comps if c.get("homeAway") == "away"), comps[1])
        hn, an = (ho.get("team") or {}).get("displayName", ""), (ao.get("team") or {}).get("displayName", "")
        hs = find_team(hn, pool) or {"home_xg": lh, "home_xga": la}
        as_ = find_team(an, pool) or {"away_xg": la, "away_xga": lh}
        out.append({
            "league": league_name, "kickoff": ev.get("date", "")[:16].replace("T", " "),
            "home": hn, "away": an, "home_xg": hs["home_xg"], "home_xga": hs["home_xga"],
            "away_xg": as_["away_xg"], "away_xga": as_["away_xga"], "league_home": lh, "league_away": la,
        })
    return out

def main():
    codes = season_codes()
    gpool, meta, matches = {}, {}, []
    for lg in LEAGUES:
        if lg["fd"]:
            try:
                p, lh, la = load_fd_stats(lg["fd"], codes)
                gpool.update(p); meta[lg["name"]] = (p, lh, la); time.sleep(0.2)
            except Exception as e:
                print(f"[WARN] CSV {lg['name']}: {e}")
    for lg in LEAGUES:
        p, lh, la = meta.get(lg["name"], (gpool, 1.50, 1.22))
        try:
            fx = fetch_espn(lg["espn"], lg["name"], p, lh, la)
            print(f"[OK] {lg['name']}: {len(fx)} matchs")
            matches.extend(fx); time.sleep(0.2)
        except Exception as e:
            print(f"[WARN] ESPN {lg['name']}: {e}")
    if not matches:
        return
    matches.sort(key=lambda m: (m["kickoff"], m["league"]))
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "source": "Football-Data + ESPN", "matches": matches}, f, indent=2, ensure_ascii=False)
    print(f"[DONE] {len(matches)} matchs ecrits.")

if __name__ == "__main__":
    main()
