"""HTML to plain text, with the standard library only."""
import re
from html import unescape
from html.parser import HTMLParser

BLOCKS = {"p", "div", "li", "ul", "ol", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}


class _TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        if tag in BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag) -> None:
        if tag in BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data) -> None:
        self.parts.append(data)


def html_to_text(html: str | None, *, escaped: bool = False) -> str:
    """escaped=True: the HTML itself arrives as entities (&lt;p&gt;), as Greenhouse sends it."""
    if not html:
        return ""
    parser = _TextOnly()
    parser.feed(unescape(html) if escaped else html)
    parser.close()
    lines = (re.sub(r"\s+", " ", line).strip() for line in "".join(parser.parts).splitlines())
    return "\n".join(line for line in lines if line)
