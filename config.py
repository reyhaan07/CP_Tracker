"""
config.py
---------
Settings, read once from environment variables. The GitHub Action fills them
from its `with:` inputs; for a local run they come from the shell or `.env`.

An input or secret that was never set reaches the program as an EMPTY STRING,
not as a missing variable, so `os.getenv(name, default)` would never use its
default there. `_env` treats "" as "not set".
"""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # optional, only useful for local runs


def _env(name, default=""):
    return (os.getenv(name) or "").strip() or default


# --------------------------------------------------------------------------
# Accounts: any one of them is enough, a blank platform is skipped
# --------------------------------------------------------------------------
HANDLES = {
    "LeetCode": _env("LEETCODE_USERNAME"),
    "Codeforces": _env("CODEFORCES_HANDLE"),
    "AtCoder": _env("ATCODER_USERNAME"),
}

# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------
# Relative to the working directory, which in the Action is YOUR repository.
OUTPUT_DIR = Path(_env("OUTPUT_DIR", "cp-tracker"))

# Decides which calendar day a solve belongs to (e.g. Asia/Kolkata).
TIMEZONE = _env("TIMEZONE", "UTC")

# Contest ratings on the card. Off unless asked for: not everybody wants a
# first-month rating on their profile.
SHOW_RATINGS = _env("SHOW_RATINGS").lower() == "true"


def timezone():
    try:
        return ZoneInfo(TIMEZONE)
    except Exception:
        raise SystemExit(
            f"Unknown timezone {TIMEZONE!r}. Use a name like Asia/Kolkata, "
            "Europe/Berlin or America/New_York."
        )


# --------------------------------------------------------------------------
# Google Sheet (optional)
# --------------------------------------------------------------------------
# The service account key is either the raw JSON or the same JSON in base64,
# which survives being pasted into a one-line secret.
GOOGLE_SHEET_ID = _env("GOOGLE_SHEET_ID")
GOOGLE_SHEET_NAME = _env("GOOGLE_SHEET_NAME", "Sheet1")
GOOGLE_SERVICE_ACCOUNT_JSON = _env("GOOGLE_SERVICE_ACCOUNT_JSON")
GOOGLE_APPLICATION_CREDENTIALS = _env("GOOGLE_APPLICATION_CREDENTIALS")

# --------------------------------------------------------------------------
# Networking
# --------------------------------------------------------------------------
REQUEST_TIMEOUT = int(_env("REQUEST_TIMEOUT", "30"))
MAX_RETRIES = int(_env("MAX_RETRIES", "4"))
RETRY_BACKOFF_BASE = float(_env("RETRY_BACKOFF_BASE", "2"))  # seconds

LOG_LEVEL = _env("LOG_LEVEL", "INFO")


# --------------------------------------------------------------------------
# Difficulty: one Easy/Medium/Hard scale for three sites
# --------------------------------------------------------------------------
# LeetCode labels its problems itself. Codeforces and AtCoder publish a number,
# which is kept in the log's `rating` column next to the label.
def codeforces_difficulty(rating):
    if rating is None:
        return "Unknown"
    if rating <= 1200:
        return "Easy"
    if rating <= 1800:
        return "Medium"
    return "Hard"


def atcoder_difficulty(rating):
    if rating is None:
        return "Unknown"
    if rating <= 800:
        return "Easy"
    if rating <= 1600:
        return "Medium"
    return "Hard"
