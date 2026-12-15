import json
import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Referer": "https://www.espn.com/",
}


def update_nba_data():
    teams_url = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams?limit=50"
    print("Ανάκτηση ομάδων από το ESPN API...")

    resp = requests.get(teams_url, headers=HEADERS, timeout=20)
    if resp.status_code != 200:
        print(f"Σφάλμα κατά τη λήψη των ομάδων: HTTP {resp.status_code}")
        return

    teams_raw = resp.json()

    data_json = {
        "teams": [],
        "playersByTeam": {},
        "games": [],
        "gamePlayers": {},
    }

    try:
        teams_array = (
            teams_raw.get("sports", [])[0]
            .get("leagues", [])[0]
            .get("teams", [])
        )
    except (IndexError, KeyError) as e:
        print(f"Σφάλμα δομής δεδομένων JSON: {e}")
        return

    total_players = 0

    for item in teams_array:
        team = item.get("team", {})
        team_id = team.get("id")
        team_abbrev = team.get("abbreviation")
        team_name = team.get("displayName")

        if not team_abbrev:
            continue

        logos = team.get("logos", [])
        logo_url = logos[0].get("href", "") if logos else ""

        data_json["teams"].append({
            "id": team_id,
            "abbreviation": team_abbrev,
            "name": team_name,
            "logo": logo_url,
        })

        roster_url = (
            f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/roster"
        )
        print(f"Λήψη ρόστερ για: {team_name} ({team_abbrev})...")

        roster_resp = requests.get(roster_url, headers=HEADERS, timeout=20)
        team_players = []

        if roster_resp.status_code == 200:
            roster_data = roster_resp.json()
            athletes = list(roster_data.get("athletes", []))

            if not athletes and "groups" in roster_data:
                for group in roster_data["groups"]:
                    athletes.extend(group.get("athletes", []))

            for athlete in athletes:
                p_id = athlete.get("id")
                p_name = athlete.get("displayName") or athlete.get("fullName") or "Unknown"
                pos_obj = athlete.get("position") or {}
                p_pos = pos_obj.get("abbreviation") or pos_obj.get("name") or "-"
                p_jersey = athlete.get("jersey", "")

                team_players.append({
                    "id": p_id,
                    "name": p_name,
                    "pos": p_pos,
                    "position": pos_obj.get("name", p_pos),
                    "jersey": p_jersey,
                    "averages": {"pts": "-", "reb": "-", "ast": "-"},
                })
                total_players += 1
        else:
            print(f"Προειδοποίηση ρόστερ {team_abbrev}: HTTP {roster_resp.status_code}")

        data_json["playersByTeam"][team_abbrev] = team_players

    # Ανάκτηση σημερινών αγώνων από ESPN Scoreboard
    scoreboard_url = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
    sb_resp = requests.get(scoreboard_url, headers=HEADERS, timeout=20)
    if sb_resp.status_code == 200:
        sb_data = sb_resp.json()
        for ev in sb_data.get("events", []):
            ev_id = str(ev.get("id", ""))
            competitions = ev.get("competitions", [])
            comp = competitions[0] if competitions else {}
            competitors = comp.get("competitors", [])

            home_abbr = ""
            away_abbr = ""
            for c in competitors:
                abbr = (c.get("team") or {}).get("abbreviation", "")
                if c.get("homeAway") == "home":
                    home_abbr = abbr
                elif c.get("homeAway") == "away":
                    away_abbr = abbr

            data_json["games"].append({
                "id": ev_id,
                "name": ev.get("name", ""),
                "date": ev.get("date", ""),
                "away": away_abbr,
                "home": home_abbr,
            })

            combined = []
            if away_abbr and away_abbr in data_json["playersByTeam"]:
                combined.extend(data_json["playersByTeam"][away_abbr])
            if home_abbr and home_abbr in data_json["playersByTeam"]:
                combined.extend(data_json["playersByTeam"][home_abbr])
            if ev_id:
                data_json["gamePlayers"][ev_id] = combined

    output_filename = "data.json"
    with open(output_filename, "w", encoding="utf-8") as f:
        json.dump(data_json, f, ensure_ascii=False, indent=2)

    print(
        f"\nΕπιτυχής ενημέρωση! {len(data_json['teams'])} ομάδες, "
        f"{len(data_json['games'])} αγώνες και {total_players} παίκτες στο {output_filename}."
    )


if __name__ == "__main__":
    update_nba_data()
