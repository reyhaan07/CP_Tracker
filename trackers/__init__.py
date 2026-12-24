"""
trackers package
----------------
One module per judge. Each has a `fetch(handle, store)` that returns
(solves, profile):

  solves    accepted problems as dicts ready for store.add(); returning a
            problem the log already has is harmless
  profile   small facts for the stats card (rating, totals), may be empty

and reports submissions per day to the store for the heatmap.

This file holds the HTTP plumbing they share: one session, and a bounded
exponential backoff so a hiccup on a judge's side never costs a run.
"""

import logging
import time

import requests

import config

logger = logging.getLogger("cp-tracker.http")

_session = requests.Session()
_session.headers.update({
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36 cp-tracker/2.0"
    ),
    "Accept": "application/json",
})

# HTTP statuses worth retrying (rate limits / transient server errors).
_RETRYABLE = {429, 500, 502, 503, 504}


def request_with_retry(method, url, **kwargs):
    """HTTP request that retries timeouts, dropped connections and the
    statuses above. A hard error such as 404 is raised at once: it will not
    heal by asking again."""
    kwargs.setdefault("timeout", config.REQUEST_TIMEOUT)

    for attempt in range(1, config.MAX_RETRIES + 1):
        try:
            resp = _session.request(method, url, **kwargs)
            resp.raise_for_status()
            return resp
        except (requests.ConnectionError, requests.Timeout,
                requests.HTTPError) as exc:
            status = getattr(exc.response, "status_code", None)
            if status is not None and status not in _RETRYABLE:
                raise
            if attempt == config.MAX_RETRIES:
                logger.error("Giving up on %s after %d attempts: %s", url, attempt, exc)
                raise
            delay = config.RETRY_BACKOFF_BASE * (2 ** (attempt - 1))
            logger.warning("%s failed (attempt %d/%d): %s. Retrying in %.0fs",
                           url, attempt, config.MAX_RETRIES, exc, delay)
            time.sleep(delay)


def get_json(url, **kwargs):
    return request_with_retry("GET", url, **kwargs).json()


def post_json(url, **kwargs):
    return request_with_retry("POST", url, **kwargs).json()


def optional(label, fn, default=None):
    """Run a fetch that only decorates the card. If it fails, the log still works."""
    try:
        return fn()
    except Exception as exc:
        logger.warning("Skipping %s: %s", label, exc)
        return default
