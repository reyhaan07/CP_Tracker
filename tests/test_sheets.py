import pytest

import config
from sheets import google_sheets as gs


def row(link, title="Two Sum"):
    return {"date": "2026-12-24", "title": title, "link": link, "difficulty": "Easy",
            "platform": "LeetCode", "topics": "Array"}


class FakeSheet:
    """Just enough of the Sheets API: columns to read, appends to look at."""

    def __init__(self, links=(), counts=()):
        self.columns = {"C": links, "G": counts}
        self.appended, self.ranges = [], []

    def spreadsheets(self):
        return self

    values = spreadsheets

    def get(self, spreadsheetId, range):
        self.ranges.append(range)
        cells = self.columns[range[-1]]
        return self._answer({"values": [[c] if c != "" else [] for c in cells]})

    def append(self, body, range, **options):
        assert options["insertDataOption"] == "INSERT_ROWS"
        self.ranges.append(range)
        self.appended += body["values"]
        return self._answer({})

    @staticmethod
    def _answer(value):
        return type("Request", (), {"execute": staticmethod(lambda: value)})


def test_count_continues_and_known_links_are_skipped(monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_SHEET_NAME", "REYHAAN S_IT")
    sheet = FakeSheet(links=["LINK", "https://a.com/1/"], counts=["COUNT", "73", "74", "", "total"])
    assert gs.SheetClient(sheet).sync([row("https://a.com/1"), row("https://a.com/2")]) == 1
    assert sheet.appended == [["24/12/26", "Two Sum", "https://a.com/2", "Easy", "LeetCode", "Array", 75]]
    assert set(sheet.ranges) == {"'REYHAAN S_IT'!C:C", "'REYHAAN S_IT'!G:G", "'REYHAAN S_IT'!A:G"}


def test_nothing_missing_means_no_write():
    sheet = FakeSheet(links=["https://a.com/1"], counts=["1"])
    assert gs.SheetClient(sheet).sync([row("https://a.com/1/")]) == 0
    assert sheet.appended == []


def test_a_title_cannot_become_a_formula():
    (out,) = gs.rows_to_append([row("https://a.com/1", title="=SUM(A:A)")], [], [])
    assert out[1] == "'=SUM(A:A)"
    assert out[-1] == 1


@pytest.mark.parametrize("cells, last", [([], 0), (["COUNT"], 0), (["1", "2"], 2), (["1,204"], 1204), (["9", "n/a"], 9)])
def test_last_count(cells, last):
    assert gs.last_count(cells) == last
