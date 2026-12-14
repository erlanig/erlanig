"""Generate activity-graph.svg: contributions of the last 31 days.

Run by GitHub Actions (needs GH_TOKEN and GH_LOGIN).
Local preview with fake data: python activity_graph.py --demo
"""
import json
import os
import random
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

DAYS = 31
W, H = 900, 300
PAD_L, PAD_R, PAD_T, PAD_B = 56, 28, 64, 44

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch(login, token):
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=DAYS)
    body = json.dumps({
        "query": QUERY,
        "variables": {"login": login, "from": start.isoformat(), "to": end.isoformat()},
    }).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "activity-graph",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(data["errors"])
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    by_day = {d["date"]: d["contributionCount"] for w in weeks for d in w["contributionDays"]}
    today = end.date()
    return [
        (today - timedelta(days=i), by_day.get((today - timedelta(days=i)).isoformat(), 0))
        for i in range(DAYS - 1, -1, -1)
    ]


def demo():
    today = datetime.now(timezone.utc).date()
    random.seed(7)
    return [(today - timedelta(days=i), random.choice([0, 0, 1, 2, 3, 5, 8])) for i in range(DAYS - 1, -1, -1)]


def render(series, login):
    counts = [c for _, c in series]
    step = max(1, -(-max(max(counts), 4) // 4))
    ymax = step * 4
    plot_w = W - PAD_L - PAD_R
    plot_h = H - PAD_T - PAD_B
    base = PAD_T + plot_h
    n = len(series)

    def x_at(i):
        return PAD_L + plot_w * i / (n - 1)

    def y_at(v):
        return PAD_T + plot_h * (1 - v / ymax)

    pts = [(x_at(i), y_at(c)) for i, (_, c) in enumerate(series)]
    d = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        mx = (x0 + x1) / 2
        d += f" C{mx:.1f} {y0:.1f} {mx:.1f} {y1:.1f} {x1:.1f} {y1:.1f}"
    area = f"{d} L{pts[-1][0]:.1f} {base:.1f} L{pts[0][0]:.1f} {base:.1f} Z"

    grid = ""
    for k in range(5):
        v = step * k
        y = y_at(v)
        grid += (
            f'<line x1="{PAD_L}" x2="{W - PAD_R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#30363d" stroke-dasharray="3 5"/>'
            f'<text x="{PAD_L - 10}" y="{y + 4:.1f}" text-anchor="end">{v}</text>'
        )

    xlabels = "".join(
        f'<text x="{x_at(i):.1f}" y="{base + 24:.1f}" text-anchor="middle">{dt.strftime("%b %d")}</text>'
        for i, (dt, _) in enumerate(series)
        if i % 5 == 0
    )

    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="#fff" stroke="#a78bfa" stroke-width="2"/>'
        for (x, y), (_, c) in zip(pts, series)
        if c > 0
    )

    total = sum(counts)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{total} kontribusi dalam {DAYS} hari terakhir">
  <title>{total} contributions in the last {DAYS} days</title>
  <defs>
    <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#a78bfa" stop-opacity=".35"/>
      <stop offset="1" stop-color="#a78bfa" stop-opacity="0"/>
    </linearGradient>
    <style>
      text {{ font-family: "Fira Code", ui-monospace, Menlo, Consolas, monospace; font-size: 12px; fill: #8b949e; }}
      .title {{ font-size: 18px; font-weight: 700; fill: #a78bfa; }}
      .sub {{ font-size: 12px; fill: #8b949e; }}
      .line {{ stroke-dasharray: 1; stroke-dashoffset: 1; animation: draw 2.2s ease-out forwards; }}
      .area {{ opacity: 0; animation: fade 1.2s ease-out 1.4s forwards; }}
      .dots {{ opacity: 0; animation: fade .8s ease-out 1.8s forwards; }}
      @keyframes draw {{ to {{ stroke-dashoffset: 0; }} }}
      @keyframes fade {{ to {{ opacity: 1; }} }}
      @media (prefers-reduced-motion: reduce) {{ .line, .area, .dots {{ animation: none; stroke-dashoffset: 0; opacity: 1; }} }}
    </style>
  </defs>
  <rect width="{W}" height="{H}" rx="10" fill="#0d1117"/>
  <text class="title" x="{PAD_L}" y="32">{total} contributions in the last {DAYS} days</text>
  <text class="sub" x="{PAD_L}" y="50">@{login}</text>
  {grid}
  {xlabels}
  <path class="area" d="{area}" fill="url(#fill)"/>
  <path class="line" pathLength="1" d="{d}" fill="none" stroke="#a78bfa" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
  <g class="dots">{dots}</g>
</svg>
"""


def main():
    if "--demo" in sys.argv:
        series, login = demo(), "erlanig"
    else:
        login = os.environ["GH_LOGIN"]
        series = fetch(login, os.environ["GH_TOKEN"])
    with open("activity-graph.svg", "w", encoding="utf-8") as f:
        f.write(render(series, login))
    print("activity-graph.svg written")


if __name__ == "__main__":
    main()
