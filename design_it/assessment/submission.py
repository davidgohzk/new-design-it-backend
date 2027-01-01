from dataclasses import dataclass, replace

from design_it.cases.types import Case
from design_it.design_document.parse import parse_design_document
from design_it.design_document.text import trim
from design_it.design_document.types import DesignDocument


@dataclass(frozen=True)
class ScenarioAnswer:
    scenario_id: str
    decision_ids: tuple[str, ...] = ()
    node_ids: tuple[str, ...] = ()
    explanation: str = ""
    not_handled: bool = False


@dataclass(frozen=True)
class Submission:
    """What an engineer handed in for one case. `answers` has one entry per scenario, in case order."""

    case: Case
    markdown: str
    document: DesignDocument
    answers: tuple[ScenarioAnswer, ...]

    @property
    def known_ids(self) -> set[str]:
        """Every id an AI reply may refer to."""
        diagrams = [self.document.final, *(each.sketch for each in self.document.decisions if each.sketch)]
        return {
            *(point.id for point in self.case.key_points),
            *(scenario.id for scenario in self.case.scenarios),
            *(item.id for item in self.document.requirements),
            *(item.id for item in self.document.decisions),
            *(node.id for diagram in diagrams for node in diagram.nodes),
        }


def read_submission(case: Case, markdown: str, answers: tuple[ScenarioAnswer, ...]) -> Submission:
    """An answer that is missing, picks no decision or explains nothing counts as not handled."""
    given: dict[str, ScenarioAnswer] = {}
    for answer in answers:
        given.setdefault(answer.scenario_id, answer)
    complete = []
    for scenario in case.scenarios:
        answer = given.get(scenario.id) or ScenarioAnswer(scenario.id)
        unanswered = not answer.decision_ids or not trim(answer.explanation)
        complete.append(replace(answer, not_handled=answer.not_handled or unanswered))
    return Submission(case, markdown, parse_design_document(markdown, case.problem), tuple(complete))
