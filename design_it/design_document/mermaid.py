"""Reads Mermaid flowcharts: boxes, arrows and their labels. Styling and subgraph lines are skipped."""

import re
from typing import get_args

from design_it.cases.types import NodeType

from .text import WS, trim
from .types import Diagram, Edge, Node

_HEADER = re.compile(rf"(?:flowchart|graph)(?:{WS}+(?:TB|TD|BT|RL|LR))?{WS}*;?", re.I | re.A)
_IGNORED = re.compile(
    r"(?:subgraph|end|classDef|class|style|linkStyle|click|direction|accTitle|accDescr)\b", re.A
)
_NODE_ID = re.compile(r"[A-Za-z0-9_]+")
_CLASS_SUFFIX = re.compile(r":::[\w-]+", re.A)
_AMPERSAND = re.compile(f"{WS}*&{WS}*")
_SPACE = re.compile(f"{WS}*")
# "-- text -->", "== text ==>" and "-. text .->"; the text may not start like an arrow.
_LABELLED_LINK = re.compile(
    rf'(?:--|==|-\.){WS}+(?:"([^"]*)"|((?!{WS})[^"|\-=.>][^"|]*?)){WS}+(?:-{{2,}}>|-{{3,}}|={{2,}}>|={{3,}}|\.-+>|\.-+)'
)
_PLAIN_LINK = re.compile(r"<?(?:-{2,}>|-{3,}|={2,}>|={3,}|-\.+->|-\.+-|--[ox]|==[ox])")
_PIPE_LABEL = re.compile(rf'{WS}*\|{WS}*(?:"([^"]*)"|([^|]*)){WS}*\|')
_TYPE_TAG = re.compile(rf"\[({'|'.join(get_args(NodeType))})\]{WS}*\Z", re.I | re.A)
_ACTOR = re.compile(r"\(actor\)", re.I | re.A)

# Longest openers first, so "[(" is tried before "[".
_SHAPES = (
    ("(((", ")))"),
    ("((", "))"),
    ("([", "])"),
    ("[[", "]]"),
    ("[(", ")]"),
    ("[/", "/]"),
    ("[\\", "\\]"),
    ("{{", "}}"),
    ("[", "]"),
    ("(", ")"),
    ("{", "}"),
    (">", "]"),
)


# "A&A-->B&B" makes an arrow per pair, so one short line could ask for millions. The browser has no
# such limit; no real design comes near it.
MAX_EDGES = 1_000


class _SyntaxProblem(Exception):
    pass


def _split_outside_quotes(text: str, separator: str) -> list[str]:
    parts, start, index, in_quote = [], 0, 0, False
    while index < len(text):
        if text[index] == '"':
            in_quote = not in_quote
        elif not in_quote and text.startswith(separator, index):
            parts.append(text[start:index])
            index += len(separator)
            start = index
            continue
        index += 1
    return [*parts, text[start:]]


def _node_type(label: str, opener: str) -> NodeType | None:
    """A [type] tag wins, then the older (actor) marker, then the [( )] datastore shape."""
    if tag := _TYPE_TAG.search(label):
        return tag[1].lower()
    if _ACTOR.search(label):
        return "person"
    return "datastore" if opener == "[(" else None


def plain_label(label: str) -> str:
    """A label without its [type] tag or (actor) marker."""
    return trim(re.sub(rf"{WS}*\(actor\)", "", _TYPE_TAG.sub("", label), count=1, flags=re.I | re.A))


class _Statement:
    """One line of a flowchart, read left to right."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.at = 0

    def _take(self, pattern: re.Pattern) -> re.Match | None:
        match = pattern.match(self.text, self.at)
        if match:
            self.at = match.end()
        return match

    def _rest(self) -> str:
        return trim(self.text[self.at :])

    def _label(self, node_id: str, closer: str) -> str:
        unclosed = _SyntaxProblem(f'the box "{node_id}" is not closed with {closer}')
        if self.text.startswith('"', self.at):
            end = self.text.find('"', self.at + 1)
            if end < 0:
                raise _SyntaxProblem(f'the label of "{node_id}" has no closing quote')
            label = self.text[self.at + 1 : end]
            end += 1
            while self.text.startswith(" ", end):
                end += 1
            if not self.text.startswith(closer, end):
                raise unclosed
        else:
            end = self.text.find(closer, self.at)
            if end < 0:
                raise unclosed
            label = self.text[self.at : end]
        self.at = end + len(closer)
        return trim(label)

    def _node(self) -> tuple[Node, bool] | None:
        """The box, and whether it was written with a label."""
        name = self._take(_NODE_ID)
        if not name:
            return None
        node, labelled = Node(name[0], name[0]), False
        for opener, closer in _SHAPES:
            if self.text.startswith(opener, self.at):
                self.at += len(opener)
                label = self._label(name[0], closer)
                node, labelled = Node(name[0], label, _node_type(label, opener)), True
                break
        self._take(_CLASS_SUFFIX)
        return node, labelled

    def _group(self) -> list[tuple[Node, bool]]:
        """Boxes joined with &."""
        group = []
        while read := self._node():
            group.append(read)
            if not self._take(_AMPERSAND):
                break
        return group

    def _link(self) -> str | None:
        if labelled := self._take(_LABELLED_LINK):
            return trim(labelled[1] if labelled[1] is not None else labelled[2])
        if not self._take(_PLAIN_LINK):
            raise _SyntaxProblem(f'couldn\'t read "{self._rest()}"')
        pipe = self._take(_PIPE_LABEL)
        return trim(pipe[1] if pipe[1] is not None else pipe[2]) if pipe else None

    def read(self, nodes: dict[str, Node], edges: list[Edge]) -> None:
        previous = self._group()
        if not previous:
            raise _SyntaxProblem(f'couldn\'t read "{self._rest()}"')
        _add(nodes, previous)
        self._take(_SPACE)
        while self.at < len(self.text):
            label = self._link()
            self._take(_SPACE)
            group = self._group()
            if not group:
                raise _SyntaxProblem("a connection needs a box at both ends")
            if len(edges) + len(previous) * len(group) > MAX_EDGES:
                raise _SyntaxProblem(f"the diagram has more than {MAX_EDGES} arrows")
            _add(nodes, group)
            edges += [Edge(source.id, target.id, label or None) for source, _ in previous for target, _ in group]
            previous = group
            self._take(_SPACE)


def _add(nodes: dict[str, Node], group: list[tuple[Node, bool]]) -> None:
    for node, labelled in group:
        # A later definition with a label wins, as in Mermaid itself.
        if labelled or node.id not in nodes:
            nodes[node.id] = node


def parse_flowchart(code: str) -> Diagram:
    nodes: dict[str, Node] = {}
    edges: list[Edge] = []

    def result(parse_error: str | None = None) -> Diagram:
        return Diagram(tuple(nodes.values()), tuple(edges), parse_error)

    seen_header = False
    for number, raw in enumerate(code.split("\n"), start=1):
        line = trim(_split_outside_quotes(raw, "%%")[0])
        if not line:
            continue
        if not seen_header:
            if not _HEADER.fullmatch(line):
                return result('A diagram must start with "flowchart TD" (or another flowchart direction).')
            seen_header = True
            continue
        for statement in map(trim, _split_outside_quotes(line, ";")):
            if not statement or _IGNORED.match(statement):
                continue
            try:
                _Statement(statement).read(nodes, edges)
            except _SyntaxProblem as problem:
                return result(f"Line {number}: {problem}.")
    return result()
