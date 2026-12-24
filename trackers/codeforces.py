"""
trackers/codeforces.py
----------------------
Codeforces has an official, documented API that needs no key for public data
(https://codeforces.com/apiHelp):

  user.status   submissions with full problem metadata and verdict
  user.info     rating, for the stats card

The first run reads the whole submission history. Later runs read the latest
200 submissions, which also brings the rating of recent contest problems:
Codeforces publishes it only some days after the contest.

"<contestId>-<index>" (e.g. "1850-A") is a problem's key.
"""

import logging

import requests

import config
from trackers import get_json, optional

logger = logging.getLogger("cp-tracker.codeforces")

API = "https://codeforces.com/api/"
RECENT = 200


def _call(method, **params):
    try:
        data = get_json(API + method, params=params)
    except requests.HTTPError as exc:
        # Codeforces explains a bad request in the body, e.g.
        # {"status": "FAILED", "comment": "handle: User with handle x not found"}
        try:
            comment = exc.response.json().get("comment")
        except Exception:
            comment = None
        raise RuntimeError(f"Codeforces: {comment or exc}") from exc
    if data.get("status") != "OK":
        raise RuntimeError(f"Codeforces: {data.get('comment') or data}")
    return data["result"]


def _link(contest_id, index):
    if contest_id is None:
        return "https://codeforces.com/problemset"
    if contest_id >= 100000:  # gym contests live under /gym/
        return f"https://codeforces.com/gym/{contest_id}/problem/{index}"
    return f"https://codeforces.com/problemset/problem/{contest_id}/{index}"


def _profile(handle):
    user = _call("user.info", handles=handle)[0]
    return {"rating": user.get("rating")}  # absent until the first rated contest


def fetch(handle, store):
    first_run = not store.known("Codeforces")
    params = {"handle": handle, "from": 1}
    if not first_run:
        params["count"] = RECENT
    submissions = _call("user.status", **params)
    store.add_activity("Codeforces", [s["creationTimeSeconds"] for s in submissions])

    solves = {}
    for sub in sorted(submissions, key=lambda s: s["creationTimeSeconds"]):
        if sub.get("verdict") != "OK":
            continue
        problem = sub["problem"]
        contest_id, index = problem.get("contestId"), problem.get("index", "")
        key = f"{contest_id if contest_id is not None else 'NA'}-{index}"
        if key in solves:
            continue  # the first accepted submission is the solve
        rating = problem.get("rating")
        solves[key] = {
            "platform": "Codeforces",
            "key": key,
            "title": problem.get("name") or key,
            "link": _link(contest_id, index),
            "difficulty": config.codeforces_difficulty(rating),
            "rating": rating,
            "topics": ", ".join(problem.get("tags") or []),
            "epoch": sub["creationTimeSeconds"],
        }

    profile = {}
    if config.SHOW_RATINGS:
        profile = optional("Codeforces rating", lambda: _profile(handle), {})
    logger.info("Codeforces: read %d submissions, %d solved problems among them",
                len(submissions), len(solves))
    return list(solves.values()), profile
