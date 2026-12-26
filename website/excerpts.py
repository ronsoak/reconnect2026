"""Extract short, plain-text descriptions from feeds and page metadata."""
from html.parser import HTMLParser

EXCERPT_MAX_LENGTH = 250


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
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.descriptions = {}

    def handle_starttag(self, tag, attrs):
        if tag != "meta":
            return
        attributes = dict(attrs)
        key = (attributes.get("property") or attributes.get("name") or "").lower()
        if key in ("og:description", "description", "twitter:description"):
            value = clean_excerpt(attributes.get("content") or "")
            if value and key not in self.descriptions:
                self.descriptions[key] = value


def page_excerpt(page):
    parser = _MetadataParser()
    parser.feed(page)
    parser.close()
    return next((parser.descriptions[key] for key in
                 ("og:description", "description", "twitter:description")
                 if key in parser.descriptions), "")
