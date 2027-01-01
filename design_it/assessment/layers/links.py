"""Does each link in the chain make sense? Shown on the traceability graph, beside the code checks."""

from dataclasses import asdict, dataclass
from typing import Literal

from design_it.design_document.types import DesignDocument

from ..llm_judge.quotes import QuoteChecker
from ..llm_judge.reading import by_id, shortened

Verdict = Literal["sound", "weak", "unsound", "uncertain"]


def read_verdict(value: object) -> Verdict:
    return value if value in ("sound", "weak", "unsound") else "uncertain"


@dataclass(frozen=True)
class Link:
    id: str
    source: str
    target: str
    source_text: str
    target_text: str


@dataclass(frozen=True)
class LinkResult:
    id: str
    source: str
    target: str
    verdict: Verdict
    reason: str
    quote: str | None


def find_links(document: DesignDocument) -> list[Link]:
    """Problem to requirement, requirement to decision, decision to sketch, sketch to final box."""
    requirements = {requirement.id: requirement.text for requirement in document.requirements}
    boxes = {node.id: node.label for node in document.final.nodes}
    links = [
        Link(f"problem>{requirement.id}", "problem", requirement.id, citation.excerpt, requirement.text)
        for requirement in document.requirements
        for citation in requirement.citations
        if citation.valid
    ]
    for decision in document.decisions:
        sketch_id = f"{decision.id}-sketch"
        code = decision.sketch_code or ""
        links += [
            Link(f"{each}>{decision.id}", each, decision.id, requirements.get(each, ""), decision.text)
            for each in decision.because
        ]
        if code:
            links.append(Link(f"{decision.id}>{sketch_id}", decision.id, sketch_id, decision.text, code))
        links += [
            Link(f"{sketch_id}>{node.id}", sketch_id, node.id, code, boxes[node.id])
            for node in (decision.sketch.nodes if decision.sketch else ())
            if node.type != "person" and node.id in boxes
        ]
    return links


def link_evidence(links: list[Link]) -> dict:
    renamed = {"source": "from", "target": "to", "source_text": "sourceText", "target_text": "targetText"}
    return {"links": [{renamed.get(key, key): value for key, value in asdict(link).items()} for link in links]}


def read_links(links: list[Link], answers: list, quotes: QuoteChecker) -> tuple[LinkResult, ...]:
    judged = by_id(answers, "id")
    results = []
    for link in links:
        answer = judged.get(link.id, {})
        quote = quotes.check(f"{link.source_text}\n{link.target_text}", answer.get("quote"))
        verdict = read_verdict(answer.get("verdict")) if quote else "uncertain"
        results.append(
            LinkResult(link.id, link.source, link.target, verdict, shortened(answer.get("reason"), 240), quote)
        )
    return tuple(results)
