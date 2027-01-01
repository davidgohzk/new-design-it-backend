"""L2: does each key point of the problem reach a requirement, a decision and the final diagram?

Code only. It shows that a point was quoted and linked, not that it was understood; the rationale
layer judges that.
"""

from dataclasses import dataclass
from typing import Literal

from design_it.cases.types import KeyPoint
from design_it.design_document.citations import comparable
from design_it.design_document.consistency import check_consistency, usable_sketches
from design_it.design_document.text import trim
from design_it.design_document.types import DesignDocument

from ..submission import Submission

State = Literal["missed", "unused", "not_drawn", "carried_through"]


@dataclass(frozen=True)
class KeyPointTrace:
    key_point_id: str
    label: str
    state: State
    requirement_ids: tuple[str, ...]
    decision_ids: tuple[str, ...]


@dataclass(frozen=True)
class Traceability:
    key_points: tuple[KeyPointTrace, ...]
    uncited_requirements: tuple[str, ...]
    unsupported_decisions: tuple[str, ...]
    unjustified_nodes: tuple[str, ...]
    unexplained_edges: tuple[tuple[str, str], ...]


def _span(problem: str, text: str) -> tuple[int, int] | None:
    """Where the text is, if that is exactly one place. "the" is everywhere, so it points at nothing."""
    if problem.count(text) != 1:
        return None
    start = problem.index(text)
    return start, start + len(text)


def _quotes(problem: str, excerpt: str, point: KeyPoint) -> bool:
    quote = _span(problem, comparable(excerpt))
    if not quote:
        return False
    passages = (_span(problem, comparable(passage)) for passage in point.passages)
    return any(passage and quote[0] < passage[1] and passage[0] < quote[1] for passage in passages)


def _drawn_decisions(document: DesignDocument, inconsistent: tuple[str, ...]) -> set[str]:
    if document.final.parse_error or not document.final.nodes:
        return set()
    return {decision.id for decision in usable_sketches(document.decisions)} - set(inconsistent)


def check_traceability(submission: Submission) -> Traceability:
    document = submission.document
    problem = comparable(submission.case.problem)
    consistency = check_consistency(document)
    drawn = _drawn_decisions(document, consistency.inconsistent_decisions)
    requirements = [requirement for requirement in document.requirements if trim(requirement.text)]

    traces = []
    for point in submission.case.key_points:
        cited_by = tuple(
            requirement.id
            for requirement in requirements
            if any(_quotes(problem, citation.excerpt, point) for citation in requirement.citations if citation.valid)
        )
        used_by = tuple(each.id for each in document.decisions if set(each.because) & set(cited_by))
        state: State = (
            "missed"
            if not cited_by
            else "unused"
            if not used_by
            else "carried_through"
            if drawn & set(used_by)
            else "not_drawn"
        )
        traces.append(KeyPointTrace(point.id, point.label, state, cited_by, used_by))

    requirement_ids = {requirement.id for requirement in document.requirements}
    return Traceability(
        key_points=tuple(traces),
        uncited_requirements=tuple(
            each.id for each in requirements if not any(citation.valid for citation in each.citations)
        ),
        unsupported_decisions=tuple(
            each.id for each in document.decisions if not each.because or set(each.because) - requirement_ids
        ),
        unjustified_nodes=consistency.unjustified_nodes,
        unexplained_edges=consistency.unexplained_edges,
    )
