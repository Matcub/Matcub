"""Draws the neofetch-style profile card (dark_mode.svg and light_mode.svg).

Run by .github/workflows/profile.yml every day so the uptime and stats stay
current. Locally: GITHUB_TOKEN=$(gh auth token) python3 today.py
"""

import datetime as dt
import json
import os
import urllib.request
from xml.sax.saxutils import escape

USER = "Matcub"
WIDTH = 62  # characters in each info line

# Edit these to change what the card says.
INFO = [
    ("OS", "macOS 27, iOS 27, watchOS 26"),
    ("Uptime", "{uptime}"),
    ("IDE", "Xcode, Claude Code, Arduino IDE"),
    ("Loves", "coding 💜"),
    None,
    ("Languages.Programming", "C, C++, Python, Swift, JavaScript"),
    ("Languages.Computer", "HTML, CSS, Markdown"),
    ("Languages.Real", "Bulgarian, English"),
    None,
    ("Hobbies.Software", "Websites, Apple Watch games"),
    ("Hobbies.Hardware", "Raspberry Pi, ESP32, Arduino"),
]

THEMES = {
    "dark": dict(bg="#282a36", text="#f8f8f2", key="#bd93f9", value="#50fa7b", dots="#6272a4"),
    "light": dict(bg="#f6f8fa", text="#24292f", key="#8250df", value="#1a7f37", dots="#8c959f"),
}

FONT_SIZE = 14
CHAR_W = FONT_SIZE * 0.6  # monospace advance width
LINE_H = 17
PAD = 24


def graphql(query, **variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        body = json.load(resp)
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch_stats():
    user = graphql(
        """query($login: String!) { user(login: $login) {
             createdAt
             followers { totalCount }
             repositoriesContributedTo { totalCount }
             repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
               totalCount nodes { stargazerCount } } } }""",
        login=USER,
    )["user"]
    created = dt.datetime.fromisoformat(user["createdAt"].replace("Z", "+00:00"))

    # Commit counts come per year at most, so add them up a year at a time.
    commits, start = 0, created
    now = dt.datetime.now(dt.timezone.utc)
    while start < now:
        end = min(start + dt.timedelta(days=365), now)
        commits += graphql(
            """query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) {
                 contributionsCollection(from: $from, to: $to) { totalCommitContributions } } }""",
            login=USER, **{"from": start.isoformat(), "to": end.isoformat()},
        )["user"]["contributionsCollection"]["totalCommitContributions"]
        start = end

    return {
        "created": created.date(),
        "repos": user["repositories"]["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
        "stars": sum(n["stargazerCount"] for n in user["repositories"]["nodes"]),
        "followers": user["followers"]["totalCount"],
        "commits": commits,
    }


def uptime(since, today):
    years, months, days = today.year - since.year, today.month - since.month, today.day - since.day
    if days < 0:
        months -= 1
        last_month_end = today.replace(day=1) - dt.timedelta(days=1)
        days += last_month_end.day
    if months < 0:
        years -= 1
        months += 12
    parts = [(years, "year"), (months, "month"), (days, "day")]
    return ", ".join(f"{n} {word}{'' if n == 1 else 's'}" for n, word in parts if n or word == "day")


def dotted(key, value, width):
    """One `. key: ....... value` line as (class, text) pieces."""
    wide = sum(1 for ch in value if ord(ch) > 0xFFFF)  # emoji take two columns
    used = len(f". {key}: ") + len(value) + wide + 1
    return [("dots", ". "), ("key", f"{key}:"), ("dots", " " + "." * max(width - used, 2) + " "), ("value", value)]


def header(title, width):
    return [("text", f"- {title} "), ("dots", "—" * (width - len(title) - 3))]


def info_lines(stats):
    lines = [[("text", f"{USER.lower()}@github "), ("dots", "—" * (WIDTH - len(USER) - 8))]]
    for item in INFO:
        if item is None:
            lines.append([("dots", ".")])
        else:
            key, value = item
            lines.append(dotted(key, value.format(uptime=uptime(stats["created"], dt.date.today())), WIDTH))
    lines.append([])
    lines.append(header("GitHub Stats", WIDTH))
    half = 30
    pairs = [
        (("Repos", f"{stats['repos']} {{Contributed: {stats['contributed']}}}"), ("Stars", str(stats["stars"]))),
        (("Commits", f"{stats['commits']:,}"), ("Followers", str(stats["followers"]))),
    ]
    for (k1, v1), (k2, v2) in pairs:
        right = dotted(k2, v2, WIDTH - half - 1)
        right[0] = ("dots", "| ")
        lines.append(dotted(k1, v1, half) + [("dots", " ")] + right)
    return lines


def render(theme, art, lines):
    c = THEMES[theme]
    art_cols = max(len(row) for row in art)
    info_x = PAD + art_cols * CHAR_W + 32
    width = round(info_x + WIDTH * CHAR_W + PAD)
    rows = max(len(art), len(lines))
    height = PAD * 2 + rows * LINE_H
    top = (len(art) - len(lines)) // 2  # centre the info beside the picture

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'font-family="ConsolasFallback,Consolas,Menlo,\'Courier New\',monospace" font-size="{FONT_SIZE}px">',
        f"<style>.text{{fill:{c['text']}}}.key{{fill:{c['key']}}}.value{{fill:{c['value']}}}.dots{{fill:{c['dots']}}}"
        "text,tspan{white-space:pre}</style>",
        f'<rect width="{width}" height="{height}" rx="15" fill="{c["bg"]}"/>',
        f'<text x="{PAD}" y="{PAD}" class="text" xml:space="preserve">',
    ]
    for i, row in enumerate(art):
        out.append(f'<tspan x="{PAD}" y="{PAD + (i + 1) * LINE_H - 4}">{escape(row)}</tspan>')
    out.append("</text>")
    out.append(f'<text x="{info_x}" y="{PAD}" xml:space="preserve">')
    for i, pieces in enumerate(lines):
        y = PAD + (top + i + 1) * LINE_H - 4
        spans = "".join(f'<tspan class="{cls}">{escape(s)}</tspan>' for cls, s in pieces)
        out.append(f'<tspan x="{info_x}" y="{y}">{spans}</tspan>')
    out.append("</text></svg>")
    return "\n".join(out) + "\n"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    lines = info_lines(fetch_stats())
    for theme in THEMES:
        with open(os.path.join(here, f"ascii_{theme}.txt"), encoding="utf-8") as f:
            art = f.read().rstrip("\n").split("\n")
        with open(os.path.join(here, f"{theme}_mode.svg"), "w", encoding="utf-8") as f:
            f.write(render(theme, art, lines))


if __name__ == "__main__":
    main()
