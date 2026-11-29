import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import unicodedata
import urllib.request

MATCHES_PATH = "public/data/matches.json"
HISTORY_PATH = "public/data/picks_history.json"
SETTLE_PATH = "public/data/settlement.json"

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


def load_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def normalize_team_name(name):
    value = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").lower()
    value = "".join(ch for ch in value if ch.isalnum())
    aliases = {
        "psg": "parissaintgermain", "parissg": "parissaintgermain",
        "manutd": "manchesterunited", "manunited": "manchesterunited",
        "mancity": "manchestercity", "internazionale": "inter", "intermilan": "inter",
    }
    return aliases.get(value, value)


def fetch_final_scores(request_pairs):
    def fetch_one(league, day):
        code = ESPN_LEAGUES.get(league)
        if not code:
            return {}

        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{code}/scoreboard?dates={day}"
        results = {}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            for ev in payload.get("events", []):
                comp = (ev.get("competitions") or [{}])[0]
                state = ((comp.get("status") or {}).get("type") or {}).get("state", "")
                if state != "post":
                    continue
                teams = comp.get("competitors") or []
                h_obj = next((t for t in teams if t.get("homeAway") == "home"), None)
                a_obj = next((t for t in teams if t.get("homeAway") == "away"), None)
                if not h_obj or not a_obj:
                    continue
                h_name = (h_obj.get("team") or {}).get("displayName", "")
                a_name = (a_obj.get("team") or {}).get("displayName", "")
                h_goals = int(h_obj.get("score", 0))
                a_goals = int(a_obj.get("score", 0))
                event_day = (ev.get("date") or "")[:10]
                key = "{}|{}|{}".format(event_day, normalize_team_name(h_name), normalize_team_name(a_name))
                results[key] = {"home_goals": h_goals, "away_goals": a_goals}
        except Exception:
            return {}
        return results

    pairs = sorted({
        (str(league).strip(), str(day))
        for league, day in request_pairs
        if str(league).strip() in ESPN_LEAGUES
    })
    if not pairs:
        return {}

    print(f"[SETTLE] Requêtes ciblées: {len(pairs)}")
    results = {}
    with ThreadPoolExecutor(max_workers=min(8, len(pairs))) as executor:
        futures = [executor.submit(fetch_one, league, day) for league, day in pairs]
        for future in as_completed(futures):
            try:
                results.update(future.result())
            except Exception:
                continue
    return results


def evaluate_market(market, hg, ag):
    tot = hg + ag
    label = str(market or "").strip().lower()
    if label.startswith("1 (") or label in ("1", "victoire domicile"):
        return hg > ag
    if label.startswith("2 (") or label in ("2", "victoire extérieur", "victoire exterieur"):
        return ag > hg
    if label in ("1x", "double chance 1x"):
        return hg >= ag
    if label in ("x2", "double chance x2"):
        return ag >= hg
    if label in ("over 2.5", "over 2.5 buts"):
        return tot >= 3
    if label in ("under 2.5", "under 2.5 buts"):
        return tot <= 2
    if label in ("btts oui", "btts oui (gg)"):
        return hg >= 1 and ag >= 1
    if label in ("btts non", "btts non (ng)"):
        return hg == 0 or ag == 0
    return None


def main():
    current = load_json(MATCHES_PATH, {"matches": []}).get("matches", [])
    history_payload = load_json(HISTORY_PATH, {"items": {}})
    history = history_payload.get("items", {}) if isinstance(history_payload, dict) else {}
    history = {
        "{}|{}|{}".format(item.get("day", ""), normalize_team_name(item.get("home", "")), normalize_team_name(item.get("away", ""))): item
        for item in history.values()
    }

    # 1. Enregistrer les picks du jour dans l'historique persistant
    for m in current:
        det = m.get("details") or {}
        pk = det.get("pick") or {}
        status = pk.get("pick_status")
        if status not in ("LIVE_PICK", "WATCH_PICK"):
            continue
        day = (m.get("kickoff_utc") or "")[:10]
        h, a = m.get("home", ""), m.get("away", "")
        key = "{}|{}|{}".format(day, normalize_team_name(h), normalize_team_name(a))
        dq = m.get("data_quality")
        if dq not in ("full", "partial", "missing"):
            h_cnt = len(det.get("home_recent") or [])
            a_cnt = len(det.get("away_recent") or [])
            dq = "full" if (h_cnt > 0 and a_cnt > 0) else ("partial" if (h_cnt > 0 or a_cnt > 0) else "missing")
        if key not in history:
            history[key] = {
                "day": day,
                "league": m.get("league", ""),
                "home": h,
                "away": a,
                "status": status,
                "market": pk.get("recommended_market", ""),
                "confidence": (det.get("intel") or {}).get("confidence", 50),
                "data_quality": dq,
                "settled": False,
                "won": None,
                "score": None,
            }
        elif not history[key].get("data_quality"):
            history[key]["data_quality"] = dq

    # Interroger uniquement la ligue et la date des picks non soldés qui ont déjà eu lieu.
    # Les matchs futurs ne peuvent pas avoir de score final et ne doivent pas déclencher d'appels réseau.
    today = datetime.datetime.now(datetime.timezone.utc).date()
    requests = set()
    for item in history.values():
        if item.get("settled"):
            continue
        try:
            pending_day = datetime.date.fromisoformat(str(item.get("day", ""))[:10])
        except ValueError:
            continue
        if pending_day > today:
            continue
        league = str(item.get("league", "")).strip()
        if league in ESPN_LEAGUES:
            requests.add((league, pending_day.strftime("%Y%m%d")))
    finals = fetch_final_scores(requests)

    for key, item in history.items():
        if item.get("settled"):
            continue
        sc = finals.get(key)
        if not sc:
            continue
        won = evaluate_market(item["market"], sc["home_goals"], sc["away_goals"])
        if won is not None:
            item["settled"] = True
            item["won"] = won
            item["score"] = f"{sc['home_goals']}-{sc['away_goals']}"

    items_list = sorted(history.values(), key=lambda x: (x["day"], x["league"], x["home"]), reverse=True)
    settled_all = [x for x in items_list if x["settled"]]
    settled_live = [x for x in settled_all if x["status"] == "LIVE_PICK"]

    summary = {
        "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_tracked": len(items_list),
        "total_settled": len(settled_all),
        "wins_all": sum(1 for x in settled_all if x["won"]),
        "winrate_all": round(100 * sum(1 for x in settled_all if x["won"]) / len(settled_all), 1) if settled_all else 0.0,
        "live_settled": len(settled_live),
        "wins_live": sum(1 for x in settled_live if x["won"]),
        "winrate_live": round(100 * sum(1 for x in settled_live if x["won"]) / len(settled_live), 1) if settled_live else 0.0,
        "settled_full": sum(1 for x in settled_all if x.get("data_quality") == "full"),
        "wins_full": sum(1 for x in settled_all if x.get("data_quality") == "full" and x["won"]),
        "winrate_full": round(
            100 * sum(1 for x in settled_all if x.get("data_quality") == "full" and x["won"])
            / sum(1 for x in settled_all if x.get("data_quality") == "full"),
            1,
        ) if any(x.get("data_quality") == "full" for x in settled_all) else 0.0,
        "by_quality": {
            q: {
                "tracked": sum(1 for x in items_list if (x.get("data_quality") or "missing") == q),
                "settled": sum(1 for x in settled_all if (x.get("data_quality") or "missing") == q),
                "wins": sum(1 for x in settled_all if (x.get("data_quality") or "missing") == q and x["won"]),
                "winrate": round(
                    100 * sum(1 for x in settled_all if (x.get("data_quality") or "missing") == q and x["won"])
                    / sum(1 for x in settled_all if (x.get("data_quality") or "missing") == q),
                    1,
                ) if any((x.get("data_quality") or "missing") == q for x in settled_all) else 0.0,
            }
            for q in ("full", "partial", "missing")
        },
        "recent_settled": settled_all[:20],
    }

    save_json(HISTORY_PATH, {"items": history})
    save_json(SETTLE_PATH, summary)
    print(f"[SETTLE] Suivis: {summary['total_tracked']} | Soldés: {summary['total_settled']} | Winrate LIVE: {summary['winrate_live']}%")


if __name__ == "__main__":
    main()
