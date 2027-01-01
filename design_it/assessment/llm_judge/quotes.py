import re

from design_it.design_document.text import WS, trim

_ESCAPED = re.compile(r'\\(["\\])')
_SINGLE_QUOTES = re.compile("[‘’‚‛]")
_IGNORED = re.compile(r'[“”„‟"\-–—―….,;:!?()\[\]{}*_`|#>]')
# An apostrophe inside a word stays; a quote mark around words goes.
_QUOTE_MARK = re.compile(rf"(?:\A|{WS})'|'(?={WS}|\Z)")


def _words(text: str) -> str:
    """Lower-case words only, so formatting and typography never decide whether a quote matches."""
    text = _SINGLE_QUOTES.sub("'", _ESCAPED.sub(r"\1", text).lower())
    text = _QUOTE_MARK.sub(" ", _IGNORED.sub(" ", text))
    return trim(re.sub(f"{WS}+", " ", text))


def quote_found(source: str, quote: str) -> bool:
    """True when the quote's words appear in the source, whole and in order."""
    words = _words(quote)
    return bool(words) and f" {words} " in f" {_words(source)} "


class QuoteChecker:
    """Keeps the quotes that are really in their source, and counts the ones that are not."""

    def __init__(self) -> None:
        self.discarded = 0

    def check(self, source: str, quote: object) -> str | None:
        if not isinstance(quote, str):
            return None
        if quote_found(source, quote):
            return quote
        self.discarded += 1
        return None
