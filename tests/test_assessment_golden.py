"""The parts of the assessment whose rules did not change give the browser's old answers."""

import json
import os
from dataclasses import asdict
from pathlib import Path

import pytest

from design_it.assessment.assemble import JudgeReplies, assemble
from design_it.assessment.layers.links import find_links, link_evidence
from design_it.assessment.layers.rationale import rationale_evidence, rationale_questions
from design_it.assessment.layers.scenario_adequacy import scenario_evidence
from design_it.assessment.submission import ScenarioAnswer, read_submission
from design_it.cases.types import Case

FOLDER = Path(__file__).parent / "golden"
DOCUMENTS = json.loads((FOLDER / "design_documents.json").read_text(encoding="utf-8"))
MARKDOWN = {sample["name"]: sample["markdown"] for sample in DOCUMENTS["samples"]}
GOLDEN = json.loads(Path(os.environ.get("GOLDEN_ASSESSMENT", FOLDER / "assessment.json")).read_text(encoding="utf-8"))
CASE = Case(id="sample", problem=DOCUMENTS["problem"], **GOLDEN["case"])


def submission_of(sample):
    answers = tuple(
        ScenarioAnswer(**{**answer, "decision_ids": tuple(answer["decision_ids"]), "node_ids": tuple(answer["node_ids"])})
        for answer in sample["answers"]
    )
    return read_submission(CASE, MARKDOWN[sample["document"]], answers)


def path_of(result):
    parts = {name: [getattr(result, name).verdict, getattr(result, name).reason] for name in ("decision", "diagram", "justification")}
    return {"outcome": result.outcome, **parts, "quotes": result.quotes}


@pytest.mark.parametrize("sample", GOLDEN["samples"], ids=lambda sample: sample["document"])
def test_gives_the_old_answers(sample):
    submission = submission_of(sample)
    questions = rationale_questions(submission.document)
    result = assemble(submission, JudgeReplies(**sample["replies"]))
    answer = {
        "evidence": {
            "rationale": rationale_evidence(CASE, questions)["items"],
            "links": link_evidence(find_links(submission.document))["links"],
            "scenarios": scenario_evidence(submission)["scenarios"],
        },
        "rationale": [asdict(item) for item in result.rationale],
        "links": [asdict(link) for link in result.links],
        "pick_problems": [[problem.message for problem in each.pick_problems] for each in result.scenarios],
        "path": [path_of(each.path) for each in result.scenarios],
        "backup": [asdict(each.backup) for each in result.scenarios],
        "overall_review": [{key: value for key, value in asdict(each).items() if key != "label"} for each in result.overall_review],
        "suggestions": [asdict(each) for each in result.suggestions],
    }
    assert json.loads(json.dumps(answer)) == sample["expected"]
