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

HEADERS = {"User-Agent": "Mozilla/5.0"}

# Μικρή αντιστοίχιση συντομογραφιών όπου χρειάζεται
ABBR_NORMALIZE = {
    "GS": "GSW",
    "NO": "NOP",
    "NY": "NYK",
    "SA": "SAS",
    "UTAH": "UTA",
    "WSH": "WAS",
}


def normalize_abbr(abbr: str | None) -> str:
    if not abbr:
        return ""
    up = abbr.strip().upper()
    return ABBR_NORMALIZE.get(up, up)


def fetch_todays_games():
    url = "https://cdn.nba.com/static/json/staticData/scheduleLeagueV2.json"
    games = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        payload = resp.json()
        today_str = datetime.now(timezone.utc).strftime("%m/%d/%Y")
        game_dates = payload.get("leagueSchedule", {}).get("gameDates", [])
        for gd in game_dates:
            gd_str = str(gd.get("gameDate", ""))
            if gd_str.startswith(today_str):
                for idx, g in enumerate(gd.get("games", []), start=1):
                    away = normalize_abbr(g.get("awayTeam", {}).get("teamTricode"))
                    home = normalize_abbr(g.get("homeTeam", {}).get("teamTricode"))
                    status = g.get("gameStatusText", "")
                    if away and home:
                        games.append({
                            "id": g.get("gameId", f"g{idx}"),
                            "away": away,
                            "home": home,
                            "time": status or "TBD",
                        })
                break
    except Exception as exc:
        print(f"Schedule fetch warning: {exc}")
    return games


def fetch_espn_scoreboard_ids(date_yyyymmdd: str) -> list[str]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={date_yyyymmdd}"
    event_ids = []
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        for ev in data.get("events", []):
            ev_id = ev.get("id")
            if ev_id:
                event_ids.append(str(ev_id))
    except Exception as exc:
        print(f"ESPN scoreboard warning: {exc}")
    return event_ids


def parse_stat_value(labels: list[str], values: list[str], target_label: str) -> str:
    try:
        idx = labels.index(target_label)
        return values[idx] if idx < len(values) else "-"
    except ValueError:
        return "-"


def fetch_players_from_games(todays_games: list[dict]) -> tuple[dict[str, list[dict]], dict[str, list[dict]]]:
    """
    Επιστρέφει:
    - players_by_team: λεξικό { "LAL": [ {όλοι οι παίκτες}, ... ], ... }
    - game_players: λεξικό { "gameId": [ {παίκτες του ματς}, ... ], ... }
    """
    players_by_team: dict[str, list[dict]] = {t["abbr"]: [] for t in NBA_TEAMS}
    game_players: dict[str, list[dict]] = {}

    date_yyyymmdd = datetime.now(timezone.utc).strftime("%Y%m%d")
    event_ids = fetch_espn_scoreboard_ids(date_yyyymmdd)

    for ev_id in event_ids:
        summary_url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={ev_id}"
        try:
            resp = requests.get(summary_url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            summary = resp.json()
        except Exception as exc:
            print(f"Boxscore fetch warning for event {ev_id}: {exc}")
            continue

        boxscore = summary.get("boxscore", {})
        team_blocks = boxscore.get("players", [])
        match_teams = []
        current_game_roster = []

        for block in team_blocks:
            team_info = block.get("team", {})
            abbr = normalize_abbr(team_info.get("abbreviation"))
            if not abbr:
                continue
            match_teams.append(abbr)

            stat_groups = block.get("statistics", [])
            if not stat_groups:
                continue

            main_group = stat_groups[0]
            labels = main_group.get("labels", [])
            athletes = main_group.get("athletes", [])

            for ath in athletes:
                athlete_info = ath.get("athlete", {})
                name = athlete_info.get("displayName") or athlete_info.get("fullName")
                if not name:
                    continue

                stats_vals = ath.get("stats", [])
                player_entry = {
                    "id": str(athlete_info.get("id", "")),
                    "name": name,
                    "team": abbr,
                    "pos": (athlete_info.get("position") or {}).get("abbreviation", "-"),
                    "starter": bool(ath.get("starter", False)),
                    "min": parse_stat_value(labels, stats_vals, "MIN"),
                    "pts": parse_stat_value(labels, stats_vals, "PTS"),
                    "reb": parse_stat_value(labels, stats_vals, "REB"),
                    "ast": parse_stat_value(labels, stats_vals, "AST"),
                    "stl": parse_stat_value(labels, stats_vals, "STL"),
                    "blk": parse_stat_value(labels, stats_vals, "BLK"),
                    "tov": parse_stat_value(labels, stats_vals, "TO"),
                    "fg": parse_stat_value(labels, stats_vals, "FG"),
                    "threePt": parse_stat_value(labels, stats_vals, "3PT"),
                    "ft": parse_stat_value(labels, stats_vals, "FT"),
                }

                current_game_roster.append(player_entry)
                if abbr in players_by_team:
                    # Αποφεύγουμε διπλότυπα αν έχει ήδη μπει ο παίκτης
                    existing_ids = {p["name"] for p in players_by_team[abbr]}
                    if name not in existing_ids:
                        players_by_team[abbr].append(player_entry)

        # Αντιστοίχιση με το game id από το todays_games αν ταιριάζουν οι ομάδες
        matched_game_id = ev_id
        for g in todays_games:
            if {g["away"], g["home"]} == set(match_teams):
                matched_game_id = g["id"]
                break
        game_players[matched_game_id] = current_game_roster

    return players_by_team, game_players


def main():
    todays_games = fetch_todays_games()
    players_by_team, game_players = fetch_players_from_games(todays_games)

    total_players = sum(len(v) for v in players_by_team.values())
    output = {
        "updatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "todaysGames": todays_games,
        "teams": NBA_TEAMS,
        "playersByTeam": players_by_team,
        "gamePlayers": game_players,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(
        f"Wrote data.json with {len(todays_games)} games and {total_players} total players across teams."
    )


if __name__ == "__main__":
    main()
