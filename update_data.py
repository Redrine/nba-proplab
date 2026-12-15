import json
import time
import urllib.request
from datetime import datetime, timezone

TEAMS_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams"
ROSTER_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{team_id}/roster"
GAMELOG_URL = "https://site.web.api.espn.com/apis/common/v3/sports/basketball/nba/athletes/{player_id}/gamelog"


def fetch_json(url: str, retries: int = 2) -> dict:
    headers = {"User-Agent": "Mozilla/5.0"}
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            if attempt == retries:
                print(f"[WARN] Failed to fetch {url}: {exc}")
                return {}
            time.sleep(1.0)
    return {}


def parse_num(val, default=0):
    if val is None or val == "" or val == "-":
        return default
    try:
        clean = str(val).strip().replace("+", "")
        if "." in clean:
            return float(clean)
        return int(clean)
    except Exception:
        return default


def extract_logs_from_gamelog(raw_gl: dict, limit: int = 20) -> list:
    logs = []
    if not isinstance(raw_gl, dict):
        return logs

    labels = raw_gl.get("labels") or raw_gl.get("names") or []
    labels_upper = [str(x).upper() for x in labels]

    events = raw_gl.get("events")
    if isinstance(events, dict):
        event_items = list(events.values())
    elif isinstance(events, list):
        event_items = events
    else:
        event_items = []

    for ev in event_items[:limit]:
        if not isinstance(ev, dict):
            continue

        opponent_obj = ev.get("opponent") or {}
        opp_abbr = (
            opponent_obj.get("abbreviation")
            or opponent_obj.get("shortDisplayName")
            or "OPP"
        )
        home_away = "@" if ev.get("atVs") == "@" else "vs"

        game_result_str = str(ev.get("gameResult") or "").strip()
        won = None
        if game_result_str.upper().startswith("W"):
            won = True
        elif game_result_str.upper().startswith("L"):
            won = False

        stats_list = ev.get("stats") or []
        stat_map = {}
        for idx, val in enumerate(stats_list):
            if idx < len(labels_upper):
                stat_map[labels_upper[idx]] = val

        min_val = parse_num(stat_map.get("MIN"), 0)
        pts_val = parse_num(stat_map.get("PTS"), 0)
        reb_val = parse_num(stat_map.get("REB"), 0)
        ast_val = parse_num(stat_map.get("AST"), 0)
        stl_val = parse_num(stat_map.get("STL"), 0)
        blk_val = parse_num(stat_map.get("BLK"), 0)
        tov_val = parse_num(stat_map.get("TO") or stat_map.get("TOV"), 0)

        tpm_raw = stat_map.get("3PM") or stat_map.get("FG3M") or "0"
        if "-" in str(tpm_raw):
            tpm_val = parse_num(str(tpm_raw).split("-")[0], 0)
        else:
            tpm_val = parse_num(tpm_raw, 0)

        fg_raw = stat_map.get("FG") or stat_map.get("FGM") or "0"
        if "-" in str(fg_raw):
            fgm_val = parse_num(str(fg_raw).split("-")[0], 0)
        else:
            fgm_val = parse_num(fg_raw, 0)

        fg2m_val = max(0, fgm_val - tpm_val)

        logs.append({
            "opp": str(opp_abbr).upper(),
            "ha": home_away,
            "won": won,
            "result": game_result_str,
            "min": min_val,
            "pts": pts_val,
            "reb": reb_val,
            "ast": ast_val,
            "stl": stl_val,
            "blk": blk_val,
            "tov": tov_val,
            "fg2m": fg2m_val,
            "tpm": tpm_val,
        })

    return logs


def main():
    teams_data = fetch_json(TEAMS_URL)
    sports = teams_data.get("sports") or []
    leagues = sports[0].get("leagues") if sports else []
    teams_raw = leagues[0].get("teams") if leagues else []

    players_by_team = {}

    for item in teams_raw:
        team_info = item.get("team") or {}
        team_id = str(team_info.get("id") or "")
        abbr = str(team_info.get("abbreviation") or "").upper()
        if not team_id or not abbr:
            continue

        print(f"Fetching roster for {abbr}...")
        roster_data = fetch_json(ROSTER_URL.format(team_id=team_id))
        athletes = roster_data.get("athletes") or []

        team_players = []
        for ath in athletes:
            if not isinstance(ath, dict):
                continue
            player_id = str(ath.get("id") or "")
            name = str(ath.get("fullName") or ath.get("displayName") or "").strip()
            if not player_id or not name:
                continue

            pos_obj = ath.get("position") or {}
            pos_abbr = str(pos_obj.get("abbreviation") or "")
            jersey = str(ath.get("jersey") or "")

            gl_data = fetch_json(GAMELOG_URL.format(player_id=player_id))
            logs = extract_logs_from_gamelog(gl_data, limit=20)

            team_players.append({
                "id": player_id,
                "name": name,
                "pos": pos_abbr,
                "jersey": jersey,
                "logs": logs,
            })

            time.sleep(0.08)

        players_by_team[abbr] = team_players
        print(f"Done {abbr}: {len(team_players)} players")

    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "playersByTeam": players_by_team,
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print("Saved data.json successfully!")


if __name__ == "__main__":
    main()
