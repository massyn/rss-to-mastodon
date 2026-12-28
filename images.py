"""Pick the picture that goes with a feed entry."""

from html.parser import HTMLParser

# Anything declared this small is a tracking pixel, emoji or avatar
MINIMUM_SIZE = 100
SKIPPED_ADDRESSES = ("feedburner.com/~", "gravatar.com/avatar", "s.w.org/images")


class _ImageCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.images: list[dict] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "img":
            attributes = dict(attrs)
            self.images.append(dict(attributes, url=attributes.get("src")))


def _is_picture(candidate: dict) -> bool:
    url = candidate.get("url") or ""
    if not url.startswith(("https://", "http://")):
        return False
    if any(address in url for address in SKIPPED_ADDRESSES):
        return False
    for side in ("width", "height"):
        size = str(candidate.get(side) or "")
        if size.isdigit() and int(size) < MINIMUM_SIZE:
            return False
    return True


def extract_image(entry: dict) -> str:
    """The entry's image address, or an empty string if it has none.

    What the feed declares as the entry's media wins over pictures in its text.
    """
    candidates = [
        media
        for media in entry.get("media_content", [])
        if media.get("medium", "image") == "image"
        and media.get("type", "image/").startswith("image/")
    ]
    candidates += entry.get("media_thumbnail", [])
    candidates += [
        dict(enclosure, url=enclosure.get("href"))
        for enclosure in entry.get("enclosures", [])
        if enclosure.get("type", "").startswith("image/")
    ]

    collector = _ImageCollector()
    for content in entry.get("content", []):
        collector.feed(content.get("value", ""))
    collector.feed(entry.get("summary", ""))
    candidates += collector.images

    return next((c["url"] for c in candidates if _is_picture(c)), "")
