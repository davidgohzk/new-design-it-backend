"""L4: does the design handle each scenario, and is the path the engineer picked sound?

Code checks the picks. Two judges read the same evidence: scenario_path is the main one, and
scenario_outcome stands in when scenario_path gave no answer.
"""

from dataclasses import asdict, dataclass
from typing import Literal

from design_it.cases.types import Scenario
from design_it.design_document.mermaid import plain_label
from design_it.design_document.types import DesignDocument, Node

from ..llm_judge.quotes import QuoteChecker
from ..llm_judge.reading import by_id, dicts, first_words, shortened
from ..submission import ScenarioAnswer, Submission
from .links import Verdict, read_verdict

Outcome = Literal["handled", "partly", "not_handled", "uncertain"]
_MARKED = "Marked not handled."


@dataclass(frozen=True)
class PickProblem:
    kind: Literal["broken_link", "no_decision", "missing_type"]
    message: str


@dataclass(frozen=True)
class PathPart:
    verdict: Verdict
    reason: str


@dataclass(frozen=True)
class PathResult:
    outcome: Outcome
    decision: PathPart
    diagram: PathPart
    justification: PathPart
    quotes: tuple[str, ...] = ()


@dataclass(frozen=True)
class OutcomeResult:
    outcome: Outcome
    reason: str | None
    quotes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScenarioResult:
    answer: ScenarioAnswer
    pick_problems: tuple[PickProblem, ...]
    # None when the main judge gave no answer; then the outcome is the backup's.
    path: PathResult | None
    backup: OutcomeResult | None

    @property
    def outcome(self) -> Outcome:
        result = self.path or self.backup
        return result.outcome if result else "uncertain"


def _boxes(document: DesignDocument) -> dict[str, Node]:
    """Every box: the final diagram's, then any that are only in a sketch."""
    boxes = {node.id: node for node in document.final.nodes}
    for decision in document.decisions:
        for node in decision.sketch.nodes if decision.sketch else ():
            boxes.setdefault(node.id, node)
    return boxes


def check_picks(scenario: Scenario, answer: ScenarioAnswer, document: DesignDocument) -> tuple[PickProblem, ...]:
    if answer.not_handled:
        return ()
    decisions = {decision.id: decision for decision in document.decisions}
    boxes = _boxes(document)
    picked = [decisions[each] for each in answer.decision_ids if each in decisions]
    sketched = {node.id for decision in picked if decision.sketch for node in decision.sketch.nodes}
    types = {boxes[each].type for each in answer.node_ids if each in boxes}
    problems = [
        *(
            PickProblem("broken_link", f"{each} isn't a decision in the doc.")
            for each in answer.decision_ids
            if each not in decisions
        ),
        *(
            PickProblem("broken_link", f"`{each}` isn't a box in the diagram.")
            for each in answer.node_ids
            if each not in boxes
        ),
    ]
    if not answer.decision_ids:
        problems.append(PickProblem("no_decision", "No decision was picked."))
    problems += [
        PickProblem("broken_link", f"`{each}` isn't in the sketch of any decision picked for this scenario.")
        for each in answer.node_ids
        if each in boxes and each not in sketched
    ]
    problems += [
        PickProblem("missing_type", f"No picked box is a [{each}].")
        for each in scenario.expected_node_types
        if each not in types
    ]
    return tuple(problems)


def scenario_evidence(submission: Submission) -> dict:
    """The scenarios to judge. One marked not handled needs no judge."""
    document = submission.document
    decisions = {decision.id: decision for decision in document.decisions}
    boxes = _boxes(document)
    expected = {each.id: each for each in submission.case.expected_decisions}
    final = {
        "nodes": [asdict(node) for node in document.final.nodes],
        "edges": [
            {"from": edge.source, "to": edge.target} | ({"label": edge.label} if edge.label else {})
            for edge in document.final.edges
        ],
    }
    scenarios = []
    for scenario, answer in zip(submission.case.scenarios, submission.answers, strict=True):
        if answer.not_handled:
            continue
        picked = [(each, decisions.get(each)) for each in answer.decision_ids]
        scenarios.append(
            {
                "scenarioId": scenario.id,
                "given": scenario.given,
                "when": scenario.when,
                "then": scenario.then,
                "expectedDecisions": [
                    {"id": each, "question": expected[each].question, "goodAnswerNotes": expected[each].good_answer_notes}
                    for each in scenario.expected_decision_ids
                ],
                "pickedDecisions": [{"id": each, "text": found.title if found else ""} for each, found in picked],
                "pickedBoxes": [plain_label(boxes[each].label if each in boxes else each) for each in answer.node_ids],
                "selectedDecisionSketches": [
                    {"id": each, "sketch": (found.sketch_code if found else None) or ""} for each, found in picked
                ],
                "finalDiagram": final,
                "oneLiner": answer.explanation,
            }
        )
    return {"scenarios": scenarios}


def _quotes(reply: dict, answer: ScenarioAnswer, submission: Submission, quotes: QuoteChecker) -> tuple[str, ...]:
    found = []
    for quote in dicts(reply.get("quotes")):
        source = answer.explanation if quote.get("source") == "answer" else submission.markdown
        if kept := quotes.check(source, quote.get("text")):
            found.append(kept)
    return tuple(found)


def _read_path(
    reply: dict, problems: tuple[PickProblem, ...], answer: ScenarioAnswer, submission: Submission, quotes: QuoteChecker
) -> PathResult:
    if answer.not_handled:
        marked = PathPart("unsound", _MARKED)
        return PathResult("not_handled", marked, marked, marked)
    found = _quotes(reply, answer, submission, quotes)
    reasons = reply.get("reasons") if isinstance(reply.get("reasons"), dict) else {}

    def part(name: str) -> PathPart:
        return PathPart(read_verdict(reply.get(name)) if found else "uncertain", shortened(reasons.get(name), 240))

    decision, diagram, justification = part("decision"), part("diagram"), part("justification")
    kinds = {problem.kind for problem in problems}
    if kinds & {"broken_link", "missing_type"}:
        # What code can see about the picks outranks the judge, and is what the engineer should read.
        verdict = diagram.verdict
        if "broken_link" in kinds:
            verdict = "unsound"
        elif verdict == "sound":
            verdict = "weak"
        diagram = PathPart(verdict, " ".join(problem.message for problem in problems))
    verdicts = {decision.verdict, diagram.verdict, justification.verdict}
    outcome: Outcome = (
        "handled"
        if verdicts == {"sound"}
        else "not_handled"
        if verdicts == {"unsound"}
        else "uncertain"
        if "uncertain" in verdicts
        else "partly"
    )
    return PathResult(outcome, decision, diagram, justification, found)


def _read_outcome(
    reply: dict, answer: ScenarioAnswer, submission: Submission, quotes: QuoteChecker
) -> OutcomeResult:
    if answer.not_handled:
        return OutcomeResult("not_handled", _MARKED)
    if reply.get("verdict") not in ("handled", "partly", "not_handled"):
        return OutcomeResult("uncertain", None)
    found = _quotes(reply, answer, submission, quotes)
    return OutcomeResult(reply["verdict"] if found else "uncertain", first_words(reply.get("reason"), 25), found)


def read_scenarios(
    submission: Submission, path_answers: list | None, outcome_answers: list | None, quotes: QuoteChecker
) -> tuple[ScenarioResult, ...]:
    """None for a judge means it was asked and failed."""
    paths, outcomes = by_id(path_answers, "scenarioId"), by_id(outcome_answers, "scenarioId")
    results = []
    for scenario, answer in zip(submission.case.scenarios, submission.answers, strict=True):
        problems = check_picks(scenario, answer, submission.document)
        path = backup = None
        if path_answers is not None:
            path = _read_path(paths.get(scenario.id, {}), problems, answer, submission, quotes)
        if outcome_answers is not None:
            backup = _read_outcome(outcomes.get(scenario.id, {}), answer, submission, quotes)
        results.append(ScenarioResult(answer, problems, path, backup))
    return tuple(results)
