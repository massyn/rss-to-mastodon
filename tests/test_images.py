from images import extract_image


def test_declared_media_wins_over_text() -> None:
    entry = {
        "media_content": [{"url": "https://example.com/media.jpg"}],
        "summary": '<img src="https://example.com/text.jpg">',
    }
    assert extract_image(entry) == "https://example.com/media.jpg"


def test_skips_pixels_video_and_unsafe_addresses() -> None:
    entry = {
        "media_content": [{"url": "https://example.com/a.mp4", "type": "video/mp4"}],
        "summary": '<img src="https://example.com/p.gif" width="1" height="1">'
        '<img src="data:image/png;base64,AAAA">'
        '<img src="https://example.com/real.png">',
    }
    assert extract_image(entry) == "https://example.com/real.png"


def test_image_enclosure() -> None:
    entry = {
        "enclosures": [{"href": "https://example.com/e.jpg", "type": "image/jpeg"}]
    }
    assert extract_image(entry) == "https://example.com/e.jpg"


def test_no_image() -> None:
    assert extract_image({"summary": "<p>Text only</p>"}) == ""
