"""Render the archive as a feed-style static site, one page per month."""

import datetime
import json
import logging
import os
import re
import shutil
from html import escape
from pathlib import Path

logger = logging.getLogger(__name__)

PAGE = """<!doctype html>
<html lang="en" data-bs-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0d3b66">
<title>Security News: {month}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">
<link rel="stylesheet" href="theme.css">
<style>
.feed {{ max-width: 720px; }}
.search-form .form-control, .months .btn {{ min-height: 44px; }}
article {{ overflow-wrap: anywhere; }}
</style>
</head>
<body>
<nav class="navbar sticky-top" data-bs-theme="dark">
<div class="container feed flex-nowrap gap-2">
<a class="navbar-brand" href="index.html" aria-label="Security News"><i class="bi bi-shield-lock"></i><span class="d-none d-sm-inline ms-2">Security News</span></a>
<div class="search-form flex-grow-1">
<input type="search" class="form-control" id="filter" placeholder="Filter this month" aria-label="Filter this month">
</div>
</div>
</nav>
<main class="container feed py-3">
<p class="text-body-secondary">Everything posted to <a rel="me" href="https://infosec.exchange/@securityfeed">Mastodon</a>. Times are UTC.</p>
<div class="months d-flex flex-wrap gap-2">{nav}</div>
{body}
</main>
<script>
document.getElementById("filter").addEventListener("input", (event) => {{
  const wanted = event.target.value.toLowerCase();
  for (const section of document.querySelectorAll("section")) {{
    for (const card of section.querySelectorAll("article")) {{
      card.hidden = !card.textContent.toLowerCase().includes(wanted);
    }}
    section.hidden = !section.querySelector("article:not([hidden])");
  }}
}});
</script>
</body>
</html>
"""


def load_items(archive_dir: Path) -> list[dict]:
    """Every archived item, each tagged with the name of its feed."""
    items = []
    for path in archive_dir.glob("*/*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        items += [dict(item, source=data["feed_title"]) for item in data["items"]]
    return items


def render_card(item: dict) -> str:
    published = datetime.datetime.fromisoformat(item["published"])
    title = escape(item["title"])
    # Links come from third-party feeds, so only web addresses become clickable
    if item["link"].startswith(("https://", "http://")):
        title = f'<a href="{escape(item["link"])}" rel="noopener">{title}</a>'
    summary = escape(re.sub(r"<[^>]+>", "", item["summary"]))
    return (
        '<article class="card mb-3"><div class="card-body">'
        f'<div class="small text-body-secondary">{escape(item["source"])} · {published:%H:%M}</div>'
        f'<h3 class="h6 my-1">{title}</h3>'
        f'<p class="card-text">{summary}</p>'
        "</div></article>"
    )


def render_month(month: str, items: list[dict], months: list[str]) -> str:
    nav = " ".join(
        f'<a class="btn btn-outline-secondary{" active" if other == month else ""}" '
        f'href="{other}.html">{other}</a>'
        for other in months
    )
    days: dict[str, list[str]] = {}
    for item in sorted(items, key=lambda item: item["published"], reverse=True):
        days.setdefault(item["published"][:10], []).append(render_card(item))
    body = "\n".join(
        f'<section><h2 class="filter-heading mt-4 mb-2">{datetime.date.fromisoformat(day):%A %d %B %Y}</h2>\n'
        + "\n".join(cards)
        + "\n</section>"
        for day, cards in days.items()
    )
    return PAGE.format(month=month, nav=nav, body=body or "<p>Nothing yet.</p>")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    archive_dir = Path(os.getenv("ARCHIVE_DIR", "archive"))
    site_dir = Path(os.getenv("SITE_DIR", "site"))

    by_month: dict[str, list[dict]] = {}
    for item in load_items(archive_dir):
        by_month.setdefault(item["published"][:7], []).append(item)
    months = sorted(by_month, reverse=True)

    site_dir.mkdir(parents=True, exist_ok=True)
    pages = {
        f"{month}.html": render_month(month, by_month[month], months)
        for month in months
    }
    # The front page is the newest month
    pages["index.html"] = (
        pages[f"{months[0]}.html"] if months else render_month("", [], [])
    )
    for name, content in pages.items():
        (site_dir / name).write_text(content, encoding="utf-8", newline="\n")
    shutil.copy(Path(__file__).parent / "theme.css", site_dir)
    logger.info("Rendered %d pages into %s", len(pages), site_dir)


if __name__ == "__main__":
    main()
