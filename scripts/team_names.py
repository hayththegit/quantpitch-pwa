"""Canonical club-name keys shared by the data collectors.

Rules:
- Every alias points to a canonical key; a canonical key is never itself an
  alias of something else (no chains, no cycles). This is checked at import.
- Club-identifying words (real, atletico, sporting, deportivo, paris...) are
  never stripped: they distinguish clubs such as Real Madrid / Atletico Madrid
  or Paris Saint-Germain / Paris FC.
- Only generic legal-form words (FC, CF, AFC...) are dropped, and only as whole
  words.
"""

import re
import unicodedata

# canonical key -> spellings seen in football-data.org v4, Football-Data.co.uk
# CSV files, ESPN and Understat.
CANONICAL_VARIANTS = {
    # England
    "manchesterunited": ["Man United", "Man Utd", "Manchester Utd"],
    "manchestercity": ["Man City"],
    "nottinghamforest": ["Nott'm Forest", "Nottingham", "Nottm Forest"],
    "wolverhamptonwanderers": ["Wolves", "Wolverhampton"],
    "newcastleunited": ["Newcastle"],
    "tottenhamhotspur": ["Tottenham", "Spurs"],
    "brightonhovealbion": ["Brighton", "Brighton and Hove Albion"],
    "westhamunited": ["West Ham"],
    "losangelesfc": ["LAFC"],
    # Spain
    "realmadrid": ["Real Madrid CF"],
    "atleticomadrid": ["Club Atletico de Madrid", "Atletico de Madrid", "Ath Madrid",
                       "Atl Madrid"],
    "athleticclub": ["Athletic Bilbao", "Ath Bilbao", "Bilbao"],
    "realsociedad": ["Real Sociedad de Futbol", "Sociedad"],
    "realbetis": ["Real Betis Balompie", "Betis"],
    "celtavigo": ["RC Celta de Vigo", "Celta de Vigo", "Celta"],
    "rayovallecano": ["Rayo Vallecano de Madrid", "Vallecano"],
    "espanyol": ["RCD Espanyol de Barcelona", "Espanol"],
    "alaves": ["Deportivo Alaves"],
    "osasuna": ["CA Osasuna"],
    "mallorca": ["RCD Mallorca"],
    # Germany
    "bayernmunich": ["FC Bayern Munchen", "Bayern Munchen", "Bayern"],
    "bayerleverkusen": ["Bayer 04 Leverkusen", "Leverkusen"],
    "borussiadortmund": ["Dortmund", "BVB"],
    "borussiamonchengladbach": ["Borussia M.Gladbach", "M'gladbach", "Monchengladbach"],
    "eintrachtfrankfurt": ["Ein Frankfurt"],
    "rbleipzig": ["RasenBallsport Leipzig", "Leipzig"],
    "koln": ["1. FC Koln", "FC Cologne", "Cologne"],
    # Italy
    "internazionale": ["FC Internazionale Milano", "Inter", "Inter Milan"],
    "acmilan": ["AC Milan", "Milan"],
    "como": ["Como 1907"],
    "pisa": ["AC Pisa 1909"],
    # France
    "parissaintgermain": ["Paris SG", "PSG"],
    "parisfc": ["Paris FC"],
    "olympiquedemarseille": ["Marseille", "OM"],
    "lyon": ["Olympique Lyonnais"],
    "rennes": ["Stade Rennais FC 1901", "Stade Rennais"],
    "lens": ["Racing Club de Lens", "RC Lens"],
    "nice": ["OGC Nice"],
    "brest": ["Stade Brestois 29", "Stade Brestois"],
    "saintetienne": ["St Etienne", "AS Saint-Etienne"],
    # Portugal
    "sportingcp": ["Sporting Clube de Portugal", "Sporting Lisbon", "Sp Lisbon"],
    "sportingbraga": ["Sporting Braga", "SC Braga", "Sp Braga", "Braga"],
}

# Generic legal-form words dropped when the full name has no explicit alias.
_GENERIC_WORDS = {"fc", "cf", "afc", "sc", "ac", "as", "rc", "rcd", "cd", "ud", "sd", "ssc", "bc"}


def _ascii_words(name) -> list[str]:
    s = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").lower()
    s = s.replace("'", "").replace(".", " ").replace("&", " ")
    return [w for w in re.split(r"[^a-z0-9]+", s) if w]


def _build_aliases() -> dict:
    aliases = {}
    for canonical, variants in CANONICAL_VARIANTS.items():
        for variant in variants:
            key = "".join(_ascii_words(variant))
            if key == canonical:
                continue
            if aliases.get(key, canonical) != canonical:
                raise ValueError(f"alias {key!r} maps to two clubs")
            aliases[key] = canonical
    for key, canonical in aliases.items():
        if canonical in aliases:
            raise ValueError(f"alias chain: {key!r} -> {canonical!r} -> {aliases[canonical]!r}")
    return aliases


ALIASES = _build_aliases()


def team_key(name) -> str:
    words = _ascii_words(name)
    full = "".join(words)
    if full in ALIASES or full in CANONICAL_VARIANTS:
        return ALIASES.get(full, full)
    stripped = "".join(w for w in words if w not in _GENERIC_WORDS) or full
    return ALIASES.get(stripped, stripped)
