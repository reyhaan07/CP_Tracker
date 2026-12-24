"""
trackers/atcoder.py
-------------------
AtCoder has no submissions API. AtCoder Problems by @kenkoooo is the community
service that practically every AtCoder tool relies on:

  /atcoder-api/v3/user/submissions?user=&from_second=
      up to 500 submissions from that second on, oldest first
  /resources/problem-models.json
      the difficulty estimate of each problem

The time of the last submission is remembered, so later runs only ask from the
day before it (a whole day, so that day's submissions are counted completely).
kenkoooo asks API users to pause for a second between requests; we do.

The problem id (e.g. "abc300_c") is the key. AtCoder publishes no topic tags.
"""

import logging
import math
import time

import config
from trackers import get_json, optional

logger = logging.getLogger("cp-tracker.atcoder")

SUBMISSIONS_URL = "https://kenkoooo.com/atcoder/atcoder-api/v3/user/submissions"
MODELS_URL = "https://kenkoooo.com/atcoder/resources/problem-models.json"
RATING_URL = "https://atcoder.jp/users/{}/history/json"

PAGE_LIMIT = 500
ONE_DAY = 86400


def _title(problem_id):
    """'abc300_c' -> 'ABC300 C'"""
    contest, _, task = problem_id.rpartition("_")
    return f"{contest.upper()} {task.upper()}" if contest else problem_id


def _shown_difficulty(raw):
    """The number AtCoder Problems displays: estimates under 400 are squeezed
    into 0-400, because the raw scale runs into the negative thousands."""
    if raw is None:
        return None
    return round(raw if raw >= 400 else 400 / math.exp(1 - raw / 400))


def _profile(user):
    history = get_json(RATING_URL.format(user))
    rated = [c["NewRating"] for c in history if c.get("IsRated")]
    return {"rating": rated[-1] if rated else None}


def _submissions(user, since):
    while True:
        page = get_json(SUBMISSIONS_URL, params={"user": user, "from_second": since})
        if not isinstance(page, list):
            raise RuntimeError(f"AtCoder Problems: unexpected answer {page!r:.200}")
        yield from page
        if len(page) < PAGE_LIMIT:
            return
        since = max(s["epoch_second"] for s in page) + 1
        time.sleep(1)


def fetch(user, store):
    last = store.cursor("AtCoder")
    submissions = list(_submissions(user, last - ONE_DAY if last else 0))
    if not submissions and not last:
        logger.warning("AtCoder Problems knows no submissions of %s. Is the name right?", user)
    store.add_activity("AtCoder", [s["epoch_second"] for s in submissions])

    known = store.known("AtCoder")
    accepted = {}
    for sub in sorted(submissions, key=lambda s: s["epoch_second"]):
        if sub.get("result") == "AC" and sub["problem_id"] not in known:
            accepted.setdefault(sub["problem_id"], sub)

    models = optional("AtCoder difficulties", lambda: get_json(MODELS_URL), {}) if accepted else {}
    solves = []
    for problem_id, sub in accepted.items():
        raw = (models.get(problem_id) or {}).get("difficulty")
        solves.append({
            "platform": "AtCoder",
            "key": problem_id,
            "title": _title(problem_id),
            "link": f"https://atcoder.jp/contests/{sub['contest_id']}/tasks/{problem_id}",
            "difficulty": config.atcoder_difficulty(raw),
            "rating": _shown_difficulty(raw),
            "topics": "",
            "epoch": sub["epoch_second"],
        })

    # Only a completed fetch may move the bookmark, or a failed run would skip solves.
    if submissions:
        store.set_cursor("AtCoder", max(s["epoch_second"] for s in submissions))

    profile = {}
    if config.SHOW_RATINGS:
        profile = optional("AtCoder rating", lambda: _profile(user), {})
    logger.info("AtCoder: read %d submissions, %d new solves",
                len(submissions), len(solves))
    return solves, profile
