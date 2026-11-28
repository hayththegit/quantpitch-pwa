import re
import csv, datetime, io, re, urllib.request

ALIASES = {
    "manunited": "manchesterunited", "mancity": "manchestercity",
    "spurs": "tottenhamhotspur", "psg": "parissaintgermain",
    "om": "olympiquedemarseille", "inter": "internazionale",
}

def norm(name):
    s = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    return ALIASES.get(s, s)

def parse_dt(raw):
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try: return datetime.datetime.strptime((raw or "").strip(), fmt).date()
        except ValueError: pass
    return datetime.date(1970, 1, 1)

def load_history(div_code, seasons):
    if not div_code: return [], {}
    rows, goals = [], {}
    for sc in seasons:
        try:
            txt = urllib.request.urlopen(f"https://www.football-data.co.uk/mmz4281/{sc}/{div_code}.csv", timeout=12).read().decode("utf-8", "replace")
            if "HomeTeam" in txt: rows.extend(csv.DictReader(io.StringIO(txt)))
        except Exception: continue
    for r in rows:
        h, a, hg, ag = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip(), r.get("FTHG"), r.get("FTAG")
        if not h or not a or hg in (None, "") or ag in (None, ""): continue
        try: ih, ia = int(float(hg)), int(float(ag))
        except ValueError: continue
        nh, na = norm(h), norm(a)
        for k, s, c in ((nh, ih, ia), (na, ia, ih)):
            g = goals.setdefault(k, {"played": 0, "scored": 0, "conceded": 0})
            g["played"] += 1; g["scored"] += s; g["conceded"] += c
        rows_clean = {"d": parse_dt(r.get("Date")), "h": h, "a": a, "nh": nh, "na": na, "score": f"{ih}-{ia}", "ih": ih, "ia": ia}
        rows_clean["date"] = rows_clean["d"].isoformat()
        goals.setdefault("_records", []).append(rows_clean)
    recs = sorted(goals.pop("_records", []), key=lambda x: x["d"], reverse=True)
    return recs, goals


def match_key(name, pool):
    k = norm(name)
    if k in pool: return k
    for cand in pool:
        if len(cand) >= 4 and (cand in k or k in cand):
            return cand
    return k


def recent_trends(team_key, recs, pool, limit=5):
    n = o25 = btts = 0
    for x in recs:
        if match_key(x.get("h", ""), pool) == team_key or match_key(x.get("a", ""), pool) == team_key:
            try:
                hg, ag = map(int, x["score"].split("-"))
            except Exception:
                continue
            n += 1
            if hg + ag >= 3: o25 += 1
            if hg > 0 and ag > 0: btts += 1
            if n >= limit: break
    return {"n": n, "over25": o25, "btts": btts}

def _pick_int(d, keys):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            try:
                return int(float(d[k]))
            except (ValueError, TypeError):
                pass
    return 0

def _pick_str(d, keys):
    for k in keys:
        if d.get(k):
            return str(d[k])
    return ""

def _rec_info(x, pool):
    h_raw = _pick_str(x, ("h", "home", "HomeTeam", "t1", "team1"))
    a_raw = _pick_str(x, ("a", "away", "AwayTeam", "t2", "team2"))
    hk = match_key(h_raw, pool)
    ak = match_key(a_raw, pool)
    dt = _pick_str(x, ("d", "date", "Date"))
    hg = _pick_int(x, ("hg", "fthg", "FTHG", "home_goals", "home_score", "gh", "hs", "g1"))
    ag = _pick_int(x, ("ag", "ftag", "FTAG", "away_goals", "away_score", "ga", "as", "g2"))
    if hg == 0 and ag == 0:
        for k in ("s", "score", "res", "ft", "result"):
            val = str(x.get(k) or "")
            m = re.match(r"^\s*(\d+)\s*[-:]\s*(\d+)\s*$", val)
            if m:
                hg, ag = int(m.group(1)), int(m.group(2))
                break
    return hk, ak, h_raw, a_raw, hg, ag, dt


def venue_stats(team_key, recs, pool, side):
    form = []
    gf_tot = ga_tot = m_tot = o25 = btts = 0
    for x in recs:
        hk, ak, _, _, hg, ag, _ = _rec_info(x, pool)
        if side == "H" and hk != team_key:
            continue
        if side == "A" and ak != team_key:
            continue
        gf, ga = (hg, ag) if side == "H" else (ag, hg)
        gf_tot += gf
        ga_tot += ga
        m_tot += 1
        if len(form) < 5:
            form.append("V" if gf > ga else ("N" if gf == ga else "D"))
            if gf + ga > 2:
                o25 += 1
            if gf > 0 and ga > 0:
                btts += 1
    return {
        "form": form,
        "goals": {"gf": gf_tot, "ga": ga_tot, "m": m_tot},
        "trends": {"n": len(form), "over25": o25, "btts": btts},
    }

def recent_matches(team_key, recs, pool, limit=5):
    out = []
    for x in recs:
        hk, ak, h_raw, a_raw, hg, ag, dt = _rec_info(x, pool)
        if hk == team_key:
            opp, venue, gf, ga = a_raw, "D", hg, ag
        elif ak == team_key:
            opp, venue, gf, ga = h_raw, "E", ag, hg
        else:
            continue
        res = "V" if gf > ga else ("N" if gf == ga else "D")
        out.append({"d": dt, "opp": opp, "v": venue, "gf": gf, "ga": ga, "r": res})
        if len(out) >= limit:
            break
    return out

def build_details(home, away, recs, goals):
    hk, ak = match_key(home, goals), match_key(away, goals)
    hf, af, h2h = [], [], []
    for x in recs:
        if len(hf) < 5 and hk in (x["nh"], x["na"]):
            diff = (x["ih"] - x["ia"]) if x["nh"] == hk else (x["ia"] - x["ih"])
            hf.append("W" if diff > 0 else ("D" if diff == 0 else "L"))
        if len(af) < 5 and ak in (x["nh"], x["na"]):
            diff = (x["ih"] - x["ia"]) if x["nh"] == ak else (x["ia"] - x["ih"])
            af.append("W" if diff > 0 else ("D" if diff == 0 else "L"))
        if len(h2h) < 5 and {x["nh"], x["na"]} == {hk, ak}:
            h2h.append({"date": x["date"], "home": x["h"], "away": x["a"], "score": x["score"]})
        if len(hf) >= 5 and len(af) >= 5 and len(h2h) >= 5: break
    empty = {"played": 0, "scored": 0, "conceded": 0}
    return {
        "home_form": hf,
        "away_form": af,
        "home_goals": goals.get(hk, empty),
        "away_goals": goals.get(ak, empty),
        "home_trends": recent_trends(hk, recs, goals.keys()),
        "away_trends": recent_trends(ak, recs, goals.keys()),
        "home_split": venue_stats(hk, recs, goals.keys(), "H"),
        "away_split": venue_stats(ak, recs, goals.keys(), "A"),
        "home_recent": recent_matches(hk, recs, goals.keys(), 5),
        "away_recent": recent_matches(ak, recs, goals.keys(), 5),
        "h2h": h2h,
    }
