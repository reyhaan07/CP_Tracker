import pytest
from conftest import ac, cf

from trackers import atcoder, codeforces, leetcode


def by_key(solves):
    return {s["key"]: s for s in solves}


# -- LeetCode ----------------------------------------------------------------
def test_leetcode_solve_has_difficulty_topics_and_link(web, store, ratings):
    solves, profile = leetcode.fetch("me", store)
    two_sum = by_key(solves)["two-sum"]
    assert two_sum["difficulty"] == "Easy"
    assert two_sum["topics"] == "Array, Hash Table"
    assert two_sum["link"] == "https://leetcode.com/problems/two-sum/"
    assert profile == {"solved": 141, "easy": 71, "medium": 62, "hard": 8, "rating": 1743}


def test_leetcode_first_accepted_submission_counts(web, store):
    web.leetcode = [("two-sum", 1766500000), ("two-sum", 1766000000)]
    solves, _ = leetcode.fetch("me", store)
    assert [s["epoch"] for s in solves] == [1766000000]


def test_leetcode_does_not_ask_again_about_known_problems(web, store):
    store.add(leetcode.fetch("me", store)[0])
    web.calls.clear()
    assert leetcode.fetch("me", store)[0] == []
    assert not web.asked("topicTags")


def test_leetcode_details_that_failed_to_load_are_filled_in_later(web, store):
    details = web.questions.pop("3sum")
    store.add(leetcode.fetch("me", store)[0])
    row = store.rows[("LeetCode", "3sum")]
    assert (row["difficulty"], row["topics"]) == ("Unknown", "")

    web.questions["3sum"] = details
    assert store.add(leetcode.fetch("me", store)[0]) == []  # completed, not logged again
    assert (row["difficulty"], row["topics"]) == ("Medium", "Array, Two Pointers")


def test_leetcode_misspelled_name_is_an_error_not_an_empty_log(web, store):
    web.leetcode, web.totals = [], None
    with pytest.raises(RuntimeError, match="That user does not exist"):
        leetcode.fetch("me", store)


# -- Codeforces --------------------------------------------------------------
def test_codeforces_reads_everything_once_then_only_recent(web, store, ratings):
    solves, profile = codeforces.fetch("me", store)
    assert [s["key"] for s in solves] == ["1850-A"]  # the wrong answer is no solve
    assert profile == {"rating": 1432}
    assert "count" not in web.asked("user.status")[-1][1]

    store.add(solves)
    codeforces.fetch("me", store)
    assert web.asked("user.status")[-1][1]["count"] == 200


def test_codeforces_first_accepted_submission_counts(web, store):
    web.codeforces = [cf(1, "A", 300, rating=1000), cf(1, "A", 200, rating=1000)]
    assert [s["epoch"] for s in codeforces.fetch("me", store)[0]] == [200]


def test_codeforces_links(web, store):
    web.codeforces = [cf(1850, "A", 1), cf(104520, "B", 2)]
    links = [s["link"] for s in codeforces.fetch("me", store)[0]]
    assert links == ["https://codeforces.com/problemset/problem/1850/A",
                     "https://codeforces.com/gym/104520/problem/B"]


def test_codeforces_says_why_it_refused(web, store):
    with pytest.raises(RuntimeError, match="User with handle nobody not found"):
        codeforces.fetch("nobody", store)


# -- AtCoder -----------------------------------------------------------------
def test_atcoder_solve(web, store, ratings):
    (solve,), profile = atcoder.fetch("me", store)
    assert solve["title"] == "ABC300 C"
    assert solve["link"] == "https://atcoder.jp/contests/abc300/tasks/abc300_c"
    assert solve["difficulty"] == "Easy"
    assert profile == {"rating": 456}


def test_atcoder_reads_all_pages_and_continues_after_the_last_submission(web, store):
    web.atcoder = [ac(f"abc{n}_a", 1000 + n) for n in range(1234)]
    solves, _ = atcoder.fetch("me", store)
    assert len(solves) == 1234
    store.add(solves)
    assert store.cursor("AtCoder") == 1000 + 1233

    web.calls.clear()
    assert store.add(atcoder.fetch("me", store)[0]) == []
    assert web.asked("user/submissions")[0][1]["from_second"] == 2233 - 86400


def test_atcoder_failed_fetch_does_not_move_the_bookmark(web, store):
    web.down = {"user/submissions"}
    with pytest.raises(Exception):
        atcoder.fetch("me", store)
    assert store.cursor("AtCoder") is None


@pytest.mark.parametrize("raw, shown", [(1500, 1500), (400, 400), (350, 353), (-1000, 12), (None, None)])
def test_atcoder_shows_the_difficulty_the_site_shows(raw, shown):
    assert atcoder._shown_difficulty(raw) == shown


# -- submissions per day -------------------------------------------------------
def test_every_judge_reports_submissions_per_day(web, store):
    for judge in (leetcode, codeforces, atcoder):
        judge.fetch("me", store)
    assert store.state["activity"] == {
        "LeetCode": {"2025-12-23": 7, "2025-12-22": 2},
        "Codeforces": {"2025-12-21": 2},  # the wrong answer counts as practice
        "AtCoder": {"2025-12-20": 2},
    }


def test_overlapping_fetches_do_not_count_twice(web, store):
    for _ in range(2):
        codeforces.fetch("me", store)
        atcoder.fetch("me", store)
    web.atcoder.append(ac("abc301_a", 1766200002))
    web.codeforces.append(cf(1851, "A", 1766300200))
    codeforces.fetch("me", store)
    atcoder.fetch("me", store)
    assert store.state["activity"]["Codeforces"] == {"2025-12-21": 3}
    assert store.state["activity"]["AtCoder"] == {"2025-12-20": 3}


# -- shared ------------------------------------------------------------------
def test_ratings_are_not_even_fetched_unless_asked_for(web, store):
    assert leetcode.fetch("me", store)[1]["rating"] is None
    assert codeforces.fetch("me", store)[1] == atcoder.fetch("me", store)[1] == {}
    assert not web.asked("user.info") and not web.asked("history/json")


def test_a_missing_rating_costs_nothing_else(web, store, ratings):
    web.down = {"user.info", "history/json"}
    assert len(codeforces.fetch("me", store)[0]) == 1
    assert len(atcoder.fetch("me", store)[0]) == 1
