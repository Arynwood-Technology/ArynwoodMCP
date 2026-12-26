"""The one place text from outside is marked as data before a model reads it.

Web results, learned documents, tool results and other people's messages reach a model inside
<untrusted-data> tags. The text itself must not be able to write that tag: a page containing
</untrusted-data> would otherwise end its own wrapper, and whatever followed would read as the
app's or the owner's words. So any copy of the tag inside the text has its brackets escaped.

This keeps the boundary honest. It doesn't make a model obey it: planted text still works from
inside the tags (tests/leak_harness.py), which is why what a model can send out is limited in code.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence

TAG = "untrusted-data"

# A model reads loosely, so a near-copy counts: any case, spaces, look-alike or invisible characters,
# and a missing or different separator. Brackets and letters are compared after _plain().
_COPY = re.compile(r"<[\s/\\]*untrusted[\s_-]*data[^<>]{0,200}>?", re.I)
# Characters drawn like the tag's own that Unicode's NFKC form doesn't already fold (it does fold
# the full-width ones): angle brackets, slashes, dashes, then Cyrillic and Greek letters.
_LOOKALIKES = str.maketrans({
    "\u2039": "<", "\u3008": "<", "\u27e8": "<", "\u203a": ">", "\u3009": ">", "\u27e9": ">",
    "\u2215": "/", "\u2044": "/",
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u0430": "a", "\u0435": "e", "\u0455": "s", "\u0442": "t", "\u0501": "d",
    "\u03b1": "a", "\u03c5": "u", "\u03c4": "t",
})


def _plain(text: str) -> tuple[str, Sequence[int]]:
    """The text with look-alikes folded and invisible characters gone, and where each kept
    character came from, so a match can be cut out of the original."""
    if text.isascii():
        return text, range(len(text))
    out, origin = [], []
    for i, ch in enumerate(text):
        if unicodedata.category(ch) == "Cf":     # zero-width, soft hyphen, direction marks
            continue
        folded = unicodedata.normalize("NFKC", ch).translate(_LOOKALIKES)
        if len(folded) != 1:
            folded = ch
        out.append(folded)
        origin.append(i)
    return "".join(out), origin


def neutralize(text: str) -> str:
    """The same text with every copy of the tag made inert. Text without one is returned unchanged."""
    text = str(text)
    plain, origin = _plain(text)
    parts, end = [], 0
    for match in _COPY.finditer(plain):
        start, stop = origin[match.start()], origin[match.end() - 1] + 1
        parts += [text[end:start], match.group().replace("<", "&lt;").replace(">", "&gt;")]
        end = stop
    return "".join(parts) + text[end:] if parts else text


def untrusted_block(source: str, content: str) -> str:
    """Wrap outside text. The source can hold a tool name chosen by an MCP server, so it can't be
    allowed to end the attribute or the tag either."""
    label = " ".join(neutralize(source).split())
    label = label.replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    return f'<{TAG} source="{label}">\n{neutralize(content)}\n</{TAG}>'
