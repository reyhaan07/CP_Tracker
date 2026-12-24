"""
card.py
-------
Draws the stats card as plain SVG, with nothing but the standard library.

Everything on it only changes when you submit something. "Current streak: 12"
would be wrong by tomorrow unless a bot committed a new picture every day, so
the card shows the best streak and the date of the last solve instead.
"""

import bisect
import collections
from datetime import date, timedelta
from html import escape

import config

# Easy -> Hard and quiet -> busy day are both "more of the same thing", so each
# is one hue in steps, checked for contrast and even spacing on its background.
# The dark card uses GitHub's own dark background so it sits flush in a README.
THEMES = {
    "light": {
        "surface": "#ffffff", "border": "#e7e7e7", "ink": "#191919", "muted": "#666666",
        "empty": "#efefef", "unrated": "#c2c2c2",
        "difficulty": {"Easy": "#84b9f3", "Medium": "#257de0", "Hard": "#0f4a96"},
        "heat": ["#84b9f3", "#519ced", "#2370cd", "#0e3d7e"],
    },
    "dark": {
        "surface": "#0d1117", "border": "#30363d", "ink": "#efefef", "muted": "#9c9c9c",
        "empty": "#1f242c", "unrated": "#5c5c5c",
        "difficulty": {"Easy": "#9dc8f7", "Medium": "#338ced", "Hard": "#1757ac"},
        "heat": ["#1757ac", "#2370cd", "#519ced", "#9dc8f7"],
    },
}

WIDTH, PAD = 760, 24
FONT = "system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"
CELL, GAP = 11, 2


# -- numbers -----------------------------------------------------------------
def summarise(store, handles):
    rows = [r for r in store.rows.values() if r["platform"] in handles]
    platforms = []
    for name in handles:
        profile = store.state["profiles"].get(name, {})
        mine = collections.Counter(r["difficulty"] for r in rows if r["platform"] == name)
        if name == "LeetCode" and profile.get("solved"):
            # LeetCode only hands out the last 20 solves, but it does publish totals.
            split = {d: profile.get(d.lower(), 0) for d in ("Easy", "Medium", "Hard")}
            solved = profile["solved"]
        else:
            split = {d: mine[d] for d in ("Easy", "Medium", "Hard")}
            solved = sum(mine.values())
        platforms.append({"name": name, "solved": solved, "split": split,
                          "rating": profile.get("rating") if config.SHOW_RATINGS else None})
    days = collections.Counter()
    for name in handles:
        for day, n in store.state["activity"].get(name, {}).items():
            days[date.fromisoformat(day)] += n
    return {"total": sum(p["solved"] for p in platforms), "platforms": platforms,
            "days": days, "best_streak": best_streak(days),
            "last_solve": max((date.fromisoformat(r["date"]) for r in rows), default=None)}


def best_streak(days):
    best = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        best, previous = max(best, run), day
    return best


def heat_level(submissions):
    """0 for none, then 1-2, 3-5, 6-9 and 10 or more a day."""
    return bisect.bisect_right([1, 3, 6, 10], submissions)


# -- drawing -----------------------------------------------------------------
def _text(x, y, content, fill, size=12, weight=400, anchor="start"):
    return (f'<text x="{x:g}" y="{y:g}" fill="{fill}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(content))}</text>')


def _nice_day(day):
    return f"{day.day} {day:%b %Y}" if day else "never"


def _bar(x, y, width, height, platform, colors):
    """Difficulty split of one platform; 2px of surface separates the parts."""
    parts = [(d, n, colors["difficulty"][d]) for d, n in platform["split"].items()]
    parts.append(("no rating yet", platform["solved"] - sum(platform["split"].values()),
                  colors["unrated"]))
    parts = [p for p in parts if p[1] > 0]
    room = width - 2 * (len(parts) - 1)
    out, clip = [], f'bar-{platform["name"]}'
    out.append(f'<clipPath id="{clip}"><rect x="{x - 8:g}" y="{y:g}" width="{width + 8:g}" '
               f'height="{height}" rx="4"/></clipPath><g clip-path="url(#{clip})">')
    for label, n, color in parts:
        w = max(room * n / platform["solved"], 1)
        out.append(f'<rect x="{x:.1f}" y="{y:g}" width="{w:.1f}" height="{height}" '
                   f'fill="{color}"><title>{label}: {n}</title></rect>')
        x += w + 2
    return "".join(out) + "</g>"


def _platform_rows(data, y, c):
    out = []
    most = max((p["solved"] for p in data["platforms"]), default=0) or 1
    left, longest = PAD + 92, 250
    for p in data["platforms"]:
        out.append(_text(PAD, y + 11, p["name"], c["ink"], 13, 600))
        width = max(longest * p["solved"] / most, 6) if p["solved"] else 0
        if width:
            out.append(_bar(left, y, width, 14, p, c))
        out.append(_text(left + width + 8, y + 11.5, f'{p["solved"]:,}', c["ink"], 13, 600))
        facts = [f"{n:,} {d.lower()}" for d, n in p["split"].items() if n]
        if p["rating"]:
            facts.append(f'rating {p["rating"]:,}')
        out.append(_text(WIDTH - PAD, y + 11.5, " · ".join(facts), c["muted"], 12, 400, "end"))
        y += 28
    return out, y


def _heatmap(data, y, c):
    """One column per week, Sunday on top, ending with the last active day."""
    last = max(data["days"])
    start = last - timedelta(days=(last.weekday() + 1) % 7, weeks=52)
    left, step = PAD + 25, CELL + GAP  # 53 weeks end exactly at the right margin
    top = y + 34
    out = [_text(PAD, y + 10, "Submissions per day", c["ink"], 13, 600)]

    x = WIDTH - PAD
    out.append(_text(x, y + 10, "More", c["muted"], 11, 400, "end"))
    x -= 34 + 5 * step - GAP
    for i, color in enumerate([c["empty"], *c["heat"]]):
        out.append(f'<rect x="{x + i * step:g}" y="{y + 1:g}" width="{CELL}" height="{CELL}" '
                   f'rx="2" fill="{color}"/>')
    out.append(_text(x - 6, y + 10, "Less", c["muted"], 11, 400, "end"))

    for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        out.append(_text(PAD, top + row * step + 9, name, c["muted"], 10))
    labelled = -3
    for week in range(53):
        sunday = start + timedelta(weeks=week)
        first = next((d for d in (sunday + timedelta(days=i) for i in range(7)) if d.day == 1), None)
        if first and week - labelled >= 3 and week < 51:
            out.append(_text(left + week * step, top - 6, f"{first:%b}", c["muted"], 10))
            labelled = week
        for row in range(7):
            day = sunday + timedelta(days=row)
            if day > last:
                break
            n = data["days"].get(day, 0)
            level = heat_level(n)
            rect = (f'<rect x="{left + week * step}" y="{top + row * step}" width="{CELL}" '
                    f'height="{CELL}" rx="2" fill="{c["heat"][level - 1] if level else c["empty"]}"')
            out.append(f'{rect}><title>{n} on {_nice_day(day)}</title></rect>' if n else rect + "/>")
    return out, top + 7 * step


def render(store, handles, theme="light"):
    c = THEMES[theme]
    data = summarise(store, handles)

    # Hero number and the two facts beside it
    body = [_text(PAD, 58, f'{data["total"]:,}', c["ink"], 44, 650),
            _text(PAD, 80, "problems solved", c["muted"], 13)]
    x = WIDTH - PAD
    for label, value in (("last solve", _nice_day(data["last_solve"])),
                         ("best streak", f'{data["best_streak"]} day{"s" * (data["best_streak"] != 1)}')):
        body.append(_text(x, 56, value, c["ink"], 18, 600, "end"))
        body.append(_text(x, 80, label, c["muted"], 13, 400, "end"))
        x -= 150

    y = 112
    legend = PAD + 92
    for name, color in c["difficulty"].items():
        body.append(f'<rect x="{legend}" y="{y - 9}" width="10" height="10" rx="2" fill="{color}"/>')
        body.append(_text(legend + 15, y, name, c["muted"], 11))
        legend += 25 + 6.2 * len(name) + 8
    rows, y = _platform_rows(data, y + 12, c)
    body += rows
    if data["days"]:
        rows, y = _heatmap(data, y + 14, c)
        body += rows
    height = y + 18

    summary = ", ".join(f'{p["solved"]:,} on {p["name"]}' for p in data["platforms"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height:g}" '
        f'viewBox="0 0 {WIDTH} {height:g}" role="img" aria-labelledby="t d" font-family="{FONT}">'
        f'<title id="t">{data["total"]:,} competitive programming problems solved</title>'
        f'<desc id="d">{escape(summary)}. Best streak {data["best_streak"]} days, '
        f'last solve {_nice_day(data["last_solve"])}.</desc>'
        f'<rect x=".5" y=".5" width="{WIDTH - 1}" height="{height - 1:g}" rx="10" '
        f'fill="{c["surface"]}" stroke="{c["border"]}"/>' + "\n".join(body) + "</svg>\n")
