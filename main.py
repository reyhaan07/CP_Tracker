"""
main.py
-------
One run of CP Tracker:

  1. Ask each configured judge for accepted problems. They are independent: if
     one is down, the others are still logged and the next run catches up.
  2. Add what is new to the log (store.py).
  3. Append it to the Google Sheet, if one is configured.
  4. If anything changed, write solved.csv, state.json and the stats cards.

The workflow then commits the output folder. Nothing changed means no commit.

Exit code 1 means a person has to look: every judge failed, the Google Sheet
refused the rows, or the settings are unusable. One judge being down is normal
and stays green.
"""

import collections
import logging
import os
import sys

import card
import config
from sheets import google_sheets
from store import Store
from trackers import atcoder, codeforces, leetcode

logger = logging.getLogger("cp-tracker.main")

FETCHERS = {
    "LeetCode": leetcode.fetch,
    "Codeforces": codeforces.fetch,
    "AtCoder": atcoder.fetch,
}


def fetch_all(handles, store):
    """Returns (new rows, {platform: error})."""
    new, failed = [], {}
    for platform, handle in handles.items():
        store.claim(platform, handle)
        try:
            solves, profile = FETCHERS[platform](handle, store)
        except Exception as exc:
            logger.error("%s failed, the next run will retry: %s", platform, exc)
            failed[platform] = str(exc)
            continue
        new += store.add(solves)
        store.set_profile(platform, profile)
    return sorted(new, key=lambda r: r["solved_at"]), failed


def sync_sheet(new, store):
    """Rows leave the queue only after Google confirmed them. Returns an error or None."""
    if not google_sheets.configured():
        return None
    store.queue_for_sheet(new)
    pending = store.sheet_pending()
    if not pending:
        return None
    try:
        google_sheets.SheetClient().sync(pending)
    except Exception as exc:
        logger.error("Google Sheet failed, %d rows stay queued: %s", len(pending), exc)
        store.changed = True  # remember the queue
        return str(exc)
    store.sheet_done()
    return None


def commit_message(new):
    if not new:
        return "Update CP stats"
    per_platform = collections.Counter(r["platform"] for r in new)
    detail = ", ".join(f"{p} {n}" for p, n in per_platform.items())
    return f"Log {len(new)} solved problem{'s' if len(new) != 1 else ''} ({detail})"


def report(new, failed, sheet_error):
    """The page GitHub shows for the run, and the commit message for the workflow."""
    lines = [f"### {commit_message(new) if new else 'No new solves'}", ""]
    if new:
        lines += ["| Date | Problem | Difficulty | Platform |", "|---|---|---|---|"]
        lines += ["| {date} | [{t}]({link}) | {difficulty} | {platform} |".format(
                      t=r["title"].replace("|", "\\|"), **r) for r in reversed(new[-50:])]
        if len(new) > 50:
            lines.append(f"\n…and {len(new) - 50} older ones, all in `solved.csv`.")
    lines += [f"\n> **{platform} failed:** {error}" for platform, error in failed.items()]
    if sheet_error:
        lines.append(f"\n> **Google Sheet failed:** {sheet_error}")

    for variable, text in (("GITHUB_STEP_SUMMARY", "\n".join(lines) + "\n"),
                           ("GITHUB_OUTPUT", f"message={commit_message(new)}\nnew={len(new)}\n")):
        if os.getenv(variable):
            with open(os.environ[variable], "a", encoding="utf-8") as f:
                f.write(text)


def main():
    logging.basicConfig(stream=sys.stdout, level=config.LOG_LEVEL.upper(),
                        format="%(levelname)-7s %(message)s")
    handles = {p: h for p, h in config.HANDLES.items() if h}
    if not handles:
        logger.error("No account set. Give at least one of leetcode, codeforces, atcoder.")
        return 1

    store = Store(config.OUTPUT_DIR, config.timezone())
    new, failed = fetch_all(handles, store)
    sheet_error = sync_sheet(new, store)

    if store.changed and len(failed) < len(handles):
        store.save()
        for theme in card.THEMES:
            (config.OUTPUT_DIR / f"card-{theme}.svg").write_text(
                card.render(store, handles, theme), encoding="utf-8")

    report(new, failed, sheet_error)
    logger.info("%s", commit_message(new) if new else "No new solves")
    return 1 if sheet_error or len(failed) == len(handles) else 0


if __name__ == "__main__":
    sys.exit(main())
