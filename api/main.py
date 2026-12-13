"""
ACC Reality Check API (DS2002 capstone).

Reads only acc.db, which sits next to this file, so it never contacts Torvik or ESPN.

GET /teams                      all 18 ACC teams with record, efficiency margin, opponent strength, label
GET /teams/{team}               one team's summary and its last five games (404 if unknown)
GET /games?date=YYYY-MM-DD      every game on that Eastern date
GET /matchup?a=...&b=...        both teams' current ratings, the favorite, and the margin gap
GET /leaders?stat=...           ACC players per game: points, rebounds, assists, steals, or blocks

Run locally:  uvicorn main:app --reload   then open http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import os
import sqlite3
from datetime import date
from statistics import median

from fastapi import FastAPI, HTTPException, Query

# On PythonAnywhere acc.db sits next to this file; in the repository it sits one folder up.
_HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = next((p for p in (os.path.join(_HERE, "acc.db"), os.path.join(_HERE, "..", "acc.db"))
                if os.path.exists(p)), os.path.join(_HERE, "acc.db"))

app = FastAPI(
    title="ACC Reality Check",
    description=(
        "Which ACC men's basketball teams are as good as their records? "
        "Built from ESPN game data and Bart Torvik's ratings for the DS2002 capstone."
    ),
    version="1.0.0",
)

# Column names cannot go through a ? placeholder, so the allowed stats are fixed here.
STATS = {"points": "pts", "rebounds": "reb", "assists": "ast", "steals": "stl", "blocks": "blk"}


def query(sql: str, params: tuple = ()) -> list[dict]:
    if not os.path.exists(DB_PATH) or os.path.getsize(DB_PATH) == 0:
        raise HTTPException(status_code=500, detail="acc.db is missing or empty on the server")
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute(sql, params).fetchall()]


LATEST = "(SELECT MAX(snapshot_date) FROM ratings)"

TEAM_SUMMARY_SQL = f"""
WITH rec AS (
    SELECT tg.team_id,
           COUNT(*)               AS games,
           SUM(tg.win)            AS wins,
           COUNT(*) - SUM(tg.win) AS losses,
           ROUND(AVG(tg.margin), 1) AS avg_margin,
           ROUND(AVG(ro.barthag), 3) AS avg_opponent_barthag,
           SUM(ro.barthag IS NULL)  AS unrated_opponents
    FROM team_games tg
    JOIN teams o ON o.team_id = tg.opponent_id
    LEFT JOIN ratings ro ON ro.torvik_name = o.torvik_name AND ro.snapshot_date = {LATEST}
    GROUP BY tg.team_id
)
SELECT t.team_id, t.espn_name AS team, t.abbreviation,
       rec.games, rec.wins, rec.losses,
       ROUND(1.0 * rec.wins / rec.games, 3) AS win_pct,
       rec.avg_margin,
       ROUND(r.adjoe - r.adjde, 1) AS efficiency_margin,
       r.adjoe, r.adjde, r.barthag, r.barthag_rank, r.sos AS torvik_sos,
       rec.avg_opponent_barthag, rec.unrated_opponents,
       r.snapshot_date AS ratings_date
FROM teams t
JOIN rec ON rec.team_id = t.team_id
JOIN ratings r ON r.torvik_name = t.torvik_name AND r.snapshot_date = {LATEST}
WHERE t.is_acc = 1
"""


def add_labels(rows: list[dict]) -> list[dict]:
    """Label each team by comparing it with the ACC medians for winning, rating, and schedule."""
    if not rows:
        return rows
    med_margin = median(r["efficiency_margin"] for r in rows)
    med_sched = median(r["avg_opponent_barthag"] for r in rows)
    for r in rows:
        winning = r["win_pct"] >= 0.75
        strong = r["efficiency_margin"] >= med_margin
        hard = r["avg_opponent_barthag"] >= med_sched
        if winning and strong and hard:
            label = "Earned it: winning, rated highly, against a hard schedule"
        elif winning and strong:
            label = "Rated highly, but the schedule has been soft"
        elif winning and hard:
            label = "Winning a hard schedule, but the margins are thin"
        elif winning:
            label = "Record built on easy opponents"
        elif strong:
            label = "Better than the record"
        elif hard:
            label = "Losing, but to a hard schedule"
        else:
            label = "Struggling"
        r["label"] = label
    return rows


def find_team(name: str) -> dict:
    """Match a team by ESPN name, Torvik name, abbreviation, or crosswalk spelling (case-insensitive)."""
    rows = query(
        """
        SELECT DISTINCT t.team_id, t.espn_name, t.torvik_name, t.is_acc
        FROM teams t
        LEFT JOIN team_crosswalk c ON c.team_id = t.team_id
        WHERE lower(t.espn_name) = lower(?) OR lower(t.torvik_name) = lower(?)
           OR lower(t.abbreviation) = lower(?) OR lower(c.source_name) = lower(?)
           OR lower(t.display_name) = lower(?)
        """,
        (name, name, name, name, name),
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"no team named '{name}'")
    return rows[0]


@app.get("/")
def root():
    latest = query(f"SELECT {LATEST} AS ratings_date, (SELECT MAX(game_date) FROM games) AS last_game_date")
    return {
        "project": "ACC Reality Check",
        "routes": ["/teams", "/teams/{team}", "/games?date=YYYY-MM-DD", "/matchup?a=...&b=...",
                   "/leaders?stat=points|rebounds|assists|steals|blocks"],
        "docs": "/docs",
        **latest[0],
    }


@app.get("/teams")
def list_teams():
    """All 18 ACC teams, best efficiency margin first."""
    rows = add_labels(query(TEAM_SUMMARY_SQL + " ORDER BY efficiency_margin DESC"))
    return rows


@app.get("/teams/{team}")
def one_team(team: str):
    """One ACC team's summary and its last five games."""
    match = find_team(team)
    if not match["is_acc"]:
        raise HTTPException(status_code=404, detail=f"'{team}' is not one of the 18 ACC teams")
    summary = next(r for r in add_labels(query(TEAM_SUMMARY_SQL)) if r["team_id"] == match["team_id"])
    last_five = query(
        """
        SELECT g.game_date, o.espn_name AS opponent, tg.site,
               tg.pts_for, tg.pts_against, tg.margin,
               CASE WHEN tg.win = 1 THEN 'W' ELSE 'L' END AS result
        FROM team_games tg
        JOIN games g ON g.game_id = tg.game_id
        JOIN teams o ON o.team_id = tg.opponent_id
        WHERE tg.team_id = ?
        ORDER BY g.game_date DESC, g.start_utc DESC
        LIMIT 5
        """,
        (match["team_id"],),
    )
    return {**summary, "last_five_games": last_five}


@app.get("/games")
def games_on(date_: str = Query(..., alias="date", description="Eastern date, YYYY-MM-DD")):
    """Every game in the database on one Eastern date."""
    try:
        day = date.fromisoformat(date_)
    except ValueError:
        raise HTTPException(status_code=400, detail="date must be written as YYYY-MM-DD") from None
    rows = query(
        """
        SELECT g.game_id, g.game_date, g.start_utc,
               a.espn_name AS away, g.away_score,
               h.espn_name AS home, g.home_score,
               g.neutral_site = 1 AS neutral_site,
               CASE WHEN g.home_score > g.away_score THEN h.espn_name ELSE a.espn_name END AS winner
        FROM games g
        JOIN teams h ON h.team_id = g.home_id
        JOIN teams a ON a.team_id = g.away_id
        WHERE g.game_date = ?
        ORDER BY g.start_utc
        """,
        (day.isoformat(),),
    )
    for r in rows:
        r["neutral_site"] = bool(r["neutral_site"])
    return {"date": day.isoformat(), "games": len(rows), "results": rows}


@app.get("/matchup")
def matchup(a: str = Query(..., description="first team"), b: str = Query(..., description="second team")):
    """Both teams' current Torvik ratings, the favorite by Barthag, and the efficiency-margin gap."""
    teams = [find_team(a), find_team(b)]
    if teams[0]["team_id"] == teams[1]["team_id"]:
        raise HTTPException(status_code=400, detail="pick two different teams")
    out = []
    for t in teams:
        if t["torvik_name"] is None:
            raise HTTPException(status_code=404, detail=f"{t['espn_name']} has no Torvik rating (not Division I)")
        r = query(
            f"""
            SELECT ? AS team, adjoe, adjde, ROUND(adjoe - adjde, 1) AS efficiency_margin,
                   barthag, barthag_rank, adjt, record, snapshot_date AS ratings_date
            FROM ratings WHERE torvik_name = ? AND snapshot_date = {LATEST}
            """,
            (t["espn_name"], t["torvik_name"]),
        )
        if not r:
            raise HTTPException(status_code=404, detail=f"no current rating for {t['espn_name']}")
        out.append(r[0])
    fav, dog = sorted(out, key=lambda r: r["barthag"], reverse=True)
    return {
        "a": out[0],
        "b": out[1],
        "favorite": fav["team"],
        "efficiency_margin_gap": round(fav["efficiency_margin"] - dog["efficiency_margin"], 1),
        "barthag_gap": round(fav["barthag"] - dog["barthag"], 3),
    }


@app.get("/leaders")
def leaders(
    stat: str = Query(..., description="points, rebounds, assists, steals, or blocks"),
    limit: int = Query(25, ge=1, le=200),
    min_games: int = Query(3, ge=1, description="leave out players with fewer games"),
):
    """ACC players ranked by a per-game stat."""
    column = STATS.get(stat.lower())
    if column is None:
        raise HTTPException(status_code=400, detail=f"stat must be one of {', '.join(STATS)}")
    rows = query(
        f"""
        SELECT pg.player, t.espn_name AS team, COUNT(*) AS games,
               SUM(pg.{column}) AS total,
               ROUND(1.0 * SUM(pg.{column}) / COUNT(*), 1) AS per_game
        FROM player_games pg
        JOIN teams t ON t.team_id = pg.team_id AND t.is_acc = 1
        GROUP BY pg.athlete_id, pg.team_id
        HAVING COUNT(*) >= ?
        ORDER BY per_game DESC, total DESC
        LIMIT ?
        """,
        (min_games, limit),
    )
    for i, r in enumerate(rows, start=1):
        r["rank"] = i
    return {"stat": stat.lower(), "min_games": min_games, "leaders": rows}
