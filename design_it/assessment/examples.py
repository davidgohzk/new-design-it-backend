"""Finished designs an engineer can look at. Each is a real submission with the judges' replies saved, so
showing one makes no AI calls and still goes through the same scoring as a live assessment.

In a case's examples/ folder:
    <name>.md              the design
    <name>.answers.json    the scenario answers, as the browser would send them
    <name>.recorded.json   the judges' replies, written by tools/record_example.py
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from design_it.cases import registry
from design_it.cases.types import Case
from design_it.core.errors import ApiError

from .assemble import JudgeReplies
from .pipeline import CompletedAssessment
from .submission import ScenarioAnswer, Submission, read_submission

CASES_FOLDER = Path(registry.__file__).parent


@dataclass(frozen=True)
class Example:
    name: str
    completed: CompletedAssessment
    # What the replies were recorded from. If it no longer matches, they answer a different design.
    recorded_from: str


def read_answers(sent: list[dict]) -> tuple[ScenarioAnswer, ...]:
    """Scenario answers in the shape the browser sends."""
    return tuple(
        ScenarioAnswer(
            scenario_id=answer["scenarioId"],
            decision_ids=tuple(answer["decisionIds"]),
            node_ids=tuple(answer["nodeIds"]),
            explanation=answer["explanation"],
            not_handled=answer["notHandled"],
        )
        for answer in sent
    )


def fingerprint(submission: Submission) -> str:
    """Changes when anything the judges were shown changes, other than their prompts."""
    shown = [submission.case.model_dump(), submission.markdown, [asdict(answer) for answer in submission.answers]]
    return hashlib.sha256(json.dumps(shown, sort_keys=True).encode()).hexdigest()


def example_submission(case: Case, folder: Path, name: str) -> Submission:
    answers = json.loads((folder / f"{name}.answers.json").read_text(encoding="utf-8"))
    return read_submission(case, (folder / f"{name}.md").read_text(encoding="utf-8"), read_answers(answers))


def examples_folder(case: Case) -> Path:
    return CASES_FOLDER / case.id.replace("-", "_") / "examples"


def load_examples(case: Case) -> dict[str, Example]:
    examples = {}
    for path in sorted(examples_folder(case).glob("*.recorded.json")):
        name = path.name.removesuffix(".recorded.json")
        recorded = json.loads(path.read_text(encoding="utf-8"))
        completed = CompletedAssessment(
            submission=example_submission(case, path.parent, name),
            replies=JudgeReplies(**recorded["replies"]),
            assessed_at=datetime.fromisoformat(recorded["assessed_at"]),
            models=tuple(recorded["models"]),
            prompt_versions=recorded["prompt_versions"],
            failed_checks=(),
        )
        examples[name] = Example(name, completed, recorded["recorded_from"])
    return examples


EXAMPLES = {case.id: load_examples(case) for case in registry.CASES.values()}


def get_example(case_id: str, name: str) -> Example:
    registry.get_case(case_id)
    example = EXAMPLES.get(case_id, {}).get(name)
    if not example:
        raise ApiError(404, "unknown_example", "This case has no example with that name.")
    return example
