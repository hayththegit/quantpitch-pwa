import csv
import datetime
import io
import math
import re
import unicodedata
import urllib.request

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
    if raw is None or str(raw).strip() == "":
        return None
    value = str(raw).strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None

EXTRA_DIVS = {"BRA", "ARG", "USA", "NOR", "SWE"}

def load_history_with_metadata(div_code, seasons):
    metadata = {
        "source": "Football-Data.co.uk",
        "division": div_code,
        "urls_attempted": [],
        "urls_succeeded": [],
        "rows_received": 0,
        "valid_matches": 0,
        "invalid_dates": 0,
        "invalid_scores": 0,
        "status": "unavailable",
    }
    if not div_code:
        metadata["status"] = "not_configured"
        return [], {}, metadata

    urls = (
        [f"https://www.football-data.co.uk/new/{div_code}.csv"]
        if div_code in EXTRA_DIVS
        else [f"https://www.football-data.co.uk/mmz4281/{season}/{div_code}.csv" for season in seasons]
    )
    rows = []
    for url in urls:
        metadata["urls_attempted"].append(url)
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "QuantPitchPWA/2.0"})
            with urllib.request.urlopen(request, timeout=15) as response:
                raw = response.read().decode("utf-8", "replace")
            if raw.strip():
                reader = csv.DictReader(io.StringIO(raw))
                columns = set(reader.fieldnames or [])
                has_home = "HomeTeam" in columns or "Home" in columns
                has_away = "AwayTeam" in columns or "Away" in columns
                has_home_goals = "FTHG" in columns or "HG" in columns
                has_away_goals = "FTAG" in columns or "AG" in columns
                if has_home and has_away and has_home_goals and has_away_goals:
                    rows.extend(reader)
                    metadata["urls_succeeded"].append(url)
                else:
                    metadata.setdefault("schema_mismatches", []).append(url)
        except Exception as exc:
            metadata.setdefault("errors", []).append(type(exc).__name__)

    metadata["rows_received"] = len(rows)
    goals = {}
    records = []
    cutoff_date = datetime.date(2024, 1, 1)
    for row in rows:
        match_date = parse_dt(row.get("Date"))
        if match_date is None:
            metadata["invalid_dates"] += 1
            continue
        if match_date < cutoff_date:
            continue
        home = (row.get("HomeTeam") or row.get("Home") or "").strip()
        away = (row.get("AwayTeam") or row.get("Away") or "").strip()
        home_goals = row.get("FTHG") if row.get("FTHG") not in (None, "") else row.get("HG")
        away_goals = row.get("FTAG") if row.get("FTAG") not in (None, "") else row.get("AG")
        if not home or not away or home_goals in (None, "") or away_goals in (None, ""):
            metadata["invalid_scores"] += 1
            continue
        try:
            home_value, away_value = float(home_goals), float(away_goals)
            if not math.isfinite(home_value) or not math.isfinite(away_value):
                metadata["invalid_scores"] += 1
                continue
            if home_value < 0 or away_value < 0 or not home_value.is_integer() or not away_value.is_integer():
                metadata["invalid_scores"] += 1
                continue
            home_score, away_score = int(home_value), int(away_value)
        except (TypeError, ValueError):
            metadata["invalid_scores"] += 1
            continue

        home_key, away_key = norm(home), norm(away)
        for key, scored, conceded in ((home_key, home_score, away_score), (away_key, away_score, home_score)):
            totals = goals.setdefault(key, {"played": 0, "scored": 0, "conceded": 0})
            totals["played"] += 1
            totals["scored"] += scored
            totals["conceded"] += conceded
        record = {
            "d": match_date, "h": home, "a": away, "nh": home_key, "na": away_key,
            "score": f"{home_score}-{away_score}", "ih": home_score, "ia": away_score,
            "date": match_date.isoformat(),
        }
        records.append(record)

    records.sort(key=lambda item: item["d"], reverse=True)
    metadata["valid_matches"] = len(records)
    if records:
        metadata["status"] = "available"
    elif metadata.get("schema_mismatches"):
        metadata["status"] = "schema_mismatch"
    elif metadata["rows_received"] or metadata["urls_succeeded"]:
        metadata["status"] = "no_valid_matches"
    else:
        metadata["status"] = "unavailable"
    return records, goals, metadata


def load_history(div_code, seasons):
    records, goals, _ = load_history_with_metadata(div_code, seasons)
    return records, goals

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
    fuzzy_matches = [candidate for candidate in pool if len(candidate) >= 4 and (candidate in k or k in candidate)]
    if len(fuzzy_matches) == 1:
        return fuzzy_matches[0]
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
    for key in keys:
        if key in d and d[key] not in (None, ""):
            try:
                value = float(d[key])
                if math.isfinite(value) and value >= 0 and value.is_integer():
                    return int(value)
            except (ValueError, TypeError):
                continue
    return None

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
    if hg is None or ag is None:
        for key in ("s", "score", "res", "ft", "result"):
            match = re.match(r"^\s*(\d+)\s*[-:]\s*(\d+)\s*$", str(x.get(key) or ""))
            if match:
                hg, ag = int(match.group(1)), int(match.group(2))
                break
    return hk, ak, h_raw, a_raw, hg, ag, dt

def venue_stats(team_key, recs, pool, side):
    form, gf_tot, ga_tot, m_tot, o25, btts = [], 0, 0, 0, 0, 0
    for x in recs:
        hk, ak, _, _, hg, ag, _ = _rec_info(x, pool)
        if hg is None or ag is None:
            continue
        if (side == "H" and hk != team_key) or (side == "A" and ak != team_key):
            continue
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
        if hg is None or ag is None:
            continue
        if hk == team_key:
            opp, v, gf, ga = a_raw, "D", hg, ag
        elif ak == team_key:
            opp, v, gf, ga = h_raw, "E", ag, hg
        else:
            continue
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
            with urllib.request.urlopen(req, timeout=2) as resp:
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

def lookup_elo(name, elo_map, default=None):
    if not name or not elo_map:
        return default
    if name in elo_map:
        return elo_map[name]
    low = re.sub(r"[^a-z0-9' ]+", " ", "".join(ch for ch in unicodedata.normalize("NFKD", str(name)) if not unicodedata.combining(ch)).lower()).strip()
    alias = ELO_ALIASES.get(low)
    if alias and alias in elo_map:
        return elo_map[alias]
    return elo_map.get(match_key(name, elo_map.keys()), default)

def estimate_league_rho(recs, sample_size=450):
    valid = []
    for record in (recs or [])[:sample_size]:
        _, _, _, _, hg, ag, _ = _rec_info(record, ())
        if hg is None or ag is None:
            continue
        valid.append((hg, ag))
    n = len(valid)
    if n < 40:
        return None

    total_home = sum(home for home, _ in valid)
    total_away = sum(away for _, away in valid)
    c00 = sum(home == 0 and away == 0 for home, away in valid)
    c10 = sum(home == 1 and away == 0 for home, away in valid)
    c01 = sum(home == 0 and away == 1 for home, away in valid)
    c11 = sum(home == 1 and away == 1 for home, away in valid)
    lam, mu = max(0.3, total_home / n), max(0.3, total_away / n)
    p00 = math.exp(-(lam + mu))
    p10, p01, p11 = lam * p00, mu * p00, lam * mu * p00
    cells = [(c00 / n, p00, -lam * mu), (c10 / n, p10, mu), (c01 / n, p01, lam), (c11 / n, p11, -1.0)]
    denominator = sum(expected * (coefficient ** 2) for _, expected, coefficient in cells)
    if denominator <= 1e-9:
        return None
    estimate = sum(coefficient * (observed - expected) for observed, expected, coefficient in cells) / denominator
    return round(max(-0.18, min(0.02, estimate)), 3)

def _adj_ppm(recent, team_elo, elo_map):
    if not recent:
        return None, None
    points = [3.0 if item["r"] == "V" else (1.0 if item["r"] == "N" else 0.0) for item in recent]
    raw_ppm = round(sum(points) / len(points), 2)
    if team_elo is None:
        return raw_ppm, None

    differences = []
    for item, pts in zip(recent, points):
        opponent_elo = lookup_elo(item.get("opp", ""), elo_map, None)
        if opponent_elo is None:
            continue
        advantage = 55.0 if item.get("v") == "D" else -55.0
        expected_score = 1.0 / (1.0 + 10.0 ** (-(team_elo + advantage - opponent_elo) / 400.0))
        differences.append((pts / 3.0) - expected_score)
    if not differences:
        return raw_ppm, None
    adjusted = max(0.0, min(3.0, 1.5 + 1.5 * (sum(differences) / len(differences))))
    return raw_ppm, round(adjusted, 2)

def compute_intel(home, away, hg, ag, hr, ar, ht, at, elo_map=None, rho=None):
    home_elo_raw = lookup_elo(home, elo_map, None)
    away_elo_raw = lookup_elo(away, elo_map, None)
    home_elo = round(home_elo_raw) if home_elo_raw is not None else None
    away_elo = round(away_elo_raw) if away_elo_raw is not None else None
    elo_diff = home_elo - away_elo if home_elo is not None and away_elo is not None else None
    home_ppm, home_adj_ppm = _adj_ppm(hr, home_elo, elo_map)
    away_ppm, away_adj_ppm = _adj_ppm(ar, away_elo, elo_map)

    played_home = hg.get("m", 0) or 0
    played_away = ag.get("m", 0) or 0
    depth = min(30.0, (min(played_home, played_away) / 25.0) * 30.0)
    totals = [item["gf"] + item["ga"] for item in (hr or []) + (ar or []) if item.get("gf") is not None and item.get("ga") is not None]
    if len(totals) >= 4:
        mean_total = sum(totals) / len(totals)
        std_total = math.sqrt(sum((value - mean_total) ** 2 for value in totals) / len(totals))
        variance_component = max(8.0, min(40.0, 40.0 - max(0.0, std_total - 0.9) * 22.0))
    else:
        variance_component = 20.0

    alignment_component = 15.0
    if ht.get("n") and at.get("n"):
        over25_rate = (ht["over25"] + at["over25"]) / (ht["n"] + at["n"])
        if over25_rate >= 0.7 or over25_rate <= 0.3:
            alignment_component += 8.0
    if elo_diff is not None and home_adj_ppm is not None and away_adj_ppm is not None:
        if abs(elo_diff) >= 75 and ((elo_diff > 0 and home_adj_ppm >= away_adj_ppm) or (elo_diff < 0 and away_adj_ppm >= home_adj_ppm)):
            alignment_component += 7.0

    has_history = bool(hr or ar)
    confidence = int(round(max(25, min(96, depth + variance_component + alignment_component)))) if has_history else None
    label = ("Élevée" if confidence >= 72 else ("Modérée" if confidence >= 52 else "Volatile")) if confidence is not None else None
    return {
        "home_elo": home_elo,
        "away_elo": away_elo,
        "elo_diff": elo_diff,
        "league_rho": rho,
        "home_ppm": home_ppm,
        "home_adj_ppm": home_adj_ppm,
        "away_ppm": away_ppm,
        "away_adj_ppm": away_adj_ppm,
        "confidence": confidence,
        "conf_label": label,
    }

def build_details(home, away, recs, goals, elo_map=None, league_rho=None):
    empty = {"gf": 0, "ga": 0, "m": 0}
    hk, ak = match_key(home, goals.keys()), match_key(away, goals.keys())
    hf, af, h2h = [], [], []
    for x in recs:
        xh, xa, hr_n, ar_n, hg, ag, dt = _rec_info(x, goals.keys())
        if hg is None or ag is None:
            continue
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
    return {"home_form": hf, "away_form": af, "home_goals": h_g, "away_goals": a_g, "home_trends": h_t, "away_trends": a_t, "home_split": venue_stats(hk, recs, goals.keys(), "H"), "away_split": venue_stats(ak, recs, goals.keys(), "A"), "home_recent": h_r, "away_recent": a_r, "h2h": h2h, "intel": intel_obj}

def compute_csv_elo(recs, base=1650.0, k=20.0):
    elo = {}
    for x in reversed(recs or []):
        hk, ak, _, _, hg, ag, _ = _rec_info(x, elo.keys())
        if not hk or not ak or hg is None or ag is None:
            continue
        rh = elo.get(hk, base)
        ra = elo.get(ak, base)
        eh = 1.0 / (1.0 + 10.0 ** ((ra - rh - 55.0) / 400.0))
        sh = 1.0 if hg > ag else (0.5 if hg == ag else 0.0)
        elo[hk] = round(rh + k * (sh - eh), 1)
        elo[ak] = round(ra + k * ((1.0 - sh) - (1.0 - eh)), 1)
    return elo

