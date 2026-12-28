"""Record posted items in <ARCHIVE_DIR>/<feed-hash>/<YYYY-MM>.json."""

import datetime
import hashlib
import html
import json
import os
from pathlib import Path

SUMMARY_LENGTH = 300


def feed_directory(archive_dir: Path, feed_url: str) -> Path:
    return archive_dir / hashlib.sha256(feed_url.encode()).hexdigest()[:16]


def build_record(item, posted: datetime.datetime) -> dict:
    summary = html.unescape(item.summary)
    if len(summary) > SUMMARY_LENGTH:
        summary = summary[:SUMMARY_LENGTH].rsplit(" ", 1)[0] + "..."
    record = {
        "link": item.link,
        "title": html.unescape(item.title),
        "published": item.published_date.astimezone(datetime.timezone.utc).isoformat(),
        "posted": posted.isoformat(timespec="seconds"),
        "summary": summary,
    }
    if item.image:
        record["image"] = item.image
    return record


def write_item(item) -> None:
    """Add one posted item to its feed's file for the month it was published."""
    archive_dir = Path(os.getenv("ARCHIVE_DIR", "archive"))
    record = build_record(item, datetime.datetime.now(datetime.timezone.utc))
    directory = feed_directory(archive_dir, item.feed_url)
    path = directory / f"{record['published'][:7]}.json"

    data = {"feed_url": item.feed_url, "feed_title": item.feed_title, "items": []}
    if path.exists():
        data["items"] = json.loads(path.read_text(encoding="utf-8"))["items"]
    if any(existing["link"] == item.link for existing in data["items"]):
        return
    data["items"].append(record)
    data["items"].sort(key=lambda existing: existing["published"])

    directory.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
