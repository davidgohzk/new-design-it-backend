from dataclasses import dataclass

from design_it.cases.types import NodeType


@dataclass(frozen=True)
class Node:
    id: str
    label: str
    type: NodeType | None = None


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    label: str | None = None


@dataclass(frozen=True)
class Diagram:
    """Everything read before `parse_error`, when there is one."""

    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]
    parse_error: str | None = None


@dataclass(frozen=True)
class Citation:
    excerpt: str
    # Whether the problem really contains the excerpt.
    valid: bool


@dataclass(frozen=True)
class Requirement:
    id: str
    text: str
    citations: tuple[Citation, ...]


@dataclass(frozen=True)
class Decision:
    id: str
    # Everything written for the decision, its fields included. `title` is the first line alone.
    text: str
    title: str
    because: tuple[str, ...]
    instead_of: str | None
    trade_off: str | None
    sketch_code: str | None
    sketch: Diagram | None


@dataclass(frozen=True)
class DesignDocument:
    requirements: tuple[Requirement, ...]
    decisions: tuple[Decision, ...]
    final: Diagram
