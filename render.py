"""Render the archive as a feed-style static site, one page per month."""

import datetime
import json
import logging
import os
import re
import shutil
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#202327" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#2e323a" media="(prefers-color-scheme: dark)">
<title>Security News: {month}</title>
<script>
// Follow the device's light/dark setting; set before the body renders so there is no flash
(function () {{
  const dark = window.matchMedia("(prefers-color-scheme: dark)");
  const apply = () => document.documentElement.setAttribute("data-bs-theme", dark.matches ? "dark" : "light");
  apply();
  dark.addEventListener("change", apply);
}})();
</script>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css" integrity="sha384-sRIl4kxILFvY47J16cr9ZwB07vP4J8+LH7qKQnuqkuIAvNWLzeN8tE5YBujZqJLB" crossorigin="anonymous">
<link rel="stylesheet" href="theme.css">
<link rel="icon" type="image/svg+xml" href="icon.svg">
</head>
<body>
<nav class="navbar navbar-dark app-navbar sticky-top" data-bs-theme="dark">
<div class="container flex-nowrap gap-2">
<a class="navbar-brand d-flex align-items-center gap-2" href="index.html" aria-label="Security News"><img src="icon.svg" alt="" width="28" height="28"><span class="brand-text">Security News</span></a>
<div class="navbar-search" role="search">
<select class="form-select form-select-sm" id="feed" aria-label="Filter by feed"><option value="">All feeds</option>{feeds}</select>
<input type="search" class="form-control form-control-sm" id="filter" placeholder="Search this month" aria-label="Search this month">
</div>
</div>
</nav>
<main class="py-4">
<div class="container">
<div class="row justify-content-center">
<div class="col-12 col-lg-8">
<p class="text-body-secondary">Everything posted to <a rel="me" href="https://infosec.exchange/@securityfeed">Mastodon</a>. Times are UTC.</p>
<div class="months d-flex flex-wrap gap-2">{nav}</div>
{body}
<p class="text-body-secondary text-center py-5" id="no-match" hidden>No posts match your filters.</p>
</div>
</div>
</div>
</main>
<script>
const feed = document.getElementById("feed");
const search = document.getElementById("filter");
function applyFilters() {{
  const wanted = search.value.toLowerCase();
  const cards = document.querySelectorAll("article");
  for (const card of cards) {{
    card.hidden = (feed.value !== "" && card.dataset.feed !== feed.value)
      || !card.textContent.toLowerCase().includes(wanted);
  }}
  for (const section of document.querySelectorAll("section")) {{
    section.hidden = !section.querySelector("article:not([hidden])");
  }}
  document.getElementById("no-match").hidden =
    !cards.length || Boolean(document.querySelector("article:not([hidden])"));
}}
feed.addEventListener("change", applyFilters);
search.addEventListener("input", applyFilters);
// The browser may restore the previous choices when navigating back
window.addEventListener("pageshow", applyFilters);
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


def is_web_address(url: str) -> bool:
    # Addresses come from third-party feeds, so nothing else is linked or loaded
    return url.startswith(("https://", "http://"))


def render_avatar(item: dict) -> str:
    """The publisher's site icon, over its initial in case the icon will not load."""
    icon = ""
    if is_web_address(item["link"]):
        host = escape(urlsplit(item["link"]).netloc)
        icon = (
            f'<img class="feed-icon" src="https://{host}/favicon.ico" alt="" '
            'loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">'
        )
    return (
        '<span class="rounded-circle bg-secondary text-white fw-bold d-inline-flex '
        'align-items-center justify-content-center feed-avatar">'
        f'{escape(item["source"][:1].upper())}{icon}</span>'
    )


def render_image(item: dict) -> str:
    url = item.get("image", "")
    if not is_web_address(url):
        return ""
    return (
        f'<img class="card-image rounded mb-2" src="{escape(url)}" alt="" '
        'loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">'
    )


def render_card(item: dict) -> str:
    published = datetime.datetime.fromisoformat(item["published"])
    title = escape(item["title"])
    more = ""
    if is_web_address(item["link"]):
        link = f'href="{escape(item["link"])}" rel="noopener"'
        title = f'<a {link} class="text-decoration-none card-title-link">{title}</a>'
        more = f'<a {link} class="small fw-semibold text-decoration-none">Read full article ↗</a>'
    summary = escape(re.sub(r"<[^>]+>", "", item["summary"]))
    source = escape(item["source"])
    return (
        f'<article class="card timeline-card mb-4" data-feed="{source}"><div class="card-body">'
        '<div class="d-flex align-items-center gap-2 mb-2">'
        f"{render_avatar(item)}"
        '<div class="d-flex flex-column lh-sm">'
        f'<span class="fw-semibold small">{source}</span>'
        f'<span class="small text-body-secondary">{published:%H:%M}</span>'
        "</div></div>"
        f'<h3 class="h5 fw-bold mb-2">{title}</h3>'
        f"{render_image(item)}"
        f'<p class="card-text text-body-secondary mb-2">{summary}</p>'
        f"{more}"
        "</div></article>"
    )


def render_month(month: str, items: list[dict], months: list[str]) -> str:
    nav = " ".join(
        f'<a class="btn btn-outline-primary{" active" if other == month else ""}" '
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
    feeds = "".join(
        f"<option>{escape(source)}</option>"
        for source in sorted({item["source"] for item in items}, key=str.casefold)
    )
    return PAGE.format(
        month=month, feeds=feeds, nav=nav, body=body or "<p>Nothing yet.</p>"
    )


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
    for asset in ("theme.css", "icon.svg"):
        shutil.copy(Path(__file__).parent / asset, site_dir)
    logger.info("Rendered %d pages into %s", len(pages), site_dir)


if __name__ == "__main__":
    main()
