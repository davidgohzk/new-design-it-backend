"""Compares each decision's sketch with the final diagram. A box id means the same box everywhere, and
arrows match on direction, not on label.
"""

from dataclasses import dataclass

from .types import Decision, DesignDocument


@dataclass(frozen=True)
class Consistency:
    # Decisions whose sketch shows a box or an arrow that the final diagram lacks.
    inconsistent_decisions: tuple[str, ...] = ()
    # Final boxes, other than people, that are in no sketch.
    unjustified_nodes: tuple[str, ...] = ()
    # Final arrows, as (source, target), that are in no sketch.
    unexplained_edges: tuple[tuple[str, str], ...] = ()


def usable_sketches(decisions: tuple[Decision, ...]) -> list[Decision]:
    """Decisions with a sketch that can be compared: it has boxes and was read without error."""
    return [each for each in decisions if each.sketch and each.sketch.nodes and not each.sketch.parse_error]


def check_consistency(document: DesignDocument) -> Consistency:
    final = document.final
    if final.parse_error:
        return Consistency()
    boxes = {node.id for node in final.nodes}
    arrows = dict.fromkeys((edge.source, edge.target) for edge in final.edges)
    sketched_boxes: set[str] = set()
    sketched_arrows: set[tuple[str, str]] = set()
    inconsistent: set[str] = set()
    sketches = usable_sketches(document.decisions)
    for decision in sketches:
        sketch_boxes = {node.id for node in decision.sketch.nodes}
        sketch_arrows = {(edge.source, edge.target) for edge in decision.sketch.edges}
        if not (sketch_boxes <= boxes and sketch_arrows <= arrows.keys()):
            inconsistent.add(decision.id)
        sketched_boxes |= sketch_boxes
        sketched_arrows |= sketch_arrows
    return Consistency(
        inconsistent_decisions=tuple(each.id for each in sketches if each.id in inconsistent),
        unjustified_nodes=tuple(
            node.id for node in final.nodes if node.type != "person" and node.id not in sketched_boxes
        ),
        unexplained_edges=tuple(arrow for arrow in arrows if arrow not in sketched_arrows),
    )
