"""Archive every configured feed to <ARCHIVE_DIR>/<feed-hash>/<YYYY-MM>.json."""

import datetime
import hashlib
import html
import importlib
import json
import logging
import os
import sys
from pathlib import Path

import yaml

# The file name has a hyphen, so a plain import statement cannot load it
rss = importlib.import_module("rss-reader")

SUMMARY_LENGTH = 300

logger = logging.getLogger(__name__)


def feed_directory(archive_dir: Path, feed_url: str) -> Path:
    return archive_dir / hashlib.sha256(feed_url.encode()).hexdigest()[:16]


def archived_links(directory: Path) -> set[str]:
    """Links already stored for a feed, in any month."""
    links = set()
    for path in directory.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        links.update(item["link"] for item in data["items"])
    return links


def build_item(reader, entry: dict, now: datetime.datetime) -> dict:
    date_text = entry.get("published") or entry.get("updated")
    published = reader._parse_date(date_text) if date_text else None
    summary = entry.get("summary", entry.get("description", ""))
    summary = html.unescape(reader._clean_html(summary))
    if len(summary) > SUMMARY_LENGTH:
        summary = summary[:SUMMARY_LENGTH].rsplit(" ", 1)[0] + "..."
    return {
        "link": entry["link"],
        "title": html.unescape(entry.get("title", "No title").strip()),
        "published": (
            published.astimezone(datetime.timezone.utc).isoformat()
            if published
            else None
        ),
        "first_seen": now.isoformat(timespec="seconds"),
        "summary": summary,
    }


def archive_feed(reader, feed_url: str, archive_dir: Path) -> int:
    """Add the feed's new items to its monthly files and return how many."""
    feed = reader.read_rss(feed_url)
    if feed is None:
        return 0

    directory = feed_directory(archive_dir, feed_url)
    known = archived_links(directory)
    now = datetime.datetime.now(datetime.timezone.utc)
    months: dict[str, list[dict]] = {}
    for entry in feed.get("entries", []):
        link = entry.get("link")
        if not link or link in known:
            continue
        known.add(link)
        item = build_item(reader, entry, now)
        month = (item["published"] or item["first_seen"])[:7]
        months.setdefault(month, []).append(item)

    for month, new_items in months.items():
        path = directory / f"{month}.json"
        items = []
        if path.exists():
            items = json.loads(path.read_text(encoding="utf-8"))["items"]
        items += new_items
        items.sort(key=lambda item: item["published"] or item["first_seen"])
        data = {
            "feed_url": feed_url,
            "feed_title": feed.get("feed", {}).get("title", "No title"),
            "items": items,
        }
        directory.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    return sum(len(items) for items in months.values())


def main(config_path: str = "config.yaml") -> int:
    with open(config_path, encoding="utf-8") as handle:
        config = yaml.safe_load(handle)
    archive_dir = Path(os.getenv("ARCHIVE_DIR", "archive"))
    archive_dir.mkdir(parents=True, exist_ok=True)  # the workflow runs git add on it
    reader = rss.RSSReader()

    failures = 0
    for feed_url in {url for urls in config.values() for url in urls}:
        try:
            added = archive_feed(reader, feed_url, archive_dir)
            logger.info("Archived %d new items from %s", added, feed_url)
        except Exception:
            logger.exception("Could not archive %s", feed_url)
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
