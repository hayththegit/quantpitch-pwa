import json, datetime

data = {
    "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "source": "QuantPitch Automated Feed",
    "matches": [
        {"league": "La Liga", "home": "Real Madrid", "away": "FC Barcelone", "home_xg": 2.15, "home_xga": 0.92, "away_xg": 1.88, "away_xga": 1.10, "league_home": 1.52, "league_away": 1.21},
        {"league": "Premier League", "home": "Arsenal", "away": "Liverpool", "home_xg": 2.04, "home_xga": 0.85, "away_xg": 1.96, "away_xga": 0.98, "league_home": 1.60, "league_away": 1.32},
        {"league": "Botola Pro", "home": "Raja CA", "away": "Wydad AC", "home_xg": 1.48, "home_xga": 0.78, "away_xg": 1.25, "away_xga": 0.88, "league_home": 1.30, "league_away": 0.98}
    ]
}
with open("public/data/matches.json", "w", encoding="utf-8") as out:
    json.dump(data, out, indent=2, ensure_ascii=False)
print("matches.json genere avec succes")
