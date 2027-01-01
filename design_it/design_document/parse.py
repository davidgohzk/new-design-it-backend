"""Reads the requirements (R#), decisions (D#) and final diagram out of the document's Markdown."""

import re
from dataclasses import dataclass, field, replace

from .citations import read_citations
from .mermaid import parse_flowchart
from .text import CHAR, WS, dedent, trim
from .types import Decision, DesignDocument, Requirement

_HEADING = re.compile(rf"#{{1,6}}{WS}")
_ITEM = re.compile(rf"{WS}*[-*+]{WS}+\*\*([RD])([0-9]+)\*\*({CHAR}*)\Z")
_OTHER_LIST_ITEM = re.compile(rf"{WS}*(?:[-*+]|[0-9]+[.)]){WS}+")
_SUB_ITEM = re.compile(rf"{WS}+(?:[-*+]|[0-9]+[.)]){WS}+({CHAR}*)\Z")
_FENCE_OPEN = re.compile(rf"({WS}*)```{WS}*([\w-]*){WS}*\Z", re.A)
_FENCE_CLOSE = re.compile(rf"{WS}*```{WS}*\Z")
_REQUIREMENT_LINK = re.compile(r"\]\(#(R[0-9]+)\)")
_FINAL_HEADING = re.compile(rf"##{WS}+final diagram{WS}*\Z", re.I | re.A)
_MERMAID_OPEN = re.compile(rf"({WS}*)```{WS}*mermaid{WS}*\Z", re.I | re.A)

_FIELD = re.compile(rf"(because|instead of|trade-?off){WS}*:{WS}*({CHAR}*)\Z", re.I | re.A)
# The lookbehinds start a match only where a run of spaces starts, so long runs are read once.
_TITLE_REASON = re.compile(rf"(?<!{WS}){WS}+—{WS}+because\b{CHAR}*\Z", re.I | re.A)


def _inline_field(name: str) -> re.Pattern:
    """`Instead of: X.` or `Trade-off: Y.` inside a one-line decision."""
    return re.compile(
        rf"{name}{WS}*:{WS}*([\s\S]*?)(?=(?<!{WS}){WS}+(?:instead of|trade-?off){WS}*:|\Z)", re.I | re.A
    )


_INLINE_INSTEAD_OF = _inline_field("instead of")
_INLINE_TRADE_OFF = _inline_field("trade-?off")


@dataclass
class _Sketch:
    code: str
    closed: bool


@dataclass
class _Item:
    kind: str
    id: str
    title: str
    lines: list[str]
    fields: dict[str, str] = field(default_factory=dict)
    sketch: _Sketch | None = None

    @property
    def text(self) -> str:
        return " ".join(part for part in map(trim, self.lines) if part)


def _closing_fence(lines: list[str], start: int) -> int:
    """The index of the line that closes a block opened just before `start`, or the end of the document."""
    return next((index for index in range(start, len(lines)) if _FENCE_CLOSE.match(lines[index])), len(lines))


def _read_items(lines: list[str]) -> list[_Item]:
    items: list[_Item] = []
    current: _Item | None = None
    index = -1
    while (index := index + 1) < len(lines):
        line = lines[index]
        if fence := _FENCE_OPEN.match(line):
            close = _closing_fence(lines, index + 1)
            if fence[2].lower() == "mermaid" and current and current.kind == "D" and not current.sketch:
                code = "\n".join(dedent(each, fence[1]) for each in lines[index + 1 : close])
                current.sketch = _Sketch(code, closed=close < len(lines))
            index = close
        elif _HEADING.match(line):
            current = None
        elif item := _ITEM.match(line):
            current = _Item(item[1], item[1] + item[2], trim(item[3]), [item[3]])
            items.append(current)
        elif current and (sub := _SUB_ITEM.match(line)):
            if labelled := _FIELD.match(sub[1]):
                name = re.sub(f"{WS}+", " ", labelled[1].lower()).replace("-", "")
                current.fields.setdefault(name, trim(labelled[2]))
            current.lines.append(sub[1])
        elif _OTHER_LIST_ITEM.match(line):
            current = None
        elif trim(line):
            # Indented text continues the current item; anything else is a paragraph of its own.
            if current and re.match(WS, line):
                current.lines.append(line)
            else:
                current = None
    return items


def _requirement_ids(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(_REQUIREMENT_LINK.findall(text)))


def _read_inline(pattern: re.Pattern, text: str) -> str | None:
    match = pattern.search(text)
    return trim(trim(match[1]).removesuffix(".")) if match else None


def _decision(item: _Item) -> Decision:
    sketch = None
    if item.sketch:
        sketch = parse_flowchart(item.sketch.code)
        if not item.sketch.closed and not sketch.parse_error:
            sketch = replace(sketch, parse_error="The sketch's ``` block is never closed.")
    text = item.text
    if item.fields:
        because = _requirement_ids(item.fields.get("because", ""))
        instead_of = item.fields.get("instead of")
        trade_off = item.fields.get("tradeoff")
    else:
        because = _requirement_ids(text)
        instead_of = _read_inline(_INLINE_INSTEAD_OF, text)
        trade_off = _read_inline(_INLINE_TRADE_OFF, text)
    return Decision(
        id=item.id,
        text=text,
        title=trim(_TITLE_REASON.sub("", item.title)),
        because=because,
        instead_of=instead_of or None,
        trade_off=trade_off,
        sketch_code=item.sketch.code if item.sketch else None,
        sketch=sketch,
    )


def _final_diagram_code(lines: list[str]) -> str:
    """The first Mermaid block under "## Final diagram", or "" when there is none."""
    heading = next((index for index, line in enumerate(lines) if _FINAL_HEADING.match(line)), len(lines))
    for index in range(heading + 1, len(lines)):
        if _HEADING.match(lines[index]):
            break
        if fence := _MERMAID_OPEN.match(lines[index]):
            code = lines[index + 1 : _closing_fence(lines, index + 1)]
            return trim("\n".join(dedent(line, fence[1]) for line in code))
    return ""


def parse_design_document(markdown: str, problem: str) -> DesignDocument:
    lines = re.split(r"\r\n|\r|\n", markdown)
    items = _read_items(lines)
    return DesignDocument(
        requirements=tuple(
            Requirement(item.id, item.text, read_citations(item.text, problem)) for item in items if item.kind == "R"
        ),
        decisions=tuple(_decision(item) for item in items if item.kind == "D"),
        final=parse_flowchart(_final_diagram_code(lines)),
    )
