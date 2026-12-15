import json
from datetime import datetime, timezone
import requests

NBA_TEAMS = [
    {"abbr": "ATL", "name": "Atlanta Hawks", "div": "Southeast"},
    {"abbr": "BOS", "name": "Boston Celtics", "div": "Atlantic"},
    {"abbr": "BKN", "name": "Brooklyn Nets", "div": "Atlantic"},
    {"abbr": "CHA", "name": "Charlotte Hornets", "div": "Southeast"},
    {"abbr": "CHI", "name": "Chicago Bulls", "div": "Central"},
    {"abbr": "CLE", "name": "Cleveland Cavaliers", "div": "Central"},
    {"abbr": "DAL", "name": "Dallas Mavericks", "div": "Southwest"},
    {"abbr": "DEN", "name": "Denver Nuggets", "div": "Northwest"},
    {"abbr": "DET", "name": "Detroit Pistons", "div": "Central"},
    {"abbr": "GSW", "name": "Golden State Warriors", "div": "Pacific"},
    {"abbr": "HOU", "name": "Houston Rockets", "div": "Southwest"},
    {"abbr": "IND", "name": "Indiana Pacers", "div": "Central"},
    {"abbr": "LAC", "name": "LA Clippers", "div": "Pacific"},
    {"abbr": "LAL", "name": "Los Angeles Lakers", "div": "Pacific"},
    {"abbr": "MEM", "name": "Memphis Grizzlies", "div": "Southwest"},
    {"abbr": "MIA", "name": "Miami Heat", "div": "Southeast"},
    {"abbr": "MIL", "name": "Milwaukee Bucks", "div": "Central"},
    {"abbr": "MIN", "name": "Minnesota Timberwolves", "div": "Northwest"},
    {"abbr": "NOP", "name": "New Orleans Pelicans", "div": "Southwest"},
    {"abbr": "NYK", "name": "New York Knicks", "div": "Atlantic"},
    {"abbr": "OKC", "name": "Oklahoma City Thunder", "div": "Northwest"},
    {"abbr": "ORL", "name": "Orlando Magic", "div": "Southeast"},
    {"abbr": "PHI", "name": "Philadelphia 76ers", "div": "Atlantic"},
    {"abbr": "PHX", "name": "Phoenix Suns", "div": "Pacific"},
    {"abbr": "POR", "name": "Portland Trail Blazers", "div": "Northwest"},
    {"abbr": "SAC", "name": "Sacramento Kings", "div": "Pacific"},
    {"abbr": "SAS", "name": "San Antonio Spurs", "div": "Southwest"},
    {"abbr": "TOR", "name": "Toronto Raptors", "div": "Atlantic"},
    {"abbr": "UTA", "name": "Utah Jazz", "div": "Northwest"},
    {"abbr": "WAS", "name": "Washington Wizards", "div": "Southeast"},
]

def fetch_todays_games():
    url = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"
    headers = {"User-Agent": "Mozilla/5.0"}
    games = []
    try:
        resp = requests.get(url, headers=headers, timeout=20)
        resp.raise_for_status()
        payload = resp.json()
        today_str = datetime.now(timezone.utc).strftime("%m/%d/%Y")
        game_dates = payload.get("leagueSchedule", {}).get("gameDates", [])
        for gd in game_dates:
            gd_str = str(gd.get("gameDate", ""))
            if gd_str.startswith(today_str):
                for idx, g in enumerate(gd.get("games", []), start=1):
                    away = g.get("awayTeam", {}).get("teamTricode")
                    home = g.get("homeTeam", {}).get("teamTricode")
                    status = g.get("gameStatusText", "")
                    if away and home:
                        games.append({
                            "id": g.get("gameId", f"g{idx}"),
                            "away": away,
                            "home": home,
                            "time": status or "TBD"
                        })
                break
    except Exception as exc:
        print(f"Schedule fetch warning: {exc}")
    return games

def main():
    todays_games = fetch_todays_games()
    output = {
        "updatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "todaysGames": todays_games,
        "teams": NBA_TEAMS,
        "note": "Populate player logs and defensive metrics from your data source in this script."
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Wrote data.json with {len(todays_games)} games for today.")

if __name__ == "__main__":
    main()
