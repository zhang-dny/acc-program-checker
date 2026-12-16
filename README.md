# ACC Reality Check

**DS2002 · Fall 2026 capstone**

Which ACC men's basketball teams are as good as their records, and which ones built their records on easy opponents? This project combines Bart Torvik's team ratings with ESPN game data in a SQLite database (`acc.db`), answers six questions with SQL, and publishes the results as a FastAPI web API.

- **Team:** Danny Zhang and Antony Lin
- **Live API:** https://zhangdanny.pythonanywhere.com ([/docs](https://zhangdanny.pythonanywhere.com/docs))
- **Presentation video:** https://youtu.be/9Y0RW0rxtjU

## Sources and pull dates

| Source | URL | Pulled |
|---|---|---|
| Torvik team ratings (CSV) | https://barttorvik.com/2027_team_results.csv | 2026-12-12 (used as a cross-check and to fill any day missing from the archive) |
| Torvik time machine (season archive of daily ratings) | https://barttorvik.com/timemachine/bundles/2027_team_results_daily.zip | Downloaded 2026-12-12; daily snapshots 2026-11-01 through 2026-12-11 |
| ESPN scoreboard (JSON) | `https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?groups=2&dates=YYYYMMDD&limit=200` | Every date from 2026-11-01 through 2026-12-11, pulled 2026-12-12 |
| ESPN game summary (JSON) | `https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event=GAME_ID` | Every finished game on those dates (191 games), pulled 2026-12-12 |

The analysis covers games through **2026-12-11** (`LAST_DAY` in the notebook). Torvik snapshots are kept in `raw/torvik/`, because a past day's snapshot cannot be downloaded again. The ESPN files in `raw/espn/` are left out of the repository because of their size. The notebook rebuilds them from ESPN on its first run.

## How to run the notebook

1. Install the packages: `pip install pandas matplotlib requests`. Google Colab already has them.
2. Open `ACC Reality Check.ipynb` and run every cell from the top.
   - The first run downloads every ESPN scoreboard and summary into `raw/espn/`, which takes a few minutes. Later runs read the saved files.
   - Torvik refuses requests from Google Colab. If the Torvik cell says the download was refused, open the CSV address in a browser and save the file as `raw/torvik/torvik_YYYY-MM-DD.csv`, using today's date.
3. The notebook writes `acc.db` and shows that loading twice leaves every row count unchanged.

To rebuild from saved files without contacting either source, set the environment variable `ACC_OFFLINE=1`. To extend the data, change `LAST_DAY` in the setup cell and update the numbers in the written answers.

## The database (`acc.db`)

| Table | One row per | Primary key | What it holds |
|---|---|---|---|
| `teams` | team | `team_id` (ESPN id) | ESPN name, Torvik name (NULL for the one non-Division I opponent, Adams State), conference, ACC flag |
| `team_crosswalk` | source spelling | `(source, source_name)` | Which ESPN or Torvik spelling belongs to which team |
| `ratings` | team per snapshot day | `(snapshot_date, torvik_name)` | adjoe, adjde, barthag, Barthag rank, tempo, sos, WAB, and record for every Division I team |
| `games` | game | `game_id` | Eastern game date, UTC start time, home and away teams and scores, neutral-site flag |
| `team_games` | team per game | `(game_id, team_id)` | Points for and against, margin, win, box score totals, estimated possessions |
| `player_games` | player per game | `(game_id, athlete_id)` | Minutes, points, rebounds, assists, steals, blocks, turnovers, shooting |

## The API

The code is in `api/main.py`, and its packages are listed in `api/requirements.txt`. The API reads only `api/acc.db`, so it never contacts Torvik or ESPN. Every value that comes from a request goes into SQL through a `?` placeholder.

| Route | Returns |
|---|---|
| `GET /teams` | All 18 ACC teams with record, efficiency margin, average opponent Barthag, and a label |
| `GET /teams/{team}` | One team's summary and its last five games. Returns 404 for an unknown team. |
| `GET /games?date=YYYY-MM-DD` | Every game on that Eastern date. Returns 400 for a badly written date. |
| `GET /matchup?a=...&b=...` | Both teams' current ratings, the favorite, and the gap between their efficiency margins |
| `GET /leaders?stat=...` | ACC players ranked per game by `points`, `rebounds`, `assists`, `steals`, or `blocks`. Returns 400 for any other stat. |

Team names can be written the way ESPN or Torvik writes them, or as an abbreviation, and case does not matter: `virginia`, `NC State`, `N.C. State`, and `UVA` all work.

`DEPLOY.md` explains how the API is published on PythonAnywhere.

## Answers and reflection

The six answers are in section 4 of the notebook, and the decision log is in section 5. The reflection is in section 7 of the notebook.

## Repository layout

```
ACC Reality Check.ipynb   final notebook (outputs saved from one clean run)
acc.db                    the database the answers and the API came from
api/main.py               FastAPI app
api/requirements.txt
raw/torvik/               every ratings snapshot used
DEPLOY.md                 PythonAnywhere steps
tools/                    notebook source and test helpers
```
