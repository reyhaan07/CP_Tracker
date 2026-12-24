"""
sheets/google_sheets.py
-----------------------
Optional: keep a Google Sheet in step with the log, through a service account.

  * APPEND-ONLY. The only write is values.append with INSERT_ROWS, which adds
    rows below the table. Nothing here can edit or clear an existing cell.
  * COUNT CONTINUES. The last number in the COUNT column is the baseline, so a
    sheet you filled by hand up to 74 goes on with 75.
  * NO DUPLICATES. A problem whose link is already in the sheet is skipped,
    however that row got there.

The table's columns are
  DATE | PROGRAM TITLE | LINK | DIFFICULTY | PLATFORM | TOPIC | COUNT
"""

import base64
import json
import logging
from datetime import date

import config

logger = logging.getLogger("cp-tracker.sheets")

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def configured():
    return bool(config.GOOGLE_SHEET_ID)


def _credentials():
    from google.oauth2.service_account import Credentials

    raw = config.GOOGLE_SERVICE_ACCOUNT_JSON
    if raw:
        if not raw.startswith("{"):
            try:
                raw = base64.b64decode(raw).decode("utf-8")
            except Exception as exc:
                raise RuntimeError("The Google service account key is neither JSON "
                                   "nor base64-encoded JSON") from exc
        return Credentials.from_service_account_info(json.loads(raw), scopes=SCOPES)
    if config.GOOGLE_APPLICATION_CREDENTIALS:
        return Credentials.from_service_account_file(
            config.GOOGLE_APPLICATION_CREDENTIALS, scopes=SCOPES)
    raise RuntimeError("A Google Sheet is set, but no service account key")


def normalise(link):
    return str(link).strip().rstrip("/")


def last_count(cells):
    """Last cell of the COUNT column that is a number; 0 for a new table.
    Reading upwards steps over blank cells, headers and stray text."""
    for cell in reversed(cells):
        try:
            return int(float(str(cell).strip().replace(",", "")))
        except (ValueError, OverflowError):
            continue
    return 0


def _text(value):
    """USER_ENTERED lets Sheets parse the date column, but it would also run a
    title that starts like a formula. A leading apostrophe keeps it text."""
    return "'" + value if value[:1] in ("=", "+", "-", "@") else value


def rows_to_append(pending, count_cells, links):
    """The pure part: which rows are missing in the sheet, and their COUNT."""
    present = {normalise(link) for link in links}
    count = last_count(count_cells)
    rows = []
    for r in pending:
        if normalise(r["link"]) in present:
            continue
        present.add(normalise(r["link"]))
        count += 1
        rows.append([date.fromisoformat(r["date"]).strftime("%d/%m/%y"),
                     _text(r["title"]), r["link"], r["difficulty"], r["platform"],
                     r["topics"], count])
    return rows


class SheetClient:
    def __init__(self, service=None):
        if service is None:
            from googleapiclient.discovery import build
            service = build("sheets", "v4", credentials=_credentials(),
                            cache_discovery=False)
        self._values = service.spreadsheets().values()
        # Quoting makes tab names with spaces or symbols safe in A1 notation.
        self._tab = "'" + config.GOOGLE_SHEET_NAME.replace("'", "''") + "'"

    def _column(self, letter):
        got = self._values.get(spreadsheetId=config.GOOGLE_SHEET_ID,
                               range=f"{self._tab}!{letter}:{letter}").execute()
        return [row[0] for row in got.get("values", []) if row and str(row[0]).strip()]

    def sync(self, pending):
        """Append what the sheet does not have yet. Returns how many rows."""
        rows = rows_to_append(pending, self._column("G"), self._column("C"))
        if not rows:
            logger.info("Google Sheet: already has all %d waiting rows", len(pending))
            return 0
        self._values.append(
            spreadsheetId=config.GOOGLE_SHEET_ID,
            range=f"{self._tab}!A:G",
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body={"values": rows},
        ).execute()
        logger.info("Google Sheet: appended %d rows, COUNT is now %d", len(rows), rows[-1][-1])
        return len(rows)
