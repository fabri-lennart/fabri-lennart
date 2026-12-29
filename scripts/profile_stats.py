"""Build the profile's SVG cards from public GitHub data using the standard library."""
from collections import Counter
from html import escape
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

OWNER = "fabri-lennart"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "fabri-lennart-profile"}
if token := os.getenv("GITHUB_TOKEN"):
    HEADERS["Authorization"] = f"Bearer {token}"


def github(path, **params):
    url = f"https://api.github.com/{path}"
    if params:
        url += "?" + urlencode(params)
    with urlopen(Request(url, headers=HEADERS), timeout=30) as response:
        return json.load(response)


def search(kind, query, **options):
    result = github(f"search/{kind}", q=f"author:{OWNER} is:public {query}".strip(), **options)
    if result["incomplete_results"]:
        raise RuntimeError("GitHub returned partial search results")
    return result


def language_totals():
    totals = Counter()
    page = 1
    while True:
        repos = github(f"users/{OWNER}/repos", type="owner", per_page=100, page=page)
        for repo in repos:
            if not repo["fork"]:
                totals.update(github(f"repos/{repo['full_name']}/languages"))
        if len(repos) < 100:
            return totals
        page += 1


def text(x, y, value, size=15, bold=False, anchor="start", color="#f4f1ea"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(str(value))}</text>')


def card(title, description, rows):
    return "\n".join([
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 218" width="360" height="218" '
        'role="img" aria-labelledby="title desc" font-family="Arial, Helvetica, sans-serif">',
        f'<title id="title">{escape(title)}</title><desc id="desc">{escape(description)}</desc>',
        '<rect x=".5" y=".5" width="359" height="217" rx="10" fill="#172b1a" stroke="#29442c"/>',
        text(19, 32, title, 21, True), *rows, '</svg>', ''
    ])


def activity_card():
    commits = search("commits", "", sort="committer-date", order="desc", per_page=100)
    items = commits["items"]
    metrics = [
        ("Commits", commits["total_count"]),
        ("PRs opened", search("issues", "is:pr", per_page=1)["total_count"]),
        ("Issues opened", search("issues", "is:issue", per_page=1)["total_count"]),
    ]
    lines = []
    summary = []
    for x, (label, value) in zip((19, 128, 239), metrics):
        lines.extend([text(x, 79, value, 28, True), text(x, 100, label, 14, color="#c7d6a9")])
        summary.append(f"{label}: {value}")
    lines.append('<path d="M19 117H341" stroke="#466448"/>')
    lines.append(text(19, 141, f"Top repos in latest {len(items)} indexed commits", 14, color="#c7d6a9"))
    repos = Counter(item["repository"]["full_name"] for item in items)
    for i, (name, count) in enumerate(repos.most_common(2)):
        label = name.removeprefix(f"{OWNER}/")
        if len(label) > 28:
            label = label[:27] + "…"
        lines.extend([text(19, 169 + 27*i, label), text(340, 169 + 27*i, count, 15, True, "end")])
        summary.append(f"{name}: {count}")
    return card("Public activity", ". ".join(summary), lines)


def languages_card():
    totals = language_totals()
    total = sum(totals.values())
    lines = [text(19, 54, "Share of code bytes in original public repos", 14, color="#c7d6a9")]
    summary = []
    for i, (name, amount) in enumerate(totals.most_common(6)):
        percent = 100 * amount / total
        y = 81 + 23*i
        lines.extend([
            text(19, y, name), f'<rect x="168" y="{y-7}" width="119" height="5" rx="2.5" fill="#344b36"/>',
            f'<rect x="168" y="{y-7}" width="{119*percent/100:.2f}" height="5" rx="2.5" fill="#a7c18c"/>',
            text(341, y, f"{percent:.1f}%", 14, anchor="end"),
        ])
        summary.append(f"{name}: {percent:.1f}%")
    return card("Top languages", ". ".join(summary), lines)


if __name__ == "__main__":
    activity = activity_card()
    languages = languages_card()
    (ASSETS / "github-activity.svg").write_text(activity, encoding="utf-8")
    (ASSETS / "github-languages.svg").write_text(languages, encoding="utf-8")
