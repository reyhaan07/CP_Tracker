import json

import pytest
from conftest import cf

import config
import main
from sheets import google_sheets


def files(settings):
    return {p.name: p.read_bytes() for p in (settings / "cp-tracker").glob("*")}


def test_first_run_writes_the_log_and_both_cards(web, settings):
    assert main.main() == 0
    out = files(settings)
    assert set(out) == {"solved.csv", "state.json", "card-light.svg", "card-dark.svg"}
    assert out["solved.csv"].count(b"\n") == 1 + 4
    assert "message=Log 4 solved problems (AtCoder 1, Codeforces 1, LeetCode 2)" in (settings / "output").read_text()
    assert "[Two Sum](https://leetcode.com/problems/two-sum/)" in (settings / "summary").read_text()


def test_nothing_new_leaves_every_file_untouched(web, settings):
    main.main()
    before = files(settings)
    assert main.main() == 0
    assert files(settings) == before


def test_one_judge_down_does_not_stop_the_others(web, settings):
    web.down = {"codeforces.com"}
    assert main.main() == 0
    assert b"Codeforces" not in files(settings)["solved.csv"]
    web.down = set()
    assert main.main() == 0
    assert b"1850-A" in files(settings)["solved.csv"]


def test_every_judge_down_is_a_failure_and_writes_nothing(web, settings):
    web.down = {"leetcode.com", "codeforces.com", "kenkoooo.com"}
    assert main.main() == 1
    assert files(settings) == {}


def test_only_the_accounts_you_give_are_asked(web, settings, monkeypatch):
    monkeypatch.setattr(config, "HANDLES", {"LeetCode": "", "Codeforces": "me", "AtCoder": ""})
    assert main.main() == 0
    assert not web.asked("leetcode.com") and not web.asked("kenkoooo.com")


def test_no_account_at_all_is_a_failure(web, settings, monkeypatch):
    monkeypatch.setattr(config, "HANDLES", {"LeetCode": "", "Codeforces": "", "AtCoder": ""})
    assert main.main() == 1


def test_unknown_timezone_is_explained(web, settings, monkeypatch):
    monkeypatch.setattr(config, "TIMEZONE", "IST+5")
    with pytest.raises(SystemExit, match="Asia/Kolkata"):
        main.main()


def test_rows_wait_for_the_sheet_until_google_takes_them(web, settings, monkeypatch):
    sent = []

    class Client:
        broken = True

        def sync(self, pending):
            if Client.broken:
                raise RuntimeError("You are trying to edit a protected cell")
            sent.append([r["key"] for r in pending])

    monkeypatch.setattr(config, "GOOGLE_SHEET_ID", "sheet")
    monkeypatch.setattr(google_sheets, "SheetClient", Client)

    assert main.main() == 1  # a person has to look at the protected sheet...
    assert files(settings)["solved.csv"].count(b"\n") == 5  # ...but the log is safe
    assert "protected cell" in (settings / "summary").read_text()

    web.codeforces.append(cf(2000, "C", 1766600000, rating=1300))
    Client.broken = False
    assert main.main() == 0
    assert sent == [["abc300_c", "1850-A", "3sum", "two-sum", "2000-C"]]  # oldest first
    assert json.loads(files(settings)["state.json"])["sheet_pending"] == []

    assert main.main() == 0
    assert len(sent) == 1


@pytest.mark.parametrize("new, message", [
    ([], "Update CP stats"),
    ([{"platform": "LeetCode"}], "Log 1 solved problem (LeetCode 1)"),
])
def test_commit_message(new, message):
    assert main.commit_message(new) == message
