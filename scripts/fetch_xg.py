import csv
import datetime
import io
import json
import os
import re
import sys
import time
import urllib.error
import unicodedata
import urllib.request

OUT_PATH = "public/data/matches.json"
FD_API_KEY = os.environ.get("FOOTBALL_DATA_TOKEN", "").strip()

BASE_HEADERS = {
    "User-Agent": "QuantPitchPWA/1.4 (+https://github.com/hayththegit/quantpitch-pwa)",
    "Accept": "application/json, text/plain, */*",
}

# Compétitions ciblées :
# - fd_v4 : code compétition sur api.football-data.org/v4 (si FOOTBALL_DATA_TOKEN est présent)
# - fd_csv : code division sur football-data.co.uk (pour stats observées/estimées)
# - espn_slug : slug scoreboard ESPN en complément public
LEAGUES = [
    {"name": "Premier League",     "fd_v4": "PL",  "fd_csv": "E0",  "espn_slug": "eng.1"},
    {"name": "La Liga",             "fd_v4": "PD",  "fd_csv": "SP1", "espn_slug": "esp.1"},
    {"name": "Bundesliga",          "fd_v4": "BL1", "fd_csv": "D1",  "espn_slug": "ger.1"},
    {"name": "Serie A",             "fd_v4": "SA",  "fd_csv": "I1",  "espn_slug": "ita.1"},
    {"name": "Ligue 1",             "fd_v4": "FL1", "fd_csv": "F1",  "espn_slug": "fra.1"},
    {"name": "Eredivisie",          "fd_v4": "DED", "fd_csv": "N1",  "espn_slug": "ned.1"},
    {"name": "Liga Portugal",       "fd_v4": "PPL", "fd_csv": "P1",  "espn_slug": "por.1"},
    {"name": "Jupiler Pro League",  "fd_v4": None,  "fd_csv": "B1",  "espn_slug": "bel.1"},
    {"name": "Champions League",    "fd_v4": "CL",  "fd_csv": None,  "espn_slug": "uefa.champions"},
    {"name": "Europa League",       "fd_v4": "EL",  "fd_csv": None,  "espn_slug": "uefa.europa"},
    {"name": "Championship",         "fd_v4": "ELC", "fd_csv": "E1",  "espn_slug": "eng.2"},
    {"name": "Scottish Premiership", "fd_v4": None,  "fd_csv": "SC0", "espn_slug": "sco.1"},
    {"name": "Super Lig",            "fd_v4": None,  "fd_csv": "T1",  "espn_slug": "tur.1"},
    {"name": "Brasileirao Serie A",  "fd_v4": "BSA", "fd_csv": "BRA",  "espn_slug": "bra.1"},
    {"name": "Liga Profesional",     "fd_v4": None,  "fd_csv": "ARG",  "espn_slug": "arg.1"},
    {"name": "MLS",                  "fd_v4": None,  "fd_csv": "USA",  "espn_slug": "usa.1"},
    {"name": "Eliteserien",          "fd_v4": None,  "fd_csv": "NOR",  "espn_slug": "nor.1"},
    {"name": "Allsvenskan",          "fd_v4": None,  "fd_csv": "SWE",  "espn_slug": "swe.1"},
]

ALIASES = {
    "manunited": "manchesterunited",
    "manutd": "manchesterunited",
    "mancity": "manchestercity",
    "nottmforest": "nottinghamforest",
    "nottingham": "nottinghamforest",
    "wolves": "wolverhamptonwanderers",
    "newcastle": "newcastleunited",
    "tottenham": "tottenhamhotspur",
    "lafc": "losangelesfc",
    "spurs": "tottenhamhotspur",
    "brighton": "brightonhovealbion",
    "westham": "westhamunited",
    "athmadrid": "atleticomadrid",
    "atletico": "atleticomadrid",
    "athbilbao": "athleticclub",
    "athleticbilbao": "athleticclub",
    "sociedad": "realsociedad",
    "betis": "realbetis",
    "leverkusen": "bayerleverkusen",
    "dortmund": "borussiadortmund",
    "mgladbach": "borussiamonchengladbach",
    "einfrankfurt": "eintrachtfrankfurt",
    "inter": "internazionale",
    "intermilan": "internazionale",
    "milan": "acmilan",
    "parissg": "parissaintgermain",
    "psg": "parissaintgermain",
    "om": "olympiquedemarseille",
    "marseille": "olympiquedemarseille",
    "stetienne": "saintetienne",
    "spbraga": "sportingbraga",
    "sportinglisbon": "sportingcp",
    "parissaintgermain": "psg",
    "paris": "psg",
    "deportivoalaves": "alaves",
    "alaves": "alaves",
    "athleticbilbao": "athleticclub",
    "bilbao": "athleticclub",
    "atleticomadrid": "atleticomadrid",
    "atlmadrid": "atleticomadrid",

}


def norm_team(name: str) -> str:
    s = unicodedata.normalize("NFKD", (name or "")).encode("ascii", "ignore").decode("ascii").lower()
    for token in ("fc ", " fc", "cf ", " cf", "sc ", " sc", "ac ", " ac", "as ", " as", "rc ", "cd ", "ud ", "sd ", "deportivo ", "atletico ", "sporting ", "real "):
        s = s.replace(token, " ")
    s = "".join(ch for ch in s if ch.isalnum())
    return ALIASES.get(s, s)

def parse_iso_utc(raw_dt: str) -> str | None:
    if not raw_dt or not isinstance(raw_dt, str):
        return None
    s = raw_dt.strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        else:
            dt = dt.astimezone(datetime.timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None


def http_get_text(url: str, extra_headers: dict | None = None, timeout: int = 15) -> str:
    headers = dict(BASE_HEADERS)
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def season_codes() -> list[str]:
    now = datetime.datetime.now(datetime.timezone.utc)
    start_year = now.year if now.month >= 8 else now.year - 1
    prev_year = start_year - 1
    return [
        f"{str(start_year)[-2:]}{str(start_year + 1)[-2:]}",
        f"{str(prev_year)[-2:]}{str(prev_year + 1)[-2:]}",
    ]


def load_fd_csv_stats(div_code: str | None, codes: list[str]) -> tuple[dict, float, float]:
    default_lh, default_la = 1.50, 1.22
    if not div_code:
        return {}, default_lh, default_la

    raw_csv = ""
    urls = [f"https://www.football-data.co.uk/mmz4281/{sc}/{div_code}.csv" for sc in codes]
    if div_code in {"BRA", "ARG", "USA", "NOR", "SWE"}:
        urls = [f"https://www.football-data.co.uk/new/{div_code}.csv"] + urls
    for url in urls:
        try:
            txt = http_get_text(url, timeout=15)
            if ("HomeTeam" in txt and "AwayTeam" in txt) or ("Home,Away," in txt or ",Home,Away," in txt):
                raw_csv = txt
                break
        except Exception:
            continue

    if not raw_csv:
        return {}, default_lh, default_la

    raw_rows = list(csv.DictReader(io.StringIO(raw_csv)))
    cutoff = (datetime.date.today() - datetime.timedelta(days=450)).isoformat()
    rows = []
    for r in raw_rows:
        if "Home" in r and "HomeTeam" not in r:
            r["HomeTeam"] = r.get("Home", "")
            r["AwayTeam"] = r.get("Away", "")
            r["FTHG"] = r.get("HG", "")
            r["FTAG"] = r.get("AG", "")
            d_raw = (r.get("Date") or "").strip()
            if "/" in d_raw:
                pts = d_raw.split("/")
                if len(pts) == 3 and len(pts[2]) == 4:
                    iso_d = f"{pts[2]}-{pts[1].zfill(2)}-{pts[0].zfill(2)}"
                    if iso_d < cutoff:
                        continue
        rows.append(r)
    teams: dict[str, dict] = {}
    total_home_goals = 0.0
    total_away_goals = 0.0
    played_games = 0

    for row in rows:
        home_raw = (row.get("HomeTeam") or "").strip()
        away_raw = (row.get("AwayTeam") or "").strip()
        fthg = row.get("FTHG")
        ftag = row.get("FTAG")
        if not home_raw or not away_raw or fthg in (None, "") or ftag in (None, ""):
            continue
        try:
            hg = float(fthg)
            ag = float(ftag)
            hs = float(row.get("HS") or 11)
            hst = float(row.get("HST") or 4)
            as_ = float(row.get("AS") or 9)
            ast = float(row.get("AST") or 3)
        except ValueError:
            continue

        # Proxy statistique basé sur buts + tirs cadrés + tirs totaux (pas de vrais xG officiels)
        home_est = 0.45 * hg + 0.14 * hst + 0.03 * hs
        away_est = 0.45 * ag + 0.14 * ast + 0.03 * as_

        total_home_goals += hg
        total_away_goals += ag
        played_games += 1

        nh = norm_team(home_raw)
        na = norm_team(away_raw)
        for key in (nh, na):
            if key not in teams:
                teams[key] = {"h_est": 0.0, "h_est_a": 0.0, "h_n": 0, "a_est": 0.0, "a_est_a": 0.0, "a_n": 0}

        teams[nh]["h_est"] += home_est
        teams[nh]["h_est_a"] += away_est
        teams[nh]["h_n"] += 1

        teams[na]["a_est"] += away_est
        teams[na]["a_est_a"] += home_est
        teams[na]["a_n"] += 1

    lh = round(total_home_goals / played_games, 2) if played_games > 0 else default_lh
    la = round(total_away_goals / played_games, 2) if played_games > 0 else default_la

    prior = 3.0
    stats_pool = {}
    for key, val in teams.items():
        hn = val["h_n"]
        an = val["a_n"]
        stats_pool[key] = {
            "home_xg": round((val["h_est"] + prior * lh) / (hn + prior), 2),
            "home_xga": round((val["h_est_a"] + prior * la) / (hn + prior), 2),
            "away_xg": round((val["a_est"] + prior * la) / (an + prior), 2),
            "away_xga": round((val["a_est_a"] + prior * lh) / (an + prior), 2),
        }

    return stats_pool, lh, la



UNDERSTAT_SLUGS = {
    "Premier League": "EPL",
    "La Liga": "La_liga",
    "Bundesliga": "Bundesliga",
    "Serie A": "Serie_A",
    "Ligue 1": "Ligue_1",
}

def fetch_understat_pool(league_name: str, lh: float, la: float) -> dict:
    slug = UNDERSTAT_SLUGS.get(league_name)
    if not slug:
        return {}
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    season_yr = now_utc.year if now_utc.month >= 7 else now_utc.year - 1
    url = f"https://understat.com/league/{slug}/{season_yr}"
    try:
        html = http_get_text(url, timeout=14)
        m = re.search(r"teamsData\s*=\s*JSON\.parse\('([^']+)'\)", html)
        if not m:
            return {}
        decoded = m.group(1).encode("utf-8").decode("unicode_escape")
        teams_data = json.loads(decoded)
        pool = {}
        prior = 3.0
        for _, info in teams_data.items():
            title = info.get("title") or ""
            hist = info.get("history") or []
            if not title or not hist:
                continue
            h_xg = h_xga = a_xg = a_xga = 0.0
            hn = an = 0
            for g in hist:
                xg_v = float(g.get("xG") or 0.0)
                xga_v = float(g.get("xGA") or 0.0)
                if g.get("h_a") == "h":
                    h_xg += xg_v; h_xga += xga_v; hn += 1
                else:
                    a_xg += xg_v; a_xga += xga_v; an += 1
            k = norm_team(title)
            pool[k] = {
                "home_xg": round((h_xg + prior * lh) / (hn + prior), 2),
                "home_xga": round((h_xga + prior * la) / (hn + prior), 2),
                "away_xg": round((a_xg + prior * la) / (an + prior), 2),
                "away_xga": round((a_xga + prior * lh) / (an + prior), 2),
                "source": "understat",
            }
        if pool:
            print(f"[UNDERSTAT] {league_name}: {len(pool)} equipes xG chargees")
        return pool
    except Exception as exc:
        print(f"[WARN] Understat {league_name} indisponible (repli CSV): {exc}")
        return {}


def _find_in_pool(team_name: str, pool: dict):
    key = norm_team(team_name)
    entry = pool.get(key)
    if not entry and len(key) >= 5:
        for k, v in pool.items():
            if len(k) >= 5 and (key in k or k in key):
                return v
    return entry

def lookup_team_stats(team_name: str, pool: dict, lh: float, la: float, us_pool: dict = None) -> tuple[float, float, float, float, str]:
    us_entry = _find_in_pool(team_name, us_pool or {})
    csv_entry = _find_in_pool(team_name, pool)
    if us_entry and csv_entry:
        return (
            round(0.75 * us_entry["home_xg"] + 0.25 * csv_entry["home_xg"], 2),
            round(0.75 * us_entry["home_xga"] + 0.25 * csv_entry["home_xga"], 2),
            round(0.75 * us_entry["away_xg"] + 0.25 * csv_entry["away_xg"], 2),
            round(0.75 * us_entry["away_xga"] + 0.25 * csv_entry["away_xga"], 2),
            "understat_xg_hybrid",
        )
    if us_entry:
        return us_entry["home_xg"], us_entry["home_xga"], us_entry["away_xg"], us_entry["away_xga"], "understat_xg"
    if csv_entry:
        return csv_entry["home_xg"], csv_entry["home_xga"], csv_entry["away_xg"], csv_entry["away_xga"], "estimated_from_fd_csv"
    return lh, la, la, lh, "league_baseline"


def fetch_fd_v4_fixtures(comp_code: str, league_name: str, pool: dict, lh: float, la: float, us_pool: dict = None) -> list[dict]:
    if not FD_API_KEY or not comp_code:
        return []
    url = f"https://api.football-data.org/v4/competitions/{comp_code}/matches?status=SCHEDULED,TIMED"
    raw = http_get_text(url, extra_headers={"X-Auth-Token": FD_API_KEY}, timeout=15)
    payload = json.loads(raw)
    matches_raw = payload.get("matches") or []

    out = []
    for m in matches_raw:
        home = ((m.get("homeTeam") or {}).get("name") or (m.get("homeTeam") or {}).get("shortName") or "").strip()
        away = ((m.get("awayTeam") or {}).get("name") or (m.get("awayTeam") or {}).get("shortName") or "").strip()
        kickoff_utc = parse_iso_utc(m.get("utcDate") or "")
        if not home or not away or not kickoff_utc:
            continue

        h_xg, h_xga, _, _, m_h = lookup_team_stats(home, pool, lh, la, us_pool)
        _, _, a_xg, a_xga, m_a = lookup_team_stats(away, pool, lh, la, us_pool)
        st_mode = m_h if "understat" in m_h else m_a

        out.append({
            "id": f"fd4-{m.get('id') or f'{norm_team(home)}-{norm_team(away)}-{kickoff_utc[:10]}'}",
            "league": league_name,
            "kickoff_utc": kickoff_utc,
            "kickoff": kickoff_utc.replace("T", " ")[:-4],
            "status": m.get("status") or "SCHEDULED",
            "home": home,
            "away": away,
            "home_xg": h_xg,
            "home_xga": h_xga,
            "away_xg": a_xg,
            "away_xga": a_xga,
            "league_home": lh,
            "league_away": la,
            "fixture_source": "football-data.org v4",
            "stats_mode": st_mode,
        })
    return out


def fetch_espn_fixtures(slug: str, league_name: str, pool: dict, lh: float, la: float, us_pool: dict = None) -> list[dict]:
    if not slug:
        return []
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
    raw = http_get_text(url, timeout=15)
    payload = json.loads(raw)
    events = payload.get("events") or []

    out = []
    for ev in events:
        status_name = (((ev.get("status") or {}).get("type") or {}).get("name") or "").upper()
        if status_name in ("STATUS_FINAL", "STATUS_FULL_TIME", "STATUS_CANCELED", "STATUS_POSTPONED"):
            continue

        kickoff_utc = parse_iso_utc(ev.get("date") or "")
        competitions = ev.get("competitions") or []
        if not competitions or not kickoff_utc:
            continue

        competitors = (competitions[0] or {}).get("competitors") or []
        home = ""
        away = ""
        for comp in competitors:
            side = (comp.get("homeAway") or "").lower()
            team_obj = comp.get("team") or {}
            display_name = (team_obj.get("displayName") or team_obj.get("shortDisplayName") or "").strip()
            if side == "home":
                home = display_name
            elif side == "away":
                away = display_name

        if not home or not away:
            continue

        h_xg, h_xga, _, _, m_h = lookup_team_stats(home, pool, lh, la, us_pool)
        _, _, a_xg, a_xga, m_a = lookup_team_stats(away, pool, lh, la, us_pool)
        st_mode = m_h if "understat" in m_h else m_a

        out.append({
            "id": f"espn-{ev.get('id') or f'{norm_team(home)}-{norm_team(away)}-{kickoff_utc[:10]}'}",
            "league": league_name,
            "kickoff_utc": kickoff_utc,
            "kickoff": kickoff_utc.replace("T", " ")[:-4],
            "status": status_name or "SCHEDULED",
            "home": home,
            "away": away,
            "home_xg": h_xg,
            "home_xga": h_xga,
            "away_xg": a_xg,
            "away_xga": a_xga,
            "league_home": lh,
            "league_away": la,
            "fixture_source": "ESPN Scoreboard",
            "stats_mode": st_mode,
        })
    return out


def dedupe_key(match: dict) -> tuple:
    # Clé basée sur la date UTC (YYYY-MM-DD) et les deux équipes normalisées
    day_utc = (match.get("kickoff_utc") or "")[:10]
    return (day_utc, norm_team(match.get("home", "")), norm_team(match.get("away", "")))


def main() -> None:
    codes = season_codes()
    global_pool: dict = {}
    league_stats: dict[str, tuple[dict, float, float]] = {}

    for lg in LEAGUES:
        try:
            pool, lh, la = load_fd_csv_stats(lg["fd_csv"], codes)
            us_pool = fetch_understat_pool(lg['name'], lh, la)
            league_stats[lg["name"]] = (pool, lh, la)
            global_pool.update(pool)
            if lg["fd_csv"]:
                print(f"[CSV] {lg['name']} ({lg['fd_csv']}): {len(pool)} equipes (lh={lh}, la={la})")
            time.sleep(0.15)
        except Exception as exc:
            league_stats[lg["name"]] = ({}, 1.50, 1.22)
            print(f"[WARN] CSV {lg['name']}: {exc}")

    seen_keys: set[tuple] = set()
    all_matches: list[dict] = []
    per_league_counts: dict[str, int] = {lg["name"]: 0 for lg in LEAGUES}
    sources_used: set[str] = set()

    for lg in LEAGUES:
        name = lg["name"]
        pool, lh, la = league_stats.get(name, (global_pool, 1.50, 1.22))
        merged_pool = dict(global_pool)
        merged_pool.update(pool)

        league_added = 0

        if FD_API_KEY and lg["fd_v4"]:
            try:
                fd_fx = fetch_fd_v4_fixtures(lg["fd_v4"], name, merged_pool, lh, la)
                for m in fd_fx:
                    k = dedupe_key(m)
                    if k not in seen_keys:
                        seen_keys.add(k)
                        all_matches.append(m)
                        league_added += 1
                        sources_used.add("football-data.org v4")
                print(f"[FD-V4] {name}: {len(fd_fx)} recues, {league_added} ajoutes")
                time.sleep(1.2)  # Respecte le rythme de l'API gratuite football-data.org
            except urllib.error.HTTPError as exc:
                print(f"[WARN] FD-V4 {name}: HTTP {exc.code}")
            except Exception as exc:
                print(f"[WARN] FD-V4 {name}: {exc}")

        if lg["espn_slug"]:
            try:
                espn_fx = fetch_espn_fixtures(lg["espn_slug"], name, merged_pool, lh, la)
                espn_added = 0
                for m in espn_fx:
                    k = dedupe_key(m)
                    if k not in seen_keys:
                        seen_keys.add(k)
                        all_matches.append(m)
                        espn_added += 1
                        league_added += 1
                        sources_used.add("ESPN Scoreboard")
                print(f"[ESPN] {name}: {len(espn_fx)} recues, +{espn_added} uniques")
                time.sleep(0.25)
            except Exception as exc:
                print(f"[WARN] ESPN {name}: {exc}")

        per_league_counts[name] = league_added

    if not all_matches:
        print("[ERR] Aucune rencontre valide recuperee. public/data/matches.json est conserve intact.")
        sys.exit(1)

    all_matches.sort(key=lambda item: (item["kickoff_utc"], item["league"], item["home"]))

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    output_payload = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": " + ".join(sorted(sources_used)) + " + Football-Data.co.uk CSV",
        "stats_disclaimer": "Indicateurs estimes (buts/tirs), pas des donnees xG officielles.",
        "competitions_summary": per_league_counts,
        "matches": all_matches,
    }

    try:
        from match_details import load_history, build_details, fetch_club_elo, estimate_league_rho, compute_csv_elo, fetch_club_elo, estimate_league_rho, compute_csv_elo
    except ImportError:
        from scripts.match_details import load_history, build_details, fetch_club_elo, estimate_league_rho, compute_csv_elo, fetch_club_elo, estimate_league_rho, compute_csv_elo

    div_codes = {
        "Premier League": "E0", "La Liga": "SP1", "Bundesliga": "D1",
        "Serie A": "I1", "Ligue 1": "F1", "Eredivisie": "N1",
        "Liga Portugal": "P1", "Jupiler Pro League": "B1",
        "Championship": "E1", "Scottish Premiership": "SC0", "Super Lig": "T1",
    }
    hist_cache = {lg: load_history(c, ["2627", "2526", "2425"]) for lg, c in div_codes.items()}

    new_div_codes = {
        "Brasileirao Serie A": "BRA",
        "Liga Profesional": "ARG",
        "MLS": "USA",
        "Eliteserien": "NOR",
        "Allsvenskan": "SWE",
    }
    import csv as _csv, io as _io, datetime as _dt
    from match_details import norm as _norm, parse_dt as _parse_dt

    for lg, code in new_div_codes.items():
        url = f"https://www.football-data.co.uk/new/{code}.csv"
        try:
            txt = http_get_text(url, timeout=15)
            if not txt or not txt.strip():
                print(f"[WARN] /new/{code}.csv ({lg}): contenu vide")
                continue
            reader = _csv.DictReader(_io.StringIO(txt))
            cols = set(reader.fieldnames or [])
            has_home = "Home" in cols or "HomeTeam" in cols
            has_away = "Away" in cols or "AwayTeam" in cols
            has_hg = "HG" in cols or "FTHG" in cols
            has_ag = "AG" in cols or "FTAG" in cols
            if not (has_home and has_away and has_hg and has_ag):
                print(f"[WARN] /new/{code}.csv ({lg}): colonnes attendues absentes ({sorted(cols)[:8]})")
                continue

            goals = {}
            for r in reader:
                h = (r.get("Home") or r.get("HomeTeam") or "").strip()
                a = (r.get("Away") or r.get("AwayTeam") or "").strip()
                hg = r.get("HG") if r.get("HG") not in (None, "") else r.get("FTHG")
                ag = r.get("AG") if r.get("AG") not in (None, "") else r.get("FTAG")
                if not h or not a or hg in (None, "") or ag in (None, ""):
                    continue
                try:
                    ih, ia = int(float(hg)), int(float(ag))
                except ValueError:
                    continue
                nh, na = _norm(h), _norm(a)
                for k, s, c in ((nh, ih, ia), (na, ia, ih)):
                    g = goals.setdefault(k, {"played": 0, "scored": 0, "conceded": 0})
                    g["played"] += 1; g["scored"] += s; g["conceded"] += c
                d_raw = r.get("Date") or r.get("date") or ""
                dt_parsed = _parse_dt(d_raw) if d_raw else _dt.date(1970, 1, 1)
                if dt_parsed < _dt.date(2024, 1, 1):
                    continue
                rec = {
                    "d": dt_parsed,
                    "h": h, "a": a, "nh": nh, "na": na,
                    "score": f"{ih}-{ia}", "ih": ih, "ia": ia,
                }
                rec["date"] = rec["d"].isoformat()
                goals.setdefault("_records", []).append(rec)

            recs = sorted(goals.pop("_records", []), key=lambda x: x["d"], reverse=True)
            if recs:
                hist_cache[lg] = (recs, goals)
            else:
                print(f"[WARN] /new/{code}.csv ({lg}): aucune ligne valide exploitable")
        except Exception as exc:
            print(f"[WARN] /new/{code}.csv ({lg}) indisponible: {exc}")
    _elo_map, _rho_map, _csv_elo = fetch_club_elo(), {}, {}
    q_counts = {"full": 0, "partial": 0, "missing": 0}
    for m in all_matches:
        recs, goals = hist_cache.get(m.get("league"), ([], {}))
        lg = m.get("league")
        elo_src = _elo_map if _elo_map else _csv_elo.setdefault(lg, compute_csv_elo(recs))
        try:
            det = build_details(
                m.get("home", ""),
                m.get("away", ""),
                recs,
                goals,
                elo_src,
                _rho_map.setdefault(lg, estimate_league_rho(recs)),
            )
            m["details"] = det
            ediff = ((det or {}).get("intel") or {}).get("elo_diff")
            if isinstance(ediff, (int, float)) and ediff != 0:
                elo_factor = max(0.78, min(1.28, 10.0 ** (ediff / 800.0)))
                m["home_xg"] = round(max(0.25, float(m["home_xg"]) * (0.75 + 0.25 * elo_factor)), 2)
                m["away_xg"] = round(max(0.25, float(m["away_xg"]) * (0.75 + 0.25 / elo_factor)), 2)
            ediff = ((det or {}).get("intel") or {}).get("elo_diff")
            if isinstance(ediff, (int, float)) and ediff != 0:
                elo_factor = max(0.78, min(1.28, 10.0 ** (ediff / 800.0)))
                m["home_xg"] = round(max(0.25, float(m["home_xg"]) * (0.75 + 0.25 * elo_factor)), 2)
                m["away_xg"] = round(max(0.25, float(m["away_xg"]) * (0.75 + 0.25 / elo_factor)), 2)
            h_cnt = len((det or {}).get("home_recent") or [])
            a_cnt = len((det or {}).get("away_recent") or [])
            if h_cnt > 0 and a_cnt > 0:
                q = "full"
            elif h_cnt > 0 or a_cnt > 0:
                q = "partial"
            else:
                q = "missing"
            m["data_quality"] = q
            q_counts[q] += 1
        except Exception as exc:
            m["details"] = {}
            m["data_quality"] = "missing"
            q_counts["missing"] += 1
            print(f"[WARN] build_details fail sur {m.get('id')} ({m.get('home')} vs {m.get('away')}): {exc}")
    print(f"[QUALITY] full={q_counts['full']} | partial={q_counts['partial']} | missing={q_counts['missing']}")
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output_payload, f, indent=2, ensure_ascii=False)

    print(f"[DONE] {len(all_matches)} matchs valides ecrits dans {OUT_PATH}.")


if __name__ == "__main__":
    main()
