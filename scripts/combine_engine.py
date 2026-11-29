import json
import math
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
OUTPUT_PATH = "data/combined_edge.json"

# Sports to scan (The Odds API key -> ESPN sport/league path)
SPORTS_CONFIG = {
    "americanfootball_nfl": "football/nfl",
    "americanfootball_ncaaf": "football/college-football",
    "basketball_nba": "basketball/nba",
    "icehockey_nhl": "hockey/nhl",
}

# Sample of your 94-team Popularity/Buzz Index (0-100 scale)
POPULARITY_INDEX = {
    "alabama crimson tide": 96,
    "texas a&m aggies": 84,
    "miami hurricanes": 82,
    "pittsburgh panthers": 58,
    "kansas city chiefs": 98,
    "dallas cowboys": 97,
    "los angeles lakers": 95,
    "boston celtics": 92,
    "chicago bears": 85,
    "green bay packers": 90,
}

# Home venue coordinates (lat, lon) for Haversine travel mileage
TEAM_COORDS = {
    "alabama crimson tide": (33.2084, -87.5504),
    "texas a&m aggies": (30.6102, -96.3398),
    "miami hurricanes": (25.9580, -80.2389),
    "pittsburgh panthers": (40.4468, -80.0158),
    "kansas city chiefs": (39.0489, -94.4839),
    "dallas cowboys": (32.7473, -97.0945),
    "chicago bears": (41.8623, -87.6167),
    "green bay packers": (44.5013, -88.0622),
}

TEAM_ALIASES = {
    "miami fl": "miami hurricanes",
    "miami (fl)": "miami hurricanes",
    "pitt": "pittsburgh panthers",
    "pittsburgh": "pittsburgh panthers",
    "texas a&m": "texas a&m aggies",
    "alabama": "alabama crimson tide",
}

def normalize_team(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s&]", "", name.lower()).strip()
    return TEAM_ALIASES.get(cleaned, cleaned)

def fetch_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def haversine_miles(coord1: tuple, coord2: tuple) -> float:
    r = 3958.8  # Earth radius in miles
    lat1, lon1 = map(math.radians, coord1)
    lat2, lon2 = map(math.radians, coord2)
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))

def american_to_implied_prob(odds: int) -> float:
    if odds < 0:
        return abs(odds) / (abs(odds) + 100.0)
    return 100.0 / (odds + 100.0)

def american_to_roi_100(odds: int) -> float:
    if odds > 0:
        return round(float(odds), 2)
    return round((100.0 / abs(odds)) * 100.0, 2)

def clamp(val: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, val))

def build_travel_stats(espn_path: str, lookback_days: int = 14) -> dict:
    """Pulls recent ESPN scoreboards to compute days at home, travel legs, and mileage."""
    team_logs = {}
    today = datetime.now(timezone.utc)

    for offset in range(lookback_days, 0, -1):
        date_str = (today - timedelta(days=offset)).strftime("%Y%m%d")
        url = f"https://site.api.espn.com/apis/site/v2/sports/{espn_path}/scoreboard?dates={date_str}"
        try:
            data = fetch_json(url)
        except Exception:
            continue

        for event in data.get("events", []):
            comp = event.get("competitions", [{}])[0]
            competitors = comp.get("competitors", [])
            if len(competitors) < 2:
                continue

            home = next((c for c in competitors if c.get("homeAway") == "home"), None)
            away = next((c for c in competitors if c.get("homeAway") == "away"), None)
            if not home or not away:
                continue

            h_key = normalize_team(home["team"]["displayName"])
            a_key = normalize_team(away["team"]["displayName"])
            venue_coord = TEAM_COORDS.get(h_key)

            for team_key, is_home in [(h_key, True), (a_key, False)]:
                entry = team_logs.setdefault(team_key, {
                    "days_home": 0,
                    "travel_legs": 0,
                    "miles": 0.0,
                    "last_coord": TEAM_COORDS.get(team_key),
                })
                if is_home:
                    entry["days_home"] += 3
                else:
                    entry["days_home"] = 0
                    entry["travel_legs"] += 1
                    if entry["last_coord"] and venue_coord:
                        entry["miles"] += haversine_miles(entry["last_coord"], venue_coord)
                if venue_coord:
                    entry["last_coord"] = venue_coord

    for stats in team_logs.values():
        stats["miles"] = round(stats["miles"])
        stats.pop("last_coord", None)

    return team_logs

def calculate_buzz_edge(home_key: str, away_key: str, home_ml: int, away_ml: int) -> tuple[float, float]:
    """Compares popularity buzz gap against sportsbook implied probability."""
    home_buzz = POPULARITY_INDEX.get(home_key, 50)
    away_buzz = POPULARITY_INDEX.get(away_key, 50)
    buzz_diff = home_buzz - away_buzz  # Positive = home team has more public hype

    home_prob = american_to_implied_prob(home_ml) * 100.0
    away_prob = american_to_implied_prob(away_ml) * 100.0
    prob_diff = home_prob - away_prob

    # High score when a low-buzz/undervalued team carries stronger implied odds (or contrarian value)
    raw_edge = 50.0 + (prob_diff - buzz_diff) * 0.75
    return round(clamp(raw_edge), 1), round(buzz_diff, 1)

def calculate_rest_diff(home_travel: dict, away_travel: dict) -> float:
    days_diff = home_travel.get("days_home", 0) - away_travel.get("days_home", 0)
    legs_diff = home_travel.get("travel_legs", 0) - away_travel.get("travel_legs", 0)
    miles_diff = home_travel.get("miles", 0) - away_travel.get("miles", 0)
    raw = 50.0 + (days_diff * 8.0) - (legs_diff * 10.0) - (miles_diff / 250.0)
    return round(clamp(raw), 1)

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    combined_results = []

    for odds_sport, espn_path in SPORTS_CONFIG.items():
        travel_index = build_travel_stats(espn_path, lookback_days=14)

        if not ODDS_API_KEY:
            continue

        odds_url = (
            f"https://api.the-odds-api.com/v4/sports/{odds_sport}/odds/"
            f"?apiKey={ODDS_API_KEY}&regions=us&markets=h2h,spreads&oddsFormat=american"
        )
        try:
            games = fetch_json(odds_url)
        except Exception:
            continue

        for game in games:
            home_raw = game.get("home_team", "")
            away_raw = game.get("away_team", "")
            home_key = normalize_team(home_raw)
            away_key = normalize_team(away_raw)

            bookmakers = game.get("bookmakers", [])
            if not bookmakers:
                continue

            markets = {m["key"]: m["outcomes"] for m in bookmakers[0].get("markets", [])}
            h2h = {o["name"]: o["price"] for o in markets.get("h2h", [])}
            spreads = {o["name"]: o.get("point", 0) for o in markets.get("spreads", [])}

            home_ml = h2h.get(home_raw, -110)
            away_ml = h2h.get(away_raw, -110)
            home_spread = spreads.get(home_raw, "N/A")

            buzz_score, buzz_gap = calculate_buzz_edge(home_key, away_key, home_ml, away_ml)
            home_travel = travel_index.get(home_key, {"days_home": 0, "travel_legs": 0, "miles": 0})
            away_travel = travel_index.get(away_key, {"days_home": 0, "travel_legs": 0, "miles": 0})

            rest_score = calculate_rest_diff(home_travel, away_travel)
            composite_edge = round((0.60 * buzz_score) + (0.40 * rest_score), 1)

            is_prime_alert = (
                composite_edge >= 75.0
                and home_travel["days_home"] >= 5
                and away_travel["miles"] >= 1200
            )

            combined_results.append({
                "matchup": f"{away_raw} @ {home_raw}",
                "sport": odds_sport,
                "commence_time": game.get("commence_time"),
                "home_spread": home_spread,
                "home_ml": home_ml,
                "away_ml": away_ml,
                "home_roi_100": american_to_roi_100(home_ml),
                "away_roi_100": american_to_roi_100(away_ml),
                "buzz_gap": buzz_gap,
                "buzz_score": buzz_score,
                "rest_score": rest_score,
                "composite_edge": composite_edge,
                "prime_alert": is_prime_alert,
                "home_travel": home_travel,
                "away_travel": away_travel,
            })

    combined_results.sort(key=lambda x: x["composite_edge"], reverse=True)

    output = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "total_matchups": len(combined_results),
        "games": combined_results,
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)

if __name__ == "__main__":
    main()
