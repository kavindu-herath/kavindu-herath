import json
import os
import re
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "kavindu-herath")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
SVG_PATH = os.environ.get("SVG_PATH", "assets/profile-card.svg")

COLS = 39
ROWS = 7
CELL = 18
GAP = 25


def level_class(count: int) -> str:
    if count <= 0:
        return "c0"
    if count <= 2:
        return "c1"
    if count <= 5:
        return "c2"
    if count <= 10:
        return "c3"
    return "c4"


def fetch_weeks(username: str, token: str):
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "kavindu-herath-pulse-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], cal["weeks"]


def build_rects(weeks):
    # Take the last COLS weeks, pad left if fewer
    recent_weeks = weeks[-COLS:]
    if len(recent_weeks) < COLS:
        recent_weeks = [{"contributionDays": []}] * (COLS - len(recent_weeks)) + recent_weeks

    rects = []
    for col_idx, week in enumerate(recent_weeks):
        days = week.get("contributionDays", [])
        # Align to 7 rows (Sun=0 .. Sat=6)
        if len(days) < ROWS:
            days = [{"contributionCount": 0}] * (ROWS - len(days)) + days
        days = days[-ROWS:]

        x = col_idx * GAP
        for row_idx, day in enumerate(days):
            y = row_idx * GAP
            cls = level_class(int(day.get("contributionCount", 0)))
            rects.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3"/>')

    return "\n    ".join(rects)


def main():
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is missing")

    total, weeks = fetch_weeks(USERNAME, TOKEN)
    rects_xml = build_rects(weeks)

    with open(SVG_PATH, "r", encoding="utf-8") as f:
        svg = f.read()

    pattern = re.compile(
        r'(<g class="pulse-wrap"[^>]*>\s*).*?(\s*</g>)',
        re.DOTALL,
    )
    if not pattern.search(svg):
        raise RuntimeError('Could not find <g class="pulse-wrap"> in SVG')

    updated = pattern.sub(rf"\1{rects_xml}\2", svg, count=1)
    updated = re.sub(
        r"(BUILD &amp; COMMIT CADENCE)",
        f"{total} CONTRIBUTIONS · LAST 39 WKS",
        updated,
        count=1,
    )

    with open(SVG_PATH, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"Updated {SVG_PATH} with {total} contributions.")


if __name__ == "__main__":
    main()
