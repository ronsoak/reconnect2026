"""Extract short, plain-text descriptions from feeds and page metadata."""
import codecs
from html.parser import HTMLParser

from website.safe_fetch import UnsafeURL, open_safe_response

EXCERPT_MAX_LENGTH = 250
MAX_HEAD_BYTES = 2 * 1024 * 1024


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.suppressed = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.suppressed += 1
        elif tag in ("p", "div", "br", "li", "h1", "h2", "h3"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.suppressed:
            self.suppressed -= 1
        elif tag in ("p", "div", "li", "h1", "h2", "h3"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.suppressed:
            self.parts.append(data)


def clean_excerpt(value):
    if not value:
        return ""
    parser = _TextParser()
    parser.feed(value)
    parser.close()
    return " ".join("".join(parser.parts).split())[:EXCERPT_MAX_LENGTH].rstrip()


def feed_excerpt(entry):
    return clean_excerpt(entry.get("summary", ""))


class _MetadataParser(HTMLParser):
    def __init__(self, head_only=False):
        super().__init__(convert_charrefs=True)
        self.descriptions = {}
        self.head_only = head_only
        self.done = False

    def handle_starttag(self, tag, attrs):
        if self.head_only and tag == "body":
            self.done = True
        if self.done:
            return
        if tag != "meta":
            return
        attributes = dict(attrs)
        key = (attributes.get("property") or attributes.get("name") or "").lower()
        if key in ("og:description", "description", "twitter:description"):
            value = clean_excerpt(attributes.get("content") or "")
            if value and key not in self.descriptions:
                self.descriptions[key] = value

    def handle_endtag(self, tag):
        if self.head_only and tag == "head":
            self.done = True

    def excerpt(self):
        return next((self.descriptions[key] for key in
                     ("og:description", "description", "twitter:description")
                     if key in self.descriptions), "")


def page_excerpt(page):
    parser = _MetadataParser()
    parser.feed(page)
    parser.close()
    return parser.excerpt()


def fetch_head_excerpt(session, url, timeout=10.0):
    """Fetch metadata up to the end of the HTML head, bounded by MAX_HEAD_BYTES."""
    with open_safe_response(session, url, timeout) as response:
        body = bytearray()
        detector = _MetadataParser(head_only=True)
        decoder = codecs.getincrementaldecoder(response.encoding or "utf-8")(errors="replace")
        for chunk in response.iter_content(chunk_size=16384):
            remaining = MAX_HEAD_BYTES - len(body)
            body.extend(chunk[:remaining])
            detector.feed(decoder.decode(chunk[:remaining]))
            if detector.done:
                break
            if len(chunk) > remaining:
                raise UnsafeURL(f"HTML head is larger than {MAX_HEAD_BYTES} bytes")
        response._content = bytes(body)
        encoding = response.encoding or response.apparent_encoding or "utf-8"
        parser = _MetadataParser(head_only=True)
        parser.feed(body.decode(encoding, errors="replace"))
        parser.close()
        return parser.excerpt()
