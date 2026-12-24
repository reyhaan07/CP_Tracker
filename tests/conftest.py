"""A fake internet: every judge answers from memory, in the shape of its real API."""

import json as json_module
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import trackers  # noqa: E402
from store import Store  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")


class Response:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


class FakeWeb:
    def __init__(self):
        self.calls = []
        self.down = set()
        # LeetCode: (slug, epoch) pairs, newest first as the site returns them
        self.leetcode = [("two-sum", 1766500000), ("3sum", 1766400000)]
        self.questions = {"two-sum": ("Easy", ["Array", "Hash Table"]),
                          "3sum": ("Medium", ["Array", "Two Pointers"])}
        self.totals = {"All": 141, "Easy": 71, "Medium": 62, "Hard": 8}
        self.calendar = {"1766448000": 7, "1766361600": 2}  # 23 and 22 Dec 2025, UTC
        self.codeforces = [cf(1850, "A", 1766300000, rating=800),
                           cf(1850, "B", 1766300100, verdict="WRONG_ANSWER")]
        self.atcoder = [ac("abc300_c", 1766200000), ac("abc300_d", 1766200001, "WA")]
        self.models = {"abc300_c": {"difficulty": 350}}

    def request(self, method, url, params=None, json=None, **_):
        params = params or {}
        self.calls.append((url, params, json))
        for name in self.down:
            if name in url:
                return Response({}, 503)
        if "leetcode.com" in url:
            return Response(self._leetcode(json["query"], json["variables"]))
        if "user.status" in url:
            if params["handle"] == "nobody":
                return Response({"status": "FAILED",
                                 "comment": "handle: User with handle nobody not found"}, 400)
            newest = sorted(self.codeforces, key=lambda s: -s["creationTimeSeconds"])
            return Response({"status": "OK", "result": newest[:params.get("count")]})
        if "user.info" in url:
            return Response({"status": "OK", "result": [{"handle": "x", "rating": 1432}]})
        if "user/submissions" in url:
            later = [s for s in self.atcoder if s["epoch_second"] >= params["from_second"]]
            return Response(sorted(later, key=lambda s: s["epoch_second"])[:500])
        if "problem-models" in url:
            return Response(self.models)
        if "history/json" in url:
            return Response([{"IsRated": True, "NewRating": 456}, {"IsRated": False, "NewRating": 456}])
        raise AssertionError(f"unexpected request to {url}")

    def _leetcode(self, query, variables):
        if "recentAcSubmissionList" in query:
            return {"data": {"recentAcSubmissionList": [
                {"id": str(t), "title": s.replace("-", " ").title(), "titleSlug": s,
                 "timestamp": str(t)} for s, t in self.leetcode][:20]}}
        if "matchedUser" in query and self.totals is None:
            return {"errors": [{"message": "That user does not exist."}],
                    "data": {"matchedUser": None}}
        if "matchedUser" in query:
            return {"data": {
                "matchedUser": {
                    "submitStatsGlobal": {"acSubmissionNum": [
                        {"difficulty": d, "count": n} for d, n in self.totals.items()]},
                    "userCalendar": {"submissionCalendar": json_module.dumps(self.calendar)}},
                "userContestRanking": {"rating": 1743.4}}}
        difficulty, topics = self.questions[variables["titleSlug"]]
        return {"data": {"question": {"difficulty": difficulty,
                                      "topicTags": [{"name": t} for t in topics]}}}

    def asked(self, part):
        return [c for c in self.calls if part in c[0] or part in str(c[2])]


def cf(contest, index, epoch, verdict="OK", rating=None, name="Some Problem"):
    problem = {"contestId": contest, "index": index, "name": name, "tags": ["math", "greedy"]}
    if rating is not None:
        problem["rating"] = rating
    return {"id": epoch, "creationTimeSeconds": epoch, "verdict": verdict, "problem": problem}


def ac(problem_id, epoch, result="AC"):
    return {"id": epoch, "epoch_second": epoch, "problem_id": problem_id,
            "contest_id": problem_id.rpartition("_")[0], "result": result}


@pytest.fixture
def web(monkeypatch):
    fake = FakeWeb()
    monkeypatch.setattr(trackers._session, "request", fake.request)
    monkeypatch.setattr("time.sleep", lambda s: None)
    return fake


@pytest.fixture
def ratings(monkeypatch):
    monkeypatch.setattr(config, "SHOW_RATINGS", True)


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "cp-tracker", IST)


@pytest.fixture
def settings(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "HANDLES", {"LeetCode": "me", "Codeforces": "me", "AtCoder": "me"})
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "cp-tracker")
    monkeypatch.setattr(config, "TIMEZONE", "Asia/Kolkata")
    monkeypatch.setattr(config, "GOOGLE_SHEET_ID", "")
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary"))
    return tmp_path
