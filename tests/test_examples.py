import asyncio
import json

import pytest

from design_it.assessment.examples import EXAMPLES, fingerprint
from design_it.assessment.llm_judge.prompts import TASKS
from design_it.cases.registry import CASES
from tests.asgi import json_headers, read_events, request

EVERY_EXAMPLE = [pytest.param(example, id=f"{case_id}-{name}") for case_id, named in EXAMPLES.items() for name, example in named.items()]
# Readable to every judge, each of which looks for its own section.
NO_FINDINGS = json.dumps({task.section: [] for task in TASKS})
COMPLETE = "/api/cases/community-room/examples/complete"


def submit_example(example):
    raw = json.dumps({"caseId": "community-room", "document": example["document"], "answers": example["answers"]}).encode()
    _status, _headers, chunks, _received = asyncio.run(request("/api/assessments", raw, json_headers(raw)))
    name, result = read_events(chunks)[-1]
    assert name == "result", result
    return result


@pytest.mark.parametrize("example", EVERY_EXAMPLE)
def test_the_recording_matches_the_design_and_prompts(example):
    completed = example.completed
    advice = f"Run `python tools/record_example.py {completed.submission.case.id} {example.name}` and read its verdicts."
    assert example.recorded_from == fingerprint(completed.submission), f"The design or its case changed. {advice}"
    current = {task.name: task.version for task in TASKS}
    assert completed.prompt_versions == {name: current.get(name) for name in completed.prompt_versions}, f"A prompt changed. {advice}"


def test_the_community_room_has_both_examples(client):
    assert client.get("/api/cases/community-room/examples").json() == {"examples": ["complete", "flawed"]}


def test_an_example_has_everything_the_page_shows_and_calls_no_ai(client, fake):
    example = client.get(COMPLETE).json()
    assert "## Final diagram" in example["document"]
    assert [answer["scenarioId"] for answer in example["answers"]] == [scenario.id for scenario in CASES["community-room"].scenarios]
    assert example["result"]["caseId"] == "community-room"
    assert example["result"]["failedChecks"] == []
    assert example["result"]["goodAnswers"]
    assert fake.calls == []


def test_the_complete_design_carries_every_key_point_through(client):
    points = client.get(COMPLETE).json()["result"]["traceability"]["keyPoints"]
    assert {point["id"]: point["state"] for point in points} == {point.id: "carried_through" for point in CASES["community-room"].key_points}


def test_an_example_can_be_submitted_as_it_is(client, fake):
    example = client.get(COMPLETE).json()
    fake.content = NO_FINDINGS
    assert submit_example(example)["traceability"] == example["result"]["traceability"]


@pytest.mark.parametrize(
    ("path", "code"),
    [("/api/cases/community-room/examples/nope", "unknown_example"), ("/api/cases/nope/examples/complete", "unknown_case"), ("/api/cases/nope/examples", "unknown_case")],
)
def test_unknown_names_are_404(client, path, code):
    response = client.get(path)
    assert (response.status_code, response.json()["error"]["code"]) == (404, code)


def test_show_answers_off_hides_the_examples_and_the_good_answers(client, fake, settings):
    example = client.get(COMPLETE).json()
    fake.content = NO_FINDINGS
    settings.SHOW_ANSWERS = False
    assert client.get("/api/cases/community-room/examples").json() == {"examples": []}
    response = client.get(COMPLETE)
    assert (response.status_code, response.json()["error"]["code"]) == (404, "examples_off")
    result = submit_example(example)
    assert (result["goodAnswers"], result["keyPointPassages"]) == ([], [])
    assert result["traceability"]["keyPoints"]
