#!/usr/bin/env python3
"""Generate a local SVG from public GitHub repository and pull request counts."""
import datetime
import html
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USERNAME = "Gaushik2008"


def api(path, params):
    url = "https://api.github.com/" + path + "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-stats-refresh"}
    if os.environ.get("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def public_repositories():
    repos = []
    for page in range(1, 101):
        batch = api(f"users/{USERNAME}/repos", {"type": "owner", "per_page": 100, "page": page})
        repos.extend(r for r in batch if not r["private"])
        if len(batch) < 100:
            return repos
    raise RuntimeError("Repository pagination limit reached")


def collect():
    repos = public_repositories()
    prs = api("search/issues", {"q": f"author:{USERNAME} is:pr is:public", "per_page": 1})
    if prs.get("incomplete_results"):
        raise RuntimeError("Incomplete pull request search; keeping the last successful card")
    return {
        "public_repos": len(repos),
        "active_repos": sum(not r["archived"] for r in repos),
        "public_prs": prs["total_count"],
        "stars": sum(r["stargazers_count"] for r in repos if not r["fork"]),
        "forks": sum(r["forks_count"] for r in repos if not r["fork"]),
        "date": datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
    }


def render(data):
    labels = [
        ("Public repositories", "public_repos"),
        ("Active repositories", "active_repos"),
        ("Public pull requests", "public_prs"),
        ("Stars received", "stars"),
        ("Forks received", "forks"),
    ]
    rows = []
    for i, (label, key) in enumerate(labels):
        y = 53 + i * 19
        value = data[key]
        if type(value) is not int or value < 0:
            raise ValueError(f"Invalid metric: {key}")
        rows.append(f'<circle cx="23" cy="{y-4}" r="3.5" fill="#7dcfff"/>'
                    f'<text x="34" y="{y}" class="label">{label}</text>'
                    f'<text x="274" y="{y}" class="value" text-anchor="end">{value:,}</text>')
    date = datetime.date.fromisoformat(data["date"]).isoformat()
    description = html.escape("; ".join(f"{label}: {data[key]:,}" for label, key in labels))
    return '\n'.join([
        '<svg xmlns="http://www.w3.org/2000/svg" width="330" height="170" viewBox="0 0 330 170" role="img" aria-labelledby="title description">',
        '<title id="title">GitHub public stats</title>',
        f'<desc id="description">{description}. Updated {date}.</desc>',
        '<rect width="330" height="170" rx="6" fill="#0d1117"/>',
        '<style>text{font-family:Arial,Helvetica,sans-serif}.label{font-size:12px;fill:#a9b1d6}.value{font-size:12px;fill:#9ece6a;font-weight:600}.title{font-size:18px;fill:#7aa2f7;font-weight:700}.foot{font-size:10px;fill:#8794ac}</style>',
        '<text x="20" y="27" class="title">GitHub Public Stats</text>',
        *rows,
        f'<text x="20" y="157" class="foot">Updated {date} · Public GitHub data</text>',
        '</svg>',
        '',
    ])


if __name__ == "__main__":
    # A local fixture permits deterministic rendering and testing without network access.
    data = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) == 2 else collect()
    svg = render(data)
    import xml.etree.ElementTree as ET
    ET.fromstring(svg)
    (ROOT / "assets" / "github-stats.svg").write_text(svg, encoding="utf-8")
