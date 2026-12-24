"""
trackers/leetcode.py
--------------------
LeetCode has no official API. Its website runs on a GraphQL endpoint that is
publicly readable for profile data; three queries are used:

  recentAcSubmissionList   the latest ACCEPTED submissions. LeetCode returns
                           at most 20, whatever limit is asked for, so this
                           log can only start with your last 20 solves and
                           then grows from there.
  matchedUser              lifetime solved counts per difficulty, contest
                           rating and submissions per day, for the stats card.
  question                 difficulty and topic tags of one problem.

A problem's titleSlug is its key: stable, and unique per problem, so solving
the same problem twice never makes a second row.
"""

import json
import logging
from datetime import timezone

import config
from store import day_of
from trackers import optional, post_json

logger = logging.getLogger("cp-tracker.leetcode")

GRAPHQL_URL = "https://leetcode.com/graphql"

RECENT_AC_QUERY = """
query recentAcSubmissions($username: String!, $limit: Int!) {
  recentAcSubmissionList(username: $username, limit: $limit) {
    id
    title
    titleSlug
    timestamp
  }
}
"""

PROFILE_QUERY = """
query profile($username: String!) {
  matchedUser(username: $username) {
    submitStatsGlobal { acSubmissionNum { difficulty count } }
    userCalendar { submissionCalendar }
  }
  userContestRanking(username: $username) { rating }
}
"""

QUESTION_QUERY = """
query question($titleSlug: String!) {
  question(titleSlug: $titleSlug) {
    difficulty
    topicTags { name }
  }
}
"""

_HEADERS = {
    "Content-Type": "application/json",
    "Referer": "https://leetcode.com",
    "Origin": "https://leetcode.com",
}


def _graphql(query, **variables):
    data = post_json(GRAPHQL_URL, json={"query": query, "variables": variables},
                     headers=_HEADERS)
    if data.get("errors"):
        raise RuntimeError("LeetCode: " + "; ".join(
            str(e.get("message", e)) for e in data["errors"]))
    return data.get("data") or {}


def _question(slug):
    """Losing the metadata must not lose the solve, hence the fallbacks."""
    q = optional(f"details of {slug}",
                 lambda: _graphql(QUESTION_QUERY, titleSlug=slug).get("question")) or {}
    return (q.get("difficulty") or "Unknown",
            ", ".join(t["name"] for t in q.get("topicTags") or []))


def _profile(username, store):
    data = _graphql(PROFILE_QUERY, username=username)
    user = data.get("matchedUser") or {}

    # A JSON object inside a string: {"<midnight UTC>": submissions}. It covers
    # the past year, so the heatmap is complete from the first run on.
    calendar = json.loads((user.get("userCalendar") or {}).get("submissionCalendar") or "{}")
    store.merge_activity("LeetCode", {day_of(e, timezone.utc): n for e, n in calendar.items()})

    counts = {c["difficulty"]: c["count"]
              for c in (user.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []}
    rating = (data.get("userContestRanking") or {}).get("rating")
    return {
        "solved": counts.get("All"),
        "easy": counts.get("Easy"),
        "medium": counts.get("Medium"),
        "hard": counts.get("Hard"),
        "rating": round(rating) if rating and config.SHOW_RATINGS else None,
    }


def fetch(username, store):
    data = _graphql(RECENT_AC_QUERY, username=username, limit=20)
    recent = data.get("recentAcSubmissionList") or []
    known = store.known("LeetCode")

    solves, seen = [], set()
    # Oldest first: if a problem was accepted twice, the first time is the solve.
    for sub in sorted(recent, key=lambda s: int(s["timestamp"])):
        slug = sub["titleSlug"]
        if slug in seen or slug in known:
            continue
        seen.add(slug)
        difficulty, topics = _question(slug)
        solves.append({
            "platform": "LeetCode",
            "key": slug,
            "title": sub.get("title") or slug,
            "link": f"https://leetcode.com/problems/{slug}/",
            "difficulty": difficulty,
            "topics": topics,
            "epoch": int(sub["timestamp"]),
        })

    if recent:
        profile = optional("LeetCode profile totals", lambda: _profile(username, store), {})
    else:
        # The query above answers a misspelled name with an empty list. Only
        # this one says "That user does not exist.", so here it may not fail.
        profile = _profile(username, store)
    logger.info("LeetCode: %d recent solves, %d new", len(recent), len(solves))
    return solves, profile
