import json
import math
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
OUTPUT_PATH = "data/combined_edge.json"
HISTORY_PATH = "data/history.json"

SPORTS_CONFIG = {
    "americanfootball_nfl": "football/nfl",
    "americanfootball_ncaaf": "football/college-football",
    "basketball_nba": "basketball/nba",
    "icehockey_nhl": "hockey/nhl",
}

POPULARITY_INDEX = {
    # --- NFL (32 Teams) ---
    "dallas cowboys": 98, "kansas city chiefs": 98, "green bay packers": 92,
    "pittsburgh steelers": 91, "san francisco 49ers": 91, "philadelphia eagles": 90,
    "new england patriots": 89, "buffalo bills": 88, "chicago bears": 87,
    "detroit lions": 86, "baltimore ravens": 85, "las vegas raiders": 85,
    "miami dolphins": 83, "new york giants": 83, "new york jets": 82,
    "denver broncos": 82, "seattle seahawks": 81, "minnesota vikings": 80,
    "cincinnati bengals": 80, "los angeles rams": 79, "new orleans saints": 78,
    "cleveland browns": 78, "houston texans": 77, "tampa bay buccaneers": 76,
    "atlanta falcons": 75, "washington commanders": 75, "los angeles chargers": 74,
    "indianapolis colts": 73, "tennessee titans": 71, "carolina panthers": 70,
    "arizona cardinals": 69, "jacksonville jaguars": 68,

    # --- NBA (30 Teams) ---
    "los angeles lakers": 98, "golden state warriors": 96, "boston celtics": 95,
    "new york knicks": 93, "chicago bulls": 88, "miami heat": 87,
    "dallas mavericks": 86, "philadelphia 76ers": 85, "denver nuggets": 84,
    "milwaukee bucks": 84, "phoenix suns": 83, "oklahoma city thunder": 82,
    "los angeles clippers": 80, "brooklyn nets": 79, "houston rockets": 78,
    "san antonio spurs": 78, "minnesota timberwolves": 77, "cleveland cavaliers": 77,
    "toronto raptors": 76, "atlanta hawks": 74, "sacramento kings": 73,
    "memphis grizzlies": 72, "new orleans pelicans": 71, "indiana pacers": 71,
    "orlando magic": 70, "portland trail blazers": 69, "utah jazz": 68,
    "detroit pistons": 67, "charlotte hornets": 66, "washington wizards": 64,

    # --- NHL (32 Teams) ---
    "toronto maple leafs": 95, "new york rangers": 92, "montreal canadiens": 91,
    "boston bruins": 90, "chicago blackhawks": 88, "pittsburgh penguins": 87,
    "edmonton oilers": 87, "detroit red wings": 85, "colorado avalanche": 84,
    "vegas golden knights": 83, "tampa bay lightning": 82, "washington capitals": 81,
    "philadelphia flyers": 80, "vancouver canucks": 79, "new york islanders": 77,
    "new jersey devils": 77, "dallas stars": 76, "minnesota wild": 76,
    "st louis blues": 75, "florida panthers": 75, "los angeles kings": 74,
    "carolina hurricanes": 73, "calgary flames": 73, "nashville predators": 72,
    "winnipeg jets": 71, "ottawa senators": 70, "seattle kraken": 70,
    "buffalo sabres": 69, "san jose sharks": 68, "anaheim ducks": 67,
    "columbus blue jackets": 66, "utah hockey club": 65,

    # --- NCAAF (Major FBS Programs) ---
    "alabama crimson tide": 96, "ohio state buckeyes": 95, "michigan wolverines": 94,
    "georgia bulldogs": 93, "texas longhorns": 93, "notre dame fighting irish": 92,
    "lsu tigers": 90, "penn state nittany lions": 89, "usc trojans": 89,
    "tennessee volunteers": 88, "florida gators": 87, "oklahoma sooners": 87,
    "oregon ducks": 86, "clemson tigers": 85, "florida state seminoles": 85,
    "texas a&m aggies": 84, "auburn tigers": 83, "miami hurricanes": 82,
    "wisconsin badgers": 80, "nebraska cornhuskers": 80, "washington huskies": 79,
    "iowa hawkeyes": 78, "ole miss rebels": 78, "michigan state spartans": 77,
    "south carolina gamecocks": 76, "arkansas razorbacks": 75, "colorado buffaloes": 75,
    "utah utes": 74, "kansas state wildcats": 73, "oklahoma state cowboys": 73,
    "virginia tech hokies": 72, "north carolina tar heels": 72, "kentucky wildcats": 71,
    "missouri tigers": 71, "ucla bruins": 71, "arizona state sun devils": 70,
    "tcu horned frogs": 70, "boise state broncos": 69, "baylor bears": 68,
    "west virginia mountaineers": 68, "nc state wolfpack": 67, "louisville cardinals": 67,
    "pittsburgh panthers": 66, "byu cougars": 66, "texas tech red raiders": 65,
    "iowa state cyclones": 65, "minnesota golden gophers": 64, "illinois fighting illini": 63,
    "indiana hoosiers": 63, "ucf knights": 62, "cincinnati bearcats": 62,
    "memphis tigers": 60, "san diego state aztecs": 58, "tulane green wave": 58,
    "smu mustangs": 61, "stanford cardinal": 62, "california golden bears": 61,
}

TEAM_COORDS = {
    # --- NFL Stadiums ---
    "arizona cardinals": (33.5277, -112.2626), "atlanta falcons": (33.7554, -84.4006),
    "baltimore ravens": (39.2780, -76.6227), "buffalo bills": (42.7738, -78.7870),
    "carolina panthers": (35.2258, -80.8528), "chicago bears": (41.8623, -87.6167),
    "cincinnati bengals": (39.0955, -84.5161), "cleveland browns": (41.5061, -81.6995),
    "dallas cowboys": (32.7473, -97.0945), "denver broncos": (39.7439, -105.0201),
    "detroit lions": (42.3400, -83.0456), "green bay packers": (44.5013, -88.0622),
    "houston texans": (29.6847, -95.4107), "indianapolis colts": (39.7601, -86.1639),
    "jacksonville jaguars": (30.3240, -81.6373), "kansas city chiefs": (39.0489, -94.4839),
    "las vegas raiders": (36.0909, -115.1833), "los angeles chargers": (33.9535, -118.3392),
    "los angeles rams": (33.9535, -118.3392), "miami dolphins": (25.9580, -80.2389),
    "minnesota vikings": (44.9736, -93.2575), "new england patriots": (42.0909, -71.2643),
    "new orleans saints": (29.9511, -90.0812), "new york giants": (40.8128, -74.0742),
    "new york jets": (40.8128, -74.0742), "philadelphia eagles": (39.9008, -75.1675),
    "pittsburgh steelers": (40.4468, -80.0158), "san francisco 49ers": (37.4033, -121.9694),
    "seattle seahawks": (47.5952, -122.3316), "tampa bay buccaneers": (27.9759, -82.5033),
    "tennessee titans": (36.1665, -86.7713), "washington commanders": (38.9076, -76.8645),

    # --- NBA Arenas ---
    "atlanta hawks": (33.7573, -84.3963), "boston celtics": (42.3662, -71.0621),
    "brooklyn nets": (40.6826, -73.9754), "charlotte hornets": (35.2251, -80.8392),
    "chicago bulls": (41.8807, -87.6742), "cleveland cavaliers": (41.4965, -81.6882),
    "dallas mavericks": (32.7905, -96.8103), "denver nuggets": (39.7487, -105.0077),
    "detroit pistons": (42.6969, -83.2458), "golden state warriors": (37.7680, -122.3877),
    "houston rockets": (29.7508, -95.3621), "indiana pacers": (39.7640, -86.1555),
    "los angeles clippers": (33.9438, -118.3428), "los angeles lakers": (34.0430, -118.2673),
    "memphis grizzlies": (35.1382, -90.0505), "miami heat": (25.7814, -80.1870),
    "milwaukee bucks": (43.0451, -87.9172), "minnesota timberwolves": (44.9795, -93.2760),
    "new orleans pelicans": (29.9490, -90.0821), "new york knicks": (40.7505, -73.9934),
    "oklahoma city thunder": (35.4634, -97.5151), "orlando magic": (28.5392, -81.3839),
    "philadelphia 76ers": (39.9012, -75.1720), "phoenix suns": (33.4457, -112.0712),
    "portland trail blazers": (45.5316, -122.6668), "sacramento kings": (38.5802, -121.4997),
    "san antonio spurs": (29.4270, -98.4375), "toronto raptors": (43.6435, -79.3791),
    "utah jazz": (40.7683, -111.9011), "washington wizards": (38.8981, -77.0209),

    # --- NHL Arenas ---
    "anaheim ducks": (33.8078, -117.8765), "boston bruins": (42.3662, -71.0621),
    "buffalo sabres": (42.8750, -78.8764), "calgary flames": (51.0375, -114.0519),
    "carolina hurricanes": (35.8033, -78.7219), "chicago blackhawks": (41.8807, -87.6742),
    "colorado avalanche": (39.7487, -105.0077), "columbus blue jackets": (39.9693, -83.0061),
    "dallas stars": (32.7905, -96.8103), "detroit red wings": (42.6969, -83.2458),
    "edmonton oilers": (53.5469, -113.4978), "florida panthers": (26.1583, -80.3256),
    "los angeles kings": (34.0430, -118.2673), "minnesota wild": (44.9447, -93.1011),
    "montreal canadiens": (45.4961, -73.5694), "nashville predators": (36.1592, -86.7786),
    "new jersey devils": (40.7336, -74.1711), "new york islanders": (40.7117, -73.7261),
    "new york rangers": (40.7505, -73.9934), "ottawa senators": (45.2969, -75.9272),
    "philadelphia flyers": (39.9012, -75.1720), "pittsburgh penguins": (40.4394, -79.9892),
    "san jose sharks": (37.3328, -121.9014), "seattle kraken": (47.6221, -122.3540),
    "st louis blues": (38.6267, -90.2025), "tampa bay lightning": (27.9428, -82.4519),
    "toronto maple leafs": (43.6435, -79.3791), "utah hockey club": (40.7683, -111.9011),
    "vancouver canucks": (49.2778, -123.1089), "vegas golden knights": (36.1028, -115.1783),
    "washington capitals": (38.8981, -77.0209), "winnipeg jets": (49.8928, -97.1436),

    # --- NCAAF Stadiums ---
    "alabama crimson tide": (33.2084, -87.5504), "arizona state sun devils": (33.4264, -111.9326),
    "arkansas razorbacks": (36.0679, -94.1788), "auburn tigers": (32.6024, -85.4889),
    "baylor bears": (31.5582, -97.1157), "boise state broncos": (43.6028, -116.1959),
    "byu cougars": (40.2575, -111.6544), "california golden bears": (37.8710, -122.2508),
    "cincinnati bearcats": (39.1312, -84.5162), "clemson tigers": (34.6787, -82.8432),
    "colorado buffaloes": (40.0095, -105.2669), "florida gators": (29.6499, -82.3487),
    "florida state seminoles": (30.4375, -84.3045), "georgia bulldogs": (33.9498, -83.3734),
    "illinois fighting illini": (40.0992, -88.2360), "indiana hoosiers": (39.1809, -86.5256),
    "iowa hawkeyes": (41.6584, -91.5515), "iowa state cyclones": (42.0140, -93.6358),
    "kansas state wildcats": (39.2020, -96.5938), "kentucky wildcats": (38.0227, -84.5053),
    "louisville cardinals": (38.2058, -85.7588), "lsu tigers": (30.4120, -91.1838),
    "memphis tigers": (35.1209, -89.9774), "miami hurricanes": (25.9580, -80.2389),
    "michigan state spartans": (42.7282, -84.4849), "michigan wolverines": (42.2659, -83.7487),
    "minnesota golden gophers": (44.9765, -93.2246), "missouri tigers": (38.9359, -92.3331),
    "nc state wolfpack": (35.8008, -78.7196), "nebraska cornhuskers": (40.8205, -96.7057),
    "north carolina tar heels": (35.9070, -79.0479), "notre dame fighting irish": (41.6984, -86.2338),
    "ohio state buckeyes": (40.0017, -83.0197), "oklahoma sooners": (35.2059, -97.4426),
    "oklahoma state cowboys": (36.1257, -97.0665), "ole miss rebels": (34.3620, -89.5342),
    "oregon ducks": (44.0582, -123.0685), "penn state nittany lions": (40.8122, -77.8562),
    "pittsburgh panthers": (40.4468, -80.0158), "san diego state aztecs": (32.7831, -117.1196),
    "smu mustangs": (32.8370, -96.7828), "south carolina gamecocks": (33.9726, -81.0202),
    "stanford cardinal": (37.4346, -122.1611), "tcu horned frogs": (32.7097, -97.3681),
    "tennessee volunteers": (35.9547, -83.9253), "texas a&m aggies": (30.6101, -96.3407),
    "texas longhorns": (30.2836, -97.7323), "texas tech red raiders": (33.5911, -101.8729),
    "tulane green wave": (29.9447, -90.1167), "ucf knights": (28.6079, -81.1927),
    "ucla bruins": (34.1616, -118.1676), "usc trojans": (34.0140, -118.2879),
    "utah utes": (40.7600, -111.8488), "virginia tech hokies": (37.2200, -80.4181),
    "washington huskies": (47.6504, -122.3029), "west virginia mountaineers": (39.6503, -79.9552),
    "wisconsin badgers": (43.0699, -89.4127),
}

TEAM_ALIASES = {
    "miami fl": "miami hurricanes", "miami (fl)": "miami hurricanes",
    "pitt": "pittsburgh panthers", "pittsburgh": "pittsburgh panthers",
    "texas a&m": "texas a&m aggies", "alabama": "alabama crimson tide",
    "la clippers": "los angeles clippers", "la lakers": "los angeles lakers",
    "la kings": "los angeles kings", "la rams": "los angeles rams",
    "la chargers": "los angeles chargers", "montréal canadiens": "montreal canadiens",
    "st. louis blues": "st louis blues", "utah mammoth": "utah hockey club",
}

def normalize_team(name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s&]", "", name.lower()).strip()
    return TEAM_ALIASES.get(cleaned, cleaned)

def fetch_json(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))

def haversine_miles(coord1: tuple, coord2: tuple) -> float:
    r = 3958.8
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

def build_travel_and_results(espn_path: str, lookback_days: int = 14) -> tuple[dict, dict]:
    """Pulls recent ESPN scoreboards for 14-day travel stats AND completed game scores."""
    team_logs = {}
    completed_scores = {}
    today = datetime.now(timezone.utc)

    for offset in range(lookback_days, -1, -1):
        date_str = (today - timedelta(days=offset)).strftime("%Y%m%d")
        url = f"https://site.api.espn.com/apis/site/v2/sports/{espn_path}/scoreboard?dates={date_str}"
        try:
            data = fetch_json(url)
        except Exception:
            continue

        for event in data.get("events", []):
            comp = event.get("competitions", [{}])[0]
            status_type = comp.get("status", {}).get("type", {})
            is_completed = status_type.get("completed", False)
            competitors = comp.get("competitors", [])
            if len(competitors) < 2:
                continue

            home = next((c for c in competitors if c.get("homeAway") == "home"), None)
            away = next((c for c in competitors if c.get("homeAway") == "away"), None)
            if not home or not away:
                continue

            h_key = normalize_team(home["team"]["displayName"])
            a_key = normalize_team(away["team"]["displayName"])

            if is_completed:
                try:
                    h_score = int(home.get("score", 0))
                    a_score = int(away.get("score", 0))
                    completed_scores[f"{a_key}@{h_key}"] = {
                        "home_score": h_score,
                        "away_score": a_score,
                        "final_str": f"{a_score} - {h_score}",
                        "home_won": h_score > a_score,
                    }
                except ValueError:
                    pass
                continue

            if offset == 0:
                continue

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

    return team_logs, completed_scores

def calculate_buzz_edge(home_key: str, away_key: str, home_ml: int, away_ml: int) -> tuple[float, float]:
    home_buzz = POPULARITY_INDEX.get(home_key, 50)
    away_buzz = POPULARITY_INDEX.get(away_key, 50)
    buzz_diff = home_buzz - away_buzz
    home_prob = american_to_implied_prob(home_ml) * 100.0
    away_prob = american_to_implied_prob(away_ml) * 100.0
    prob_diff = home_prob - away_prob
    raw_edge = 50.0 + (prob_diff - buzz_diff) * 0.75
    return round(clamp(raw_edge), 1), round(buzz_diff, 1)

def calculate_rest_diff(home_travel: dict, away_travel: dict) -> float:
    days_diff = home_travel.get("days_home", 0) - away_travel.get("days_home", 0)
    legs_diff = home_travel.get("travel_legs", 0) - away_travel.get("travel_legs", 0)
    miles_diff = home_travel.get("miles", 0) - away_travel.get("miles", 0)
    raw = 50.0 + (days_diff * 8.0) - (legs_diff * 10.0) - (miles_diff / 250.0)
    return round(clamp(raw), 1)

def update_history(current_games: list, all_completed: dict):
    existing = []
    if os.path.exists(HISTORY_PATH):
        try:
            with open(HISTORY_PATH, "r", encoding="utf-8") as f:
                existing = json.load(f).get("records", [])
        except Exception:
            existing = []

    by_id = {rec["id"]: rec for rec in existing}

    for g in current_games:
        game_id = f"{g['sport']}_{g['matchup']}_{str(g.get('commence_time', ''))[:10]}"
        if game_id not in by_id:
            by_id[game_id] = {
                "id": game_id,
                "date": str(g.get("commence_time", ""))[:10],
                "sport": g["sport"],
                "matchup": g["matchup"],
                "home_key": g["home_key"],
                "away_key": g["away_key"],
                "pick_side": "HOME" if g["composite_edge"] >= 50 else "AWAY",
                "composite_edge": g["composite_edge"],
                "buzz_score": g["buzz_score"],
                "rest_score": g["rest_score"],
                "prime_alert": g["prime_alert"],
                "home_ml": g["home_ml"],
                "final_score": "Pending",
                "result": "PENDING",
            }

    for rec in by_id.values():
        if rec["result"] == "PENDING":
            lookup = f"{rec['away_key']}@{rec['home_key']}"
            if lookup in all_completed:
                res = all_completed[lookup]
                rec["final_score"] = res["final_str"]
                picked_home = rec["pick_side"] == "HOME"
                won = (picked_home and res["home_won"]) or (not picked_home and not res["home_won"])
                rec["result"] = "WIN" if won else "LOSS"

    records = sorted(by_id.values(), key=lambda x: (x["date"], x["composite_edge"]), reverse=True)[:300]
    wins = sum(1 for r in records if r["result"] == "WIN")
    losses = sum(1 for r in records if r["result"] == "LOSS")
    win_rate = round((wins / (wins + losses)) * 100, 1) if (wins + losses) > 0 else 0.0

    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "record": f"{wins}-{losses}",
            "win_rate": win_rate,
            "records": records,
        }, f, indent=2)

def main():
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    combined_results = []
    all_completed_scores = {}

    if not ODDS_API_KEY:
        raise RuntimeError("ODDS_API_KEY secret is missing or empty!")

    for odds_sport, espn_path in SPORTS_CONFIG.items():
        travel_index, completed_scores = build_travel_and_results(espn_path, lookback_days=14)
        all_completed_scores.update(completed_scores)

        odds_url = (
            f"https://api.the-odds-api.com/v4/sports/{odds_sport}/odds/"
            f"?apiKey={ODDS_API_KEY.strip()}&regions=us&markets=h2h,spreads&oddsFormat=american"
        )
        try:
            games = fetch_json(odds_url)
            print(f"[{odds_sport}] Fetched {len(games)} games")
        except Exception as e:
            print(f"[{odds_sport}] API Error: {e}")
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
                "home_key": home_key,
                "away_key": away_key,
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
    update_history(combined_results, all_completed_scores)

    if not combined_results:
        print("WARNING: 0 games returned — keeping existing combined_edge.json intact.")
        return

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "total_matchups": len(combined_results),
            "games": combined_results,
        }, f, indent=2)

if __name__ == "__main__":
    main()
