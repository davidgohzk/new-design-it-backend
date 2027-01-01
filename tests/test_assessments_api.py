import asyncio
import json

import openai
import pytest

from design_it.assessment import stream
from design_it.assessment.llm_judge.prompts import TASKS
from design_it.cases import registry
from tests.asgi import json_headers, read_events, request
from tests.fakes import status_error
from tests.test_assessment import CASE, design

TASK_OF = {task.prompt: task for task in TASKS}
ANSWER = {"scenarioId": "sc.dropout", "decisionIds": ["D1"], "nodeIds": ["Rota"], "explanation": "The rota asks the next person"}
SOUND = {"verdict": "sound", "reason": "ok", "quotes": [{"source": "doc", "text": "Ask the next match"}]}
REPLIES = {
    "rationale": [{"itemId": "D1", **SOUND}],
    "link_rationale": [{"id": "R1>D1", "verdict": "weak", "reason": "ok", "quote": "Ask the next match"}],
    "scenario_path": [{"scenarioId": "sc.dropout", "decision": "sound", "diagram": "sound", "justification": "sound", "quotes": [{"source": "answer", "text": "asks the next person"}]}],
    "scenario_outcome": [{"scenarioId": "sc.dropout", "verdict": "partly", "quotes": [{"source": "answer", "text": "asks the next person"}]}],
    "overall_review": [{"id": "security", "verdict": "weak", "summary": "Anyone can see the sheet."}],
    "suggestions": [{"stage": "traceability", "text": "Quote the public sheet.", "refs": ["kp.public"]}],
}


def asked(kwargs):
    return TASK_OF[kwargs["messages"][0]["content"]]


@pytest.fixture(autouse=True)
def judged_case(monkeypatch, fake):
    """The small case from test_assessment.py, and judges that answer REPLIES unless a test says otherwise."""
    monkeypatch.setitem(registry.CASES, "shifts", CASE)
    fake.broken = {}

    def respond(kwargs):
        task = asked(kwargs)
        return fake.broken.get(task.name) or json.dumps({task.section: REPLIES[task.name]})

    fake.responder = respond


def submission(**changes):
    return {"caseId": "shifts", "document": design(), "answers": [ANSWER], **changes}


def submit(body=None, **options):
    raw = json.dumps(body or submission()).encode()
    return asyncio.run(request("/api/assessments", raw, json_headers(raw), **options))


def result_of(chunks):
    name, data = read_events(chunks)[-1]
    assert name == "result", data
    return data


def progress_of(chunks):
    return [(data["check"], data["status"]) for name, data in read_events(chunks) if name == "progress"]


def test_a_submission_returns_every_layer(fake):
    status, headers, chunks, _received = submit()
    assert status == 200
    assert headers[b"Content-Type"] == b"text/event-stream"
    result = result_of(chunks)
    assert result["caseId"] == "shifts"
    assert result["traceability"]["keyPoints"][0] == {
        "id": "kp.gaps", "label": "Shifts go unfilled", "state": "carried_through", "requirementIds": ["R1"], "decisionIds": ["D1"],
    }
    assert {item["itemId"]: item["verdict"] for item in result["rationale"]} == {"R1": "uncertain", "D1": "sound", "D1-sketch": "uncertain"}
    assert {link["id"]: link["verdict"] for link in result["links"]}["R1>D1"] == "weak"
    assert [(each["scenarioId"], each["outcome"], each["pickProblems"]) for each in result["scenarios"]] == [("sc.dropout", "handled", [])]
    assert next(each for each in result["overallReview"] if each["id"] == "security")["verdict"] == "weak"
    assert result["suggestions"] == [{"layer": "traceability", "text": "Quote the public sheet.", "refs": ["kp.public"]}]
    assert result["goodAnswers"] == [{"scenarioId": "sc.dropout", "question": "Who covers a gap?", "notes": "The next match"}]
    assert result["failedChecks"] == []


def test_a_result_records_the_model_and_prompts_that_made_it():
    result = result_of(submit()[2])
    assert result["models"] == ["model-that-answered"]
    assert result["promptVersions"] == {task.name: task.version for task in TASKS}


def test_progress_arrives_while_the_judges_are_still_working(fake):
    fake.delay = 0.05
    _status, _headers, chunks, _received = submit()
    times = [at for at, _chunk in chunks]
    # Eight calls, two at a time, with a second stage that waits for the first.
    assert times[-1] - times[0] > 0.15
    assert len({round(at, 2) for at in times}) >= 4
    progress = progress_of(chunks)
    assert progress[0] == ("traceability", "done")
    for task in TASKS:
        assert [status for check, status in progress if check == task.name] == ["running", "done"]


def test_one_submission_makes_eight_calls_two_at_a_time(fake):
    fake.delay = 0.01
    submit()
    names = [asked(call).name for call in fake.calls]
    assert sorted(names[:6]) == ["link_rationale", *["rationale"] * 3, "scenario_outcome", "scenario_path"]
    assert sorted(names[6:]) == ["overall_review", "suggestions"]
    assert fake.most_active == 2


def test_closing_the_page_stops_the_remaining_calls(fake):
    fake.delay = 0.05

    async def leave_then_wait():
        raw = json.dumps(submission()).encode()
        await request("/api/assessments", raw, json_headers(raw), leave_after=2)
        made = len(fake.calls)
        await asyncio.sleep(0.2)
        return made

    assert asyncio.run(leave_then_wait()) == len(fake.calls) < 8
    assert fake.active == 0
    assert stream._running == 0


@pytest.mark.parametrize("judge", ["rationale", "link_rationale", "overall_review", "suggestions"])
def test_one_failed_judge_leaves_the_rest(fake, judge):
    fake.broken[judge] = status_error(openai.InternalServerError, 500)
    _status, _headers, chunks, _received = submit()
    result = result_of(chunks)
    assert result["failedChecks"] == [judge]
    assert judge not in result["promptVersions"]
    assert (judge, "failed") in progress_of(chunks)
    assert result["scenarios"][0]["outcome"] == "handled"


def test_the_backup_scenario_judge_steps_in(fake):
    fake.broken["scenario_path"] = "not json"
    scenario = result_of(submit()[2])["scenarios"][0]
    assert (scenario["outcome"], scenario["path"], scenario["backup"]["outcome"]) == ("partly", None, "partly")


def test_if_no_judge_answers_the_reason_is_reported(fake):
    fake.error_before = status_error(openai.AuthenticationError, 401)
    name, data = read_events(submit()[2])[-1]
    assert (name, data["code"]) == ("error", "server_key_rejected")
    assert all(asked(call).name not in ("overall_review", "suggestions") for call in fake.calls)


def test_a_crash_ends_the_stream_with_an_error(fake):
    fake.broken["link_rationale"] = RuntimeError("secret detail")
    _status, _headers, chunks, _received = submit()
    name, data = read_events(chunks)[-1]
    assert (name, data["code"]) == ("error", "server_error")
    assert "secret detail" not in "".join(chunk for _at, chunk in chunks)


def test_an_empty_design_is_assessed_without_asking_about_nothing(fake):
    _status, _headers, chunks, _received = submit(submission(document="", answers=[]))
    assert [asked(call).name for call in fake.calls] == ["suggestions"]
    assert ("rationale", "skipped") in progress_of(chunks)
    result = result_of(chunks)
    assert {point["state"] for point in result["traceability"]["keyPoints"]} == {"missed"}
    assert result["scenarios"][0]["outcome"] == "not_handled"
    assert result["failedChecks"] == []


def test_a_quiet_stream_sends_heartbeats(fake, monkeypatch):
    monkeypatch.setattr(stream, "HEARTBEAT_SECONDS", 0.01)
    fake.delay = 0.05
    assert any(chunk.startswith(":") for _at, chunk in submit()[2])


@pytest.mark.parametrize(
    ("changes", "status", "code"),
    [
        ({"caseId": "nope"}, 404, "unknown_case"),
        ({"document": "x" * 30_001}, 400, "invalid_request"),
        ({"answers": [{**ANSWER, "explanation": "x" * 301}]}, 400, "invalid_request"),
        ({"answers": [{"scenarioId": "sc.dropout"}]}, 400, "invalid_request"),
        ({"document": None}, 400, "invalid_request"),
    ],
)
def test_a_bad_submission_is_refused_before_the_stream_opens(fake, changes, status, code):
    got, headers, chunks, _received = submit(submission(**changes))
    assert got == status
    assert json.loads(chunks[0][1])["error"]["code"] == code
    assert fake.calls == []


def test_too_many_at_once_are_refused_before_they_start(fake, settings):
    settings.MAX_RUNNING_ASSESSMENTS = 1
    fake.delay = 0.02
    raw = json.dumps(submission()).encode()

    async def second_while_first_runs():
        first = asyncio.create_task(request("/api/assessments", raw, json_headers(raw)))
        await asyncio.sleep(0.03)
        second = await request("/api/assessments", raw, json_headers(raw))
        return await first, second

    first, second = asyncio.run(second_while_first_runs())
    assert read_events(first[2])[-1][0] == "result"
    assert second[0] == 503
    assert second[1][b"Retry-After"] == b"60"
    assert json.loads(second[2][0][1])["error"]["code"] == "busy"


def test_a_missing_key_is_reported(settings):
    settings.SOCLAAS_API_KEY = None
    status, _headers, chunks, _received = submit()
    assert (status, json.loads(chunks[0][1])["error"]["code"]) == (503, "no_server_key")
