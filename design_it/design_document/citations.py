import re

from .text import WS, trim
from .types import Citation

# The end of [label](#cs "quote"), where the quote may contain \" and \\. The label is checked apart:
# one pattern for both would take quadratic time on a text full of brackets.
_CITATION = re.compile(rf']\(#cs{WS}+"((?:\\[^\n\r\u2028\u2029]|[^"\\])*)"\)')
_ESCAPED = re.compile(r'\\(["\\])')


def comparable(text: str) -> str:
    """The form quotes are matched in: lower case, with every run of spaces as one space."""
    return trim(re.sub(f"{WS}+", " ", _ESCAPED.sub(r"\1", text))).lower()


def read_citations(text: str, problem: str) -> tuple[Citation, ...]:
    source = comparable(problem)
    citations = []
    end = 0
    for match in _CITATION.finditer(text):
        start = max(text.rfind("]", end, match.start()) + 1, end)
        opening = text.find("[", start, match.start())
        if opening < 0 or opening + 1 == match.start():
            continue
        end = match.end()
        excerpt = _ESCAPED.sub(r"\1", match[1])
        quote = comparable(excerpt)
        citations.append(Citation(excerpt, valid=bool(quote) and quote in source))
    return tuple(citations)
