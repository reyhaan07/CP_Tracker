import collections
import xml.etree.ElementTree as ET
from datetime import date, datetime

import pytest

import card


def solve(day, platform="Codeforces", difficulty="Easy", n=0):
    return {"platform": platform, "key": f"{day}-{n}", "title": "x", "difficulty": difficulty,
            "topics": "", "link": "l", "epoch": datetime.fromisoformat(f"{day}T06:00+00:00").timestamp()}


def texts(svg):
    return [t.text for t in ET.fromstring(svg).iter("{http://www.w3.org/2000/svg}text")]


@pytest.mark.parametrize("theme", card.THEMES)
def test_empty_log_still_draws(store, theme):
    assert "never" in texts(card.render(store, {"LeetCode": "me"}, theme))


def test_leetcode_total_comes_from_the_profile_not_from_the_last_20(store):
    store.add([solve("2026-12-24", "LeetCode"), solve("2026-12-24", n=1)])
    store.set_profile("LeetCode", {"solved": 1141, "easy": 571, "medium": 462, "hard": 108})
    shown = texts(card.render(store, {"LeetCode": "me", "Codeforces": "me"}))
    assert shown[0] == "1,142"
    assert "571 easy · 462 medium · 108 hard" in shown


@pytest.mark.parametrize("shown", [True, False])
def test_rating_is_drawn_only_if_wanted(store, monkeypatch, shown):
    monkeypatch.setattr(card.config, "SHOW_RATINGS", shown)
    store.set_profile("Codeforces", {"rating": 1432})
    assert ("rating 1,432" in card.render(store, {"Codeforces": "me"})) is shown


def test_platforms_you_do_not_track_stay_off_the_card(store):
    store.add([solve("2026-12-24", "AtCoder"), solve("2026-12-24")])
    shown = texts(card.render(store, {"Codeforces": "me"}))
    assert shown[0] == "1" and "AtCoder" not in shown


def test_best_streak():
    days = collections.Counter(date(2026, 1, d) for d in (1, 2, 3, 7, 8, 30, 31))
    days[date(2026, 2, 1)] = days[date(2026, 2, 2)] = 5
    assert card.best_streak(days) == 4  # 30 Jan to 2 Feb
    assert card.best_streak({}) == 0


def test_heatmap_covers_a_year_and_ends_on_the_last_active_day(store):
    store.merge_activity("Codeforces", {"2026-12-24": 3, "2025-12-28": 1})
    store.merge_activity("LeetCode", {"2026-12-24": 9, "2025-01-02": 5})
    svg = card.render(store, {"Codeforces": "me", "LeetCode": "me"})
    assert "12 on 24 Dec 2026" in svg and "1 on 28 Dec 2025" in svg
    assert "Jan 2025" not in svg


@pytest.mark.parametrize("submissions, level", [(0, 0), (1, 1), (2, 1), (3, 2), (6, 3), (9, 3), (10, 4), (99, 4)])
def test_heat_levels(submissions, level):
    assert card.heat_level(submissions) == level
