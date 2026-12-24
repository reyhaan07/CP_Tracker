import csv
from datetime import datetime

from conftest import IST

from store import Store


def solve(key="1-A", at="2026-12-24T10:00:00+00:00", platform="Codeforces", **extra):
    return {"platform": platform, "key": key, "title": f"Problem {key}", "difficulty": "Easy",
            "rating": 900, "topics": "dp", "link": f"https://example.com/{key}",
            "epoch": datetime.fromisoformat(at).timestamp()} | extra


def reload(store):
    store.save()
    return Store(store.folder, store.tz)


def test_log_survives_a_round_trip_and_adds_nothing_twice(store):
    assert len(store.add([solve("1-A"), solve("1-B")])) == 2
    again = reload(store)
    assert not again.changed
    assert again.add([solve("1-A"), solve("1-B")]) == []
    assert not again.changed
    assert again.rows == store.rows


def test_newest_solve_is_on_top(store):
    store.add([solve("old", "2026-01-01T00:00:00+00:00"), solve("new", "2026-12-01T00:00:00+00:00")])
    store.save()
    with (store.folder / "solved.csv").open() as f:
        assert [r["key"] for r in csv.DictReader(f)] == ["new", "old"]


def test_a_late_night_solve_belongs_to_the_local_day(store):
    # 20:00 UTC is already 01:30 on the next day in India
    (row,) = store.add([solve(at="2026-12-24T20:00:00+00:00")])
    assert (row["date"], row["solved_at"]) == ("2026-12-25", "2026-12-24T20:00:00Z")


def test_rating_is_filled_in_once_the_judge_publishes_it(store):
    store.add([solve(difficulty="Unknown", rating=None)])
    assert store.add([solve(difficulty="Medium", rating=1500)]) == []
    (row,) = store.rows.values()
    assert (row["difficulty"], row["rating"]) == ("Medium", "1500")


def test_edits_made_by_hand_are_kept(store):
    store.add([solve(difficulty="Easy")])
    store.save()
    path = store.folder / "solved.csv"
    path.write_text(path.read_text().replace("Easy", "Hard"))
    again = Store(store.folder, IST)
    again.add([solve(difficulty="Easy")])
    assert [r["difficulty"] for r in again.rows.values()] == ["Hard"]


def test_activity_is_kept_for_one_year(store):
    store.merge_activity("Codeforces", {"2025-01-01": 4, "2025-12-25": 2})
    store.merge_activity("Codeforces", {"2026-12-24": 1})
    assert store.state["activity"]["Codeforces"] == {"2025-12-25": 2, "2026-12-24": 1}

    store.changed = False
    store.merge_activity("Codeforces", {"2025-01-01": 4, "2026-12-24": 1})
    assert not store.changed  # an old day coming by again is no news


def test_another_account_does_not_inherit_the_log(store):
    store.claim("Codeforces", "alice")
    store.claim("LeetCode", "alice")
    store.merge_activity("Codeforces", {"2026-12-24": 1})
    store.add([solve(), solve(platform="LeetCode", key="two-sum")])
    again = reload(store)
    again.claim("Codeforces", "bob")
    again.claim("LeetCode", "Alice")  # same account, other spelling
    assert [platform for platform, _ in again.rows] == ["LeetCode"]
    assert again.state["activity"] == {}


def test_a_sheet_added_later_gets_the_whole_history_once(store):
    store.add([solve("1-A"), solve("1-B")])
    again = reload(store)
    again.queue_for_sheet([])
    assert len(again.sheet_pending()) == 2
    again.sheet_done()
    again = reload(again)
    again.queue_for_sheet(again.add([solve("1-C")]))
    assert [r["key"] for r in again.sheet_pending()] == ["1-C"]
