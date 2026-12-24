# How it works

```
 LeetCode    ─┐                       ┌─▶  solved.csv, state.json, two cards ─▶ commit.sh pushes them
 Codeforces  ─┼─▶  main.py ─▶ store ──┤
 AtCoder     ─┘                       └─▶  Google Sheet (optional)
```

| File | Job |
|---|---|
| `action.yml` | The Action: installs, runs `main.py`, runs `commit.sh`. |
| `main.py` | One run from start to end. |
| `trackers/*.py` | One module per judge. |
| `store.py` | The log and what has to be remembered between runs. |
| `card.py` | Draws the card as SVG, using only the standard library. |
| `sheets/google_sheets.py` | Appends rows to a Google Sheet. |
| `commit.sh` | Commits the output folder. No change, no commit. |

## Decisions, and why

**The repo is the database.** Every Actions run starts on an empty machine, so whatever the next run needs has to be stored somewhere. A commit costs nothing and needs no account.

**Text files instead of SQLite.** The first version committed a SQLite file and a log file after every run. Git cannot merge two versions of a binary file, so this ended in conflicts, and the commit step was dropped. That had a side effect: GitHub counts a repo without commits for 60 days as abandoned and pauses its schedule, which happened twice. Now the state is a CSV and a JSON file that only the bot writes, and `commit.sh` rebases on top of anything that was pushed in the meantime.

**Nothing on the card goes stale by itself.** A "current streak" would be wrong the next morning unless a bot committed every day. The card shows the best streak and the date of the last solve, which only change when you submit something.

**Duplicates are stopped twice.** A solve is identified by site and problem, so solving something again adds nothing. Before anything goes to a sheet, links that are already in the sheet are left out, however they got there.

**Judges fail alone.** If one site is down, the others are logged and the next run catches up. The run only turns red when a person has to act: all sites failed, the sheet refused rows, or the settings are wrong.

## Where the data comes from

| Site | Source | Notes |
|---|---|---|
| Codeforces | [Official API](https://codeforces.com/apiHelp) `user.status` | Full history on the first run, later the last 200 submissions. That also fills in ratings, which Codeforces publishes some days after a contest. |
| LeetCode | GraphQL endpoint of the website | Unofficial, but the one every LeetCode tool uses. It returns the last 20 accepted submissions, lifetime totals, and submissions per day for one year. |
| AtCoder | [AtCoder Problems](https://github.com/kenkoooo/AtCoderProblems) | Community service. It has the submissions and difficulty estimates, but no topic tags. |

## Adding a judge

Create `trackers/yourjudge.py` with

```python
def fetch(handle, store):
    ...
    store.add_activity("YourJudge", [every submission's unix time])
    return solves, profile
```

where each solve is

```python
{"platform": "YourJudge", "key": "stable-id", "title": "…", "link": "https://…",
 "difficulty": "Easy" | "Medium" | "Hard" | "Unknown", "rating": 1400 or None,
 "topics": "dp, graphs", "epoch": 1766500000}
```

Then add it to `HANDLES` in `config.py`, `FETCHERS` in `main.py` and the inputs in `action.yml`, and teach the fake internet in `tests/conftest.py` its API.

## Running it on your machine

```bash
pip install -r requirements.txt python-dotenv
cp .env.example .env     # fill in your usernames
python main.py           # writes ./cp-tracker, commits nothing
```
