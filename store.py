"""
store.py
--------
The tracker's memory: two text files that the workflow commits to your repo.

  solved.csv   one row per solved problem, newest first. This is the log
               itself: GitHub shows it as a searchable table, any spreadsheet
               opens it, and an edit you make by hand is kept.

  state.json   everything else: whose log this is, submissions per day for the
               heatmap, ratings and totals, where the AtCoder fetch left off,
               and which rows still have to reach the Google Sheet.

Why text and not a database file? Every run commits these files. Git can diff
and merge text, so a push from your laptop and a push from the bot combine
cleanly. Two versions of a binary SQLite file can only conflict.
"""

import collections
import csv
import json
import logging
from datetime import date, datetime, timedelta, timezone

logger = logging.getLogger("cp-tracker.store")

FIELDS = ["date", "platform", "title", "difficulty", "rating", "topics",
          "link", "solved_at", "key"]


def iso_utc(epoch_seconds):
    return datetime.fromtimestamp(int(epoch_seconds), tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def day_of(epoch_seconds, tz):
    """The calendar day in `tz`, as 2026-12-24."""
    return datetime.fromtimestamp(int(epoch_seconds), tz=tz).date().isoformat()


class Store:
    def __init__(self, folder, tz):
        self.folder = folder
        self.tz = tz
        self.rows = {}  # (platform, key) -> row
        self.state = {"handles": {}, "cursors": {}, "profiles": {},
                      "activity": {}, "sheet_pending": None}
        self.changed = False
        self._load()

    # -- files -------------------------------------------------------------
    def _load(self):
        log, state = self.folder / "solved.csv", self.folder / "state.json"
        if state.exists():
            self.state.update(json.loads(state.read_text(encoding="utf-8")))
        if log.exists():
            with log.open(newline="", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    self.rows[(row["platform"], row["key"])] = row
        else:
            self.changed = True  # first run: write the files even if empty

    def save(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        with (self.folder / "solved.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, FIELDS, lineterminator="\n",
                                    extrasaction="ignore")
            writer.writeheader()
            writer.writerows(self.newest_first())
        (self.folder / "state.json").write_text(
            json.dumps(self.state, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")

    # -- rows --------------------------------------------------------------
    def newest_first(self):
        return sorted(self.rows.values(),
                      key=lambda r: (r["solved_at"], r["platform"], r["key"]),
                      reverse=True)

    def known(self, platform):
        """Problems that need no second look: logged, with their difficulty."""
        return {key for (p, key), row in self.rows.items()
                if p == platform and row["difficulty"] != "Unknown"}

    def add(self, solves):
        """Record new solves, return the ones that really were new.

        A row without a difficulty is completed when a later fetch knows it:
        contest problems get their rating days later, and LeetCode's details
        can fail to load."""
        new = []
        for solve in solves:
            row = {f: str(solve.get(f) or "") for f in FIELDS}
            if solve.get("rating") is not None:
                row["rating"] = str(solve["rating"])
            row["date"] = day_of(solve["epoch"], self.tz)
            row["solved_at"] = iso_utc(solve["epoch"])
            ident = (row["platform"], row["key"])
            old = self.rows.get(ident)
            if old is None:
                self.rows[ident] = row
                new.append(row)
                self.changed = True
            elif old["difficulty"] == "Unknown" and row["difficulty"] != "Unknown":
                old.update(difficulty=row["difficulty"], rating=row["rating"],
                           topics=row["topics"] or old["topics"])
                self.changed = True
        return new

    # -- state -------------------------------------------------------------
    def claim(self, platform, handle):
        """Note whose log this is. If the handle changed (a renamed account, or
        a fork that came with somebody else's log) start that platform afresh."""
        before = self.state["handles"].get(platform)
        if before and before.lower() != handle.lower():
            logger.warning("%s account changed from %s to %s: starting a new log for it "
                           "(the old rows stay in the git history)",
                           platform, before, handle)
            for ident in [i for i in self.rows if i[0] == platform]:
                del self.rows[ident]
            for part in ("cursors", "profiles", "activity"):
                self.state[part].pop(platform, None)
        if before != handle:
            self.state["handles"][platform] = handle
            self.changed = True

    def cursor(self, platform):
        return self.state["cursors"].get(platform)

    def set_cursor(self, platform, value):
        self.state["cursors"][platform] = value

    def add_activity(self, platform, epochs):
        """Count submissions per day. Fetches overlap, so a day can be seen
        whole or cut off, but never with too many: the highest count is right."""
        seen = collections.Counter(day_of(e, self.tz) for e in epochs)
        self.merge_activity(platform, seen)

    def merge_activity(self, platform, per_day):
        days = self.state["activity"].get(platform, {})
        merged = days | {day: n for day, n in per_day.items() if n > days.get(day, 0)}
        if merged:  # the heatmap shows one year
            oldest = (date.fromisoformat(max(merged)) - timedelta(days=371)).isoformat()
            merged = {day: n for day, n in merged.items() if day >= oldest}
        if merged != days:
            self.state["activity"][platform] = merged
            self.changed = True

    def set_profile(self, platform, profile):
        profile = {k: v for k, v in profile.items() if v is not None}
        if profile and profile != self.state["profiles"].get(platform):
            self.state["profiles"][platform] = profile
            self.changed = True

    # -- Google Sheet queue --------------------------------------------------
    def queue_for_sheet(self, new_rows):
        """None means this log never met a sheet, so everything has to go."""
        if self.state["sheet_pending"] is None:
            self.state["sheet_pending"] = [list(i) for i in self.rows]
            self.changed = True
        else:
            self.state["sheet_pending"] += [[r["platform"], r["key"]] for r in new_rows]

    def sheet_pending(self):
        rows = [self.rows[tuple(i)] for i in self.state["sheet_pending"] or []
                if tuple(i) in self.rows]
        return sorted(rows, key=lambda r: r["solved_at"])  # oldest first

    def sheet_done(self):
        if self.state["sheet_pending"]:
            self.state["sheet_pending"] = []
            self.changed = True
