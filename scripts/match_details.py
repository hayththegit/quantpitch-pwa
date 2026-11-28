import unicodedata
from datetime import datetime, timezone
import urllib.request
import math
import io
import re
import csv, datetime, io, re, urllib.request

ALIASES = {
    "eintrachtfrankfurt": "einfrankfurt", "atleticomadrid": "athmadrid",
    "parissaintgermain": "parissg", "alaves": "alaves",
    "realbetisbalompie": "betis", "realbetis": "betis",
    "malagacf": "malaga", "malaga": "malaga",
    "clubatleticodemadrid": "atleticomadrid", "atleticodemadrid": "atleticomadrid", "atleticomadrid": "atletico",
    "rayovallecanodemadrid": "rayovallecano", "rayovallecano": "rayovallecano",
    "athleticclub": "athleticbilbao", "athleticbilbao": "bilbao",
    "rcceltadevigo": "celta", "celtadevigo": "celta",
    "rcdespanyoldebarcelona": "espanyol", "espanyol": "espanyol",
    "sevillafc": "sevilla", "valenciacf": "valencia", "villarrealcf": "villarreal",
    "getafecf": "getafe", "caosasuna": "osasuna", "levanteud": "levante", "elchecf": "elche",
    "realsociedaddefutbol": "realsociedad", "deportivoalaves": "alaves",
    "manunited": "manchesterunited", "mancity": "manchestercity",
    "spurs": "tottenhamhotspur", "psg": "parissaintgermain",
    "om": "olympiquedemarseille", "inter": "internazionale",
    "athleticopr": "athleticoparanaense", "atleticopr": "athleticoparanaense",
    "atleticomg": "atleticomineiro", "atleticogo": "atleticogoianiense",
    "redbullbragantino": "bragantino", "rbbragantino": "bragantino",
    "vascodagama": "vasco", "botafogorj": "botafogo", "flamengorj": "flamengo",
    "saopaulofc": "saopaulo", "gremiofbpa": "gremio", "ecbahia": "bahia",
    "ecvitoria": "vitoria", "sportrecife": "sport", "cearasc": "ceara",
    "fortalezaec": "fortaleza", "cruzeiroec": "cruzeiro", "corinthianssp": "corinthians",
    "palmeirassp": "palmeiras", "fluminensefc": "fluminense", "internacionalrs": "internacional",
    "santosfc": "santos", "juventude": "juventude", "cuiabaec": "cuiaba",
    "houstondynamofc": "houstondynamo", "sanjoseearthquakes": "sanjose",
    "fccincinnati": "cincinnati", "charlottefc": "charlotte", "austinfc": "austin",
    "nashvillesc": "nashville", "orlandocitysc": "orlandocity", "columbuscrew": "columbus",
    "seattlesoundersfc": "seattlesounders", "portlandtimbers": "portland",
    "minnesotaunitedfc": "minnesota", "realSaltlake": "realsaltlake",
    "sportingkansascity": "sportingkc", "torontofc": "toronto", "vancouverwhitecapsfc": "vancouver",
}

def norm(name):
    ascii_name = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]", "", ascii_name)
    return ALIASES.get(s, s)

def parse_dt(raw):
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try: return datetime.datetime.strptime((raw or "").strip(), fmt).date()
        except ValueError: pass
    return datetime.date(1970, 1, 1)

EXTRA_DIVS = {"BRA", "ARG", "USA", "NOR", "SWE"}

def load_history(div_code, seasons):
    if not div_code: return [], {}
    rows, goals = [], {}
    urls = (
        [f"https://www.football-data.co.uk/new/{div_code}.csv"]
        if div_code in EXTRA_DIVS
        else [f"https://www.football-data.co.uk/mmz4281/{sc}/{div_code}.csv" for sc in seasons]
    )
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "QuantPitchPWA/2.0"})
            txt = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", "replace")
            if ("HomeTeam" in txt or "Home," in txt):
                rows.extend(csv.DictReader(io.StringIO(txt)))
        except Exception:
            continue
    cutoff_dt = datetime.date(2024, 1, 1)
    for r in rows:
        if parse_dt(r.get("Date")) < cutoff_dt:
            continue
        h, a, hg, ag = (r.get("HomeTeam") or r.get("Home") or "").strip(), (r.get("AwayTeam") or r.get("Away") or "").strip(), r.get("FTHG") if r.get("FTHG") not in (None, "") else r.get("HG"), r.get("FTAG") if r.get("FTAG") not in (None, "") else r.get("AG")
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


KEY_ALIASES = {
    "lafc": "losangelesfc",
    "lagalaxy": "losangelesgalaxy",
    "nycfc": "newyorkcityfc",
    "nyredbulls": "newyorkredbulls",
    "cfmontreal": "montreal",
    "dcunited": "dcunited",
    "intermiami": "intermiamicf",
    "atlunited": "atlantaunited",
    "psg": "parissaintgermain",
    "om": "marseille",
    "ol": "lyon",
    "bvb": "dortmund",
    "rbleipzig": "leipzig",
    "acmilan": "milan",
    "intermilan": "inter",
}

def match_key(name, pool):
    k = norm(name)
    k = KEY_ALIASES.get(k, k)
    if k in pool:
        return k
    for cand in pool:
        if len(cand) >= 4 and (cand in k or k in cand):
            return cand
    # Repli sur prefixe alpha >= 5 chars si correspondance unique dans le pool
    prefix = "".join(ch for ch in k if ch.isalpha())[:6]
    if len(prefix) >= 5 and pool:
        matches = [cand for cand in pool if cand.startswith(prefix)]
        if len(matches) == 1:
            return matches[0]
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
            try: return int(float(d[k]))
            except (ValueError, TypeError): pass
    return 0

def _pick_str(d, keys):
    for k in keys:
        if d.get(k): return str(d[k])
    return ""

def _rec_info(x, pool):
    h_raw = _pick_str(x, ("h", "home", "HomeTeam", "Home", "t1", "team1"))
    a_raw = _pick_str(x, ("a", "away", "AwayTeam", "Away", "t2", "team2"))
    hk, ak = match_key(h_raw, pool), match_key(a_raw, pool)
    dt = _pick_str(x, ("d", "date", "Date"))
    hg = _pick_int(x, ("hg", "fthg", "FTHG", "HG", "home_goals", "home_score", "gh", "hs", "g1"))
    ag = _pick_int(x, ("ag", "ftag", "FTAG", "AG", "away_goals", "away_score", "ga", "as", "g2"))
    if hg == 0 and ag == 0:
        for k in ("s", "score", "res", "ft", "result"):
            m = re.match(r"^\s*(\d+)\s*[-:]\s*(\d+)\s*$", str(x.get(k) or ""))
            if m:
                hg, ag = int(m.group(1)), int(m.group(2))
                break
    return hk, ak, h_raw, a_raw, hg, ag, dt

def venue_stats(team_key, recs, pool, side):
    form, gf_tot, ga_tot, m_tot, o25, btts = [], 0, 0, 0, 0, 0
    for x in recs:
        hk, ak, _, _, hg, ag, _ = _rec_info(x, pool)
        if (side == "H" and hk != team_key) or (side == "A" and ak != team_key): continue
        gf, ga = (hg, ag) if side == "H" else (ag, hg)
        gf_tot += gf; ga_tot += ga; m_tot += 1
        if len(form) < 5:
            form.append("V" if gf > ga else ("N" if gf == ga else "D"))
            o25 += int(gf + ga > 2); btts += int(gf > 0 and ga > 0)
    return {"form": form, "goals": {"gf": gf_tot, "ga": ga_tot, "m": m_tot}, "trends": {"n": len(form), "over25": o25, "btts": btts}}

def recent_matches(team_key, recs, pool, limit=5):
    out = []
    for x in recs:
        hk, ak, h_raw, a_raw, hg, ag, dt = _rec_info(x, pool)
        if hk == team_key: opp, v, gf, ga = a_raw, "D", hg, ag
        elif ak == team_key: opp, v, gf, ga = h_raw, "E", ag, hg
        else: continue
        out.append({"d": dt, "opp": opp, "v": v, "gf": gf, "ga": ga, "r": "V" if gf > ga else ("N" if gf == ga else "D")})
        if len(out) >= limit: break
    return out

ELO_ALIASES = {
    "real betis balompie": "Betis", "real betis": "Betis",
    "malaga cf": "Malaga", "malaga": "Malaga",
    "club atletico de madrid": "Atletico", "atletico de madrid": "Atletico",
    "rayo vallecano de madrid": "Rayo Vallecano",
    "athletic club": "Bilbao",
    "rc celta de vigo": "Celta", "celta de vigo": "Celta",
    "rcd espanyol de barcelona": "Espanyol",
    "sevilla fc": "Sevilla", "valencia cf": "Valencia", "villarreal cf": "Villarreal",
    "getafe cf": "Getafe", "ca osasuna": "Osasuna", "levante ud": "Levante", "elche cf": "Elche",
    "real sociedad de futbol": "Sociedad", "deportivo alaves": "Alaves",
    "real betis": "Betis", "rayo vallecano": "Rayo Vallecano", "atletico madrid": "Atletico",
    "ath madrid": "Atletico", "ath bilbao": "Bilbao", "athletic bilbao": "Bilbao",
    "man city": "Man City", "manchester city": "Man City", "man united": "Man United",
    "manchester united": "Man United", "nott'm forest": "Forest", "nottingham forest": "Forest",
    "newcastle": "Newcastle", "wolves": "Wolves", "tottenham": "Tottenham",
    "ein frankfurt": "Frankfurt", "eintracht frankfurt": "Frankfurt", "m'gladbach": "Gladbach",
    "borussia monchengladbach": "Gladbach", "bayer leverkusen": "Leverkusen",
    "bayern munich": "Bayern", "rb leipzig": "Leipzig", "paris sg": "Paris SG",
    "paris saint germain": "Paris SG", "inter": "Inter", "inter milan": "Inter",
    "ac milan": "Milan", "milan": "Milan", "as roma": "Roma", "sp lisbon": "Sporting",
    "sporting cp": "Sporting", "fc porto": "Porto", "sl benfica": "Benfica",
}

def fetch_club_elo(date_str=None):
    day = date_str or __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%d")
    for proto in ("https", "http"):
        try:
            req = urllib.request.Request(f"{proto}://api.clubelo.com/{day}", headers={"User-Agent": "QuantPitch/2.1"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                text = resp.read().decode("utf-8", errors="ignore")
            out = {}
            for row in csv.DictReader(io.StringIO(text)):
                c, e = (row.get("Club") or "").strip(), row.get("Elo")
                if c and e:
                    try: out[c] = float(e)
                    except ValueError: pass
            if len(out) > 100: return out
        except Exception:
            continue
    return {}

def lookup_elo(name, elo_map, default=1650.0):
    if not name or not elo_map: return default
    if name in elo_map: return elo_map[name]
    low = re.sub(r"[^a-z0-9' ]+", " ", "".join(c for c in unicodedata.normalize("NFKD", str(name)) if not unicodedata.combining(c)).lower()).strip()
    al = ELO_ALIASES.get(low)
    if al and al in elo_map: return elo_map[al]
    return elo_map.get(match_key(name, elo_map.keys()), default)

def estimate_league_rho(recs, sample_size=450):
    sub = recs[:sample_size]
    n = len(sub)
    if n < 40: return -0.08
    th = ta = c00 = c10 = c01 = c11 = 0
    for x in sub:
        _, _, _, _, hg, ag, _ = _rec_info(x, ())
        th += hg; ta += ag
        c00 += int(hg == 0 and ag == 0); c10 += int(hg == 1 and ag == 0)
        c01 += int(hg == 0 and ag == 1); c11 += int(hg == 1 and ag == 1)
    lam, mu = max(0.3, th / n), max(0.3, ta / n)
    p00 = math.exp(-(lam + mu))
    p10, p01, p11 = lam * p00, mu * p00, lam * mu * p00
    cells = [(c00/n, p00, -lam*mu), (c10/n, p10, mu), (c01/n, p01, lam), (c11/n, p11, -1.0)]
    den = sum(e * (c ** 2) for _, e, c in cells)
    if den <= 1e-9: return -0.08
    return round(max(-0.18, min(0.02, sum(c * (o - e) for o, e, c in cells) / den)), 3)

def _adj_ppm(recent, team_elo, elo_map):
    if not recent: return 1.5, 1.5
    raws, diffs = [], []
    for x in recent:
        pts = 3.0 if x["r"] == "V" else (1.0 if x["r"] == "N" else 0.0)
        raws.append(pts)
        opp_elo = lookup_elo(x.get("opp", ""), elo_map, 1650.0)
        adv = 55.0 if x.get("v") == "D" else -55.0
        s_exp = 1.0 / (1.0 + 10.0 ** (-(team_elo + adv - opp_elo) / 400.0))
        diffs.append((pts / 3.0) - s_exp)
    return round(sum(raws)/len(raws), 2), round(max(0.0, min(3.0, 1.5 + 1.5*(sum(diffs)/len(diffs)))), 2)

def compute_intel(home, away, hg, ag, hr, ar, ht, at, elo_map=None, rho=-0.08):
    he, ae = round(lookup_elo(home, elo_map)), round(lookup_elo(away, elo_map))
    hp, ha = _adj_ppm(hr, he, elo_map)
    ap, aa = _adj_ppm(ar, ae, elo_map)
    depth = min(30.0, (min(hg.get("m", 0), ag.get("m", 0)) / 25.0) * 30.0)
    tots = [x["gf"] + x["ga"] for x in (hr + ar)]
    if len(tots) >= 4:
        mt = sum(tots) / len(tots)
        std = math.sqrt(sum((t - mt) ** 2 for t in tots) / len(tots))
        var_p = max(8.0, min(40.0, 40.0 - max(0.0, std - 0.9) * 22.0))
    else:
        var_p = 20.0
    al_p = 15.0
    if ht.get("n") and at.get("n"):
        r25 = (ht["over25"] + at["over25"]) / (ht["n"] + at["n"])
        if r25 >= 0.7 or r25 <= 0.3: al_p += 8.0
    if abs(he - ae) >= 75 and ((he > ae and ha >= aa) or (ae > he and aa >= ha)): al_p += 7.0
    conf = int(round(max(25, min(96, depth + var_p + al_p))))
    lbl = "Élevée" if conf >= 72 else ("Modérée" if conf >= 52 else "Volatile")
    return {"home_elo": he, "away_elo": ae, "elo_diff": he - ae, "league_rho": rho, "home_ppm": hp, "home_adj_ppm": ha, "away_ppm": ap, "away_adj_ppm": aa, "confidence": conf, "conf_label": lbl}

def build_details(home, away, recs, goals, elo_map=None, league_rho=-0.08):
    empty = {"gf": 0, "ga": 0, "m": 0}
    hk, ak = match_key(home, goals.keys()), match_key(away, goals.keys())
    hf, af, h2h = [], [], []
    for x in recs:
        xh, xa, hr_n, ar_n, hg, ag, dt = _rec_info(x, goals.keys())
        if len(hf) < 5 and (xh == hk or xa == hk):
            gf, ga = (hg, ag) if xh == hk else (ag, hg)
            hf.append("V" if gf > ga else ("N" if gf == ga else "D"))
        if len(af) < 5 and (xh == ak or xa == ak):
            gf, ga = (hg, ag) if xh == ak else (ag, hg)
            af.append("V" if gf > ga else ("N" if gf == ga else "D"))
        if len(h2h) < 5 and {xh, xa} == {hk, ak}:
            h2h.append({"d": dt, "h": hr_n, "a": ar_n, "hg": hg, "ag": ag})
        if len(hf) >= 5 and len(af) >= 5 and len(h2h) >= 5: break
    h_g, a_g = goals.get(hk, empty), goals.get(ak, empty)
    h_t, a_t = recent_trends(hk, recs, goals.keys()), recent_trends(ak, recs, goals.keys())
    h_r, a_r = recent_matches(hk, recs, goals.keys(), 5), recent_matches(ak, recs, goals.keys(), 5)
    intel_obj = compute_intel(home, away, h_g, a_g, h_r, a_r, h_t, a_t, elo_map, league_rho)
    pick_obj = classify_pick(home, away, intel_obj, h_r, a_r, h_g, a_g)
    return {"home_form": hf, "away_form": af, "home_goals": h_g, "away_goals": a_g, "home_trends": h_t, "away_trends": a_t, "home_split": venue_stats(hk, recs, goals.keys(), "H"), "away_split": venue_stats(ak, recs, goals.keys(), "A"), "home_recent": h_r, "away_recent": a_r, "h2h": h2h, "intel": intel_obj, "pick": pick_obj}

ELO_ALIASES = {
    "real betis": "Betis", "rayo vallecano": "Rayo Vallecano", "atletico madrid": "Atletico",
    "ath madrid": "Atletico", "ath bilbao": "Bilbao", "athletic bilbao": "Bilbao",
    "man city": "Man City", "manchester city": "Man City", "man united": "Man United",
    "manchester united": "Man United", "nott'm forest": "Forest", "nottingham forest": "Forest",
    "newcastle": "Newcastle", "wolves": "Wolves", "tottenham": "Tottenham",
    "ein frankfurt": "Frankfurt", "eintracht frankfurt": "Frankfurt", "m'gladbach": "Gladbach",
    "borussia monchengladbach": "Gladbach", "bayer leverkusen": "Leverkusen",
    "bayern munich": "Bayern", "rb leipzig": "Leipzig", "paris sg": "Paris SG",
    "paris saint germain": "Paris SG", "inter": "Inter", "inter milan": "Inter",
    "ac milan": "Milan", "milan": "Milan", "as roma": "Roma", "sp lisbon": "Sporting",
    "sporting cp": "Sporting", "fc porto": "Porto", "sl benfica": "Benfica",
}

def fetch_club_elo(date_str=None):
    day = date_str or __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%d")
    for proto in ("https", "http"):
        try:
            req = urllib.request.Request(f"{proto}://api.clubelo.com/{day}", headers={"User-Agent": "QuantPitch/2.1"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                text = resp.read().decode("utf-8", errors="ignore")
            out = {}
            for row in csv.DictReader(io.StringIO(text)):
                c, e = (row.get("Club") or "").strip(), row.get("Elo")
                if c and e:
                    try: out[c] = float(e)
                    except ValueError: pass
            if len(out) > 100: return out
        except Exception:
            continue
    return {}

def lookup_elo(name, elo_map, default=1650.0):
    if not name or not elo_map: return default
    if name in elo_map: return elo_map[name]
    low = re.sub(r"[^a-z0-9' ]+", " ", "".join(c for c in unicodedata.normalize("NFKD", str(name)) if not unicodedata.combining(c)).lower()).strip()
    al = ELO_ALIASES.get(low)
    if al and al in elo_map: return elo_map[al]
    return elo_map.get(match_key(name, elo_map.keys()), default)

def estimate_league_rho(recs, sample_size=450):
    sub = recs[:sample_size]
    n = len(sub)
    if n < 40: return -0.08
    th = ta = c00 = c10 = c01 = c11 = 0
    for x in sub:
        _, _, _, _, hg, ag, _ = _rec_info(x, ())
        th += hg; ta += ag
        c00 += int(hg == 0 and ag == 0); c10 += int(hg == 1 and ag == 0)
        c01 += int(hg == 0 and ag == 1); c11 += int(hg == 1 and ag == 1)
    lam, mu = max(0.3, th / n), max(0.3, ta / n)
    p00 = math.exp(-(lam + mu))
    p10, p01, p11 = lam * p00, mu * p00, lam * mu * p00
    cells = [(c00/n, p00, -lam*mu), (c10/n, p10, mu), (c01/n, p01, lam), (c11/n, p11, -1.0)]
    den = sum(e * (c ** 2) for _, e, c in cells)
    if den <= 1e-9: return -0.08
    return round(max(-0.18, min(0.02, sum(c * (o - e) for o, e, c in cells) / den)), 3)

def _adj_ppm(recent, team_elo, elo_map):
    if not recent: return 1.5, 1.5
    raws, diffs = [], []
    for x in recent:
        pts = 3.0 if x["r"] == "V" else (1.0 if x["r"] == "N" else 0.0)
        raws.append(pts)
        opp_elo = lookup_elo(x.get("opp", ""), elo_map, 1650.0)
        adv = 55.0 if x.get("v") == "D" else -55.0
        s_exp = 1.0 / (1.0 + 10.0 ** (-(team_elo + adv - opp_elo) / 400.0))
        diffs.append((pts / 3.0) - s_exp)
    return round(sum(raws)/len(raws), 2), round(max(0.0, min(3.0, 1.5 + 1.5*(sum(diffs)/len(diffs)))), 2)

def compute_intel(home, away, hg, ag, hr, ar, ht, at, elo_map=None, rho=-0.08):
    he, ae = round(lookup_elo(home, elo_map)), round(lookup_elo(away, elo_map))
    hp, ha = _adj_ppm(hr, he, elo_map)
    ap, aa = _adj_ppm(ar, ae, elo_map)
    depth = min(30.0, (min(hg.get("m", 0), ag.get("m", 0)) / 25.0) * 30.0)
    tots = [x["gf"] + x["ga"] for x in (hr + ar)]
    if len(tots) >= 4:
        mt = sum(tots) / len(tots)
        std = math.sqrt(sum((t - mt) ** 2 for t in tots) / len(tots))
        var_p = max(8.0, min(40.0, 40.0 - max(0.0, std - 0.9) * 22.0))
    else:
        var_p = 20.0
    al_p = 15.0
    if ht.get("n") and at.get("n"):
        r25 = (ht["over25"] + at["over25"]) / (ht["n"] + at["n"])
        if r25 >= 0.7 or r25 <= 0.3: al_p += 8.0
    if abs(he - ae) >= 75 and ((he > ae and ha >= aa) or (ae > he and aa >= ha)): al_p += 7.0
    conf = int(round(max(25, min(96, depth + var_p + al_p))))
    lbl = "Élevée" if conf >= 72 else ("Modérée" if conf >= 52 else "Volatile")
    return {"home_elo": he, "away_elo": ae, "elo_diff": he - ae, "league_rho": rho, "home_ppm": hp, "home_adj_ppm": ha, "away_ppm": ap, "away_adj_ppm": aa, "confidence": conf, "conf_label": lbl}

def build_details(home, away, recs, goals, elo_map=None, league_rho=-0.08):
    empty = {"gf": 0, "ga": 0, "m": 0}
    hk, ak = match_key(home, goals.keys()), match_key(away, goals.keys())
    hf, af, h2h = [], [], []
    for x in recs:
        xh, xa, hr_n, ar_n, hg, ag, dt = _rec_info(x, goals.keys())
        if len(hf) < 5 and (xh == hk or xa == hk):
            gf, ga = (hg, ag) if xh == hk else (ag, hg)
            hf.append("V" if gf > ga else ("N" if gf == ga else "D"))
        if len(af) < 5 and (xh == ak or xa == ak):
            gf, ga = (hg, ag) if xh == ak else (ag, hg)
            af.append("V" if gf > ga else ("N" if gf == ga else "D"))
        if len(h2h) < 5 and {xh, xa} == {hk, ak}:
            h2h.append({"d": dt, "h": hr_n, "a": ar_n, "hg": hg, "ag": ag})
        if len(hf) >= 5 and len(af) >= 5 and len(h2h) >= 5: break
    h_g, a_g = goals.get(hk, empty), goals.get(ak, empty)
    h_t, a_t = recent_trends(hk, recs, goals.keys()), recent_trends(ak, recs, goals.keys())
    h_r, a_r = recent_matches(hk, recs, goals.keys(), 5), recent_matches(ak, recs, goals.keys(), 5)
    intel_obj = compute_intel(home, away, h_g, a_g, h_r, a_r, h_t, a_t, elo_map, league_rho)
    pick_obj = classify_pick(home, away, intel_obj, h_r, a_r, h_g, a_g)
    return {"home_form": hf, "away_form": af, "home_goals": h_g, "away_goals": a_g, "home_trends": h_t, "away_trends": a_t, "home_split": venue_stats(hk, recs, goals.keys(), "H"), "away_split": venue_stats(ak, recs, goals.keys(), "A"), "home_recent": h_r, "away_recent": a_r, "h2h": h2h, "intel": intel_obj, "pick": pick_obj}

def compute_csv_elo(recs, base=1650.0, k=20.0):
    elo = {}
    for x in reversed(recs or []):
        hk, ak, _, _, hg, ag, _ = _rec_info(x, elo.keys())
        if not hk or not ak:
            continue
        rh = elo.get(hk, base)
        ra = elo.get(ak, base)
        eh = 1.0 / (1.0 + 10.0 ** ((ra - rh - 55.0) / 400.0))
        sh = 1.0 if hg > ag else (0.5 if hg == ag else 0.0)
        elo[hk] = round(rh + k * (sh - eh), 1)
        elo[ak] = round(ra + k * ((1.0 - sh) - (1.0 - eh)), 1)
    return elo


def classify_pick(home, away, intel, home_recent, away_recent, h_goals, a_goals):
    conf = intel.get("confidence", 50)
    ediff = abs(intel.get("elo_diff", 0))
    n_h, n_a = len(home_recent or []), len(away_recent or [])
    mh = max(1, h_goals.get("played") or h_goals.get("m") or 0)
    ma = max(1, a_goals.get("played") or a_goals.get("m") or 0)
    hgf = h_goals.get("scored") if h_goals.get("scored") is not None else h_goals.get("gf", 0)
    hga = h_goals.get("conceded") if h_goals.get("conceded") is not None else h_goals.get("ga", 0)
    agf = a_goals.get("scored") if a_goals.get("scored") is not None else a_goals.get("gf", 0)
    aga = a_goals.get("conceded") if a_goals.get("conceded") is not None else a_goals.get("ga", 0)
    lh = (hgf / mh + aga / ma) / 2.0
    la = (agf / ma + hga / mh) / 2.0
    tot_l = lh + la

    reasons = []
    if n_h < 5 or n_a < 5:
        reasons.append(f"Historique incomplet ({n_h}/5, {n_a}/5)")
    if conf < 40:
        reasons.append(f"Fiabilité faible ({conf}/100)")

    if intel.get("elo_diff", 0) >= 85 and lh > la + 0.35:
        market = f"1 ({home})"
    elif intel.get("elo_diff", 0) <= -85 and la > lh + 0.35:
        market = f"2 ({away})"
    elif tot_l >= 2.85:
        market = "Over 2.5"
    elif tot_l <= 2.15:
        market = "Under 2.5"
    elif lh >= 1.25 and la >= 1.25:
        market = "BTTS Oui"
    else:
        market = "1X" if intel.get("elo_diff", 0) >= 0 else "X2"

    if reasons:
        status = "BLOCKED_PICK"
    elif conf >= 55 and (ediff >= 60 or tot_l >= 2.85 or tot_l <= 2.15):
        status = "LIVE_PICK"
    else:
        status = "WATCH_PICK"
        reasons.append(f"Signal modéré (conf. {conf}/100, écart Elo {ediff})")

    return {
        "pick_status": status,
        "recommended_market": market,
        "pick_reasons": reasons,
    }
