import json
import subprocess
import sys

import pytest

from design_it.cases import registry, views
from design_it.cases.registry import CASES, load_cases

PROBLEM = "Volunteers sign up on a shared sheet. Last week two shifts had nobody.\n"
CONTENT = {
    "title": "Volunteer Shifts",
    "client_name": "Ravi",
    "client_role": "Coordinator (fictional)",
    "summary": "Shifts go unfilled.",
    "key_points": [{"id": "kp.gaps", "label": "Unfilled shifts", "passages": ["two shifts had nobody"]}],
    "expected_decisions": [{"id": "ed.cover", "question": "Who covers a gap?", "good_answer_notes": "Ask the next match"}],
    "scenarios": [
        {
            "id": "sc.dropout",
            "given": "a volunteer cancels",
            "when": "the shift is tomorrow",
            "then": "a replacement is asked",
            "expected_decision_ids": ["ed.cover"],
            "expected_node_types": ["person"],
        }
    ],
    "rubric_anchors": [{"item": "decision", "verdict": "weak", "example": "Email everyone", "why": "Ignores who is free"}],
}


def write_case(root, folder="volunteer_shifts", problem=PROBLEM, **changes):
    (root / folder).mkdir()
    (root / folder / "problem.md").write_text(problem, encoding="utf-8")
    (root / folder / "case.json").write_text(json.dumps({**CONTENT, **changes}), encoding="utf-8")


def answers(case):
    """Every string that gives the assessment away."""
    for point in case.key_points:
        yield from (point.id, point.label)
    for decision in case.expected_decisions:
        yield from (decision.id, decision.question, decision.good_answer_notes)
    for anchor in case.rubric_anchors:
        yield from (anchor.example, anchor.why)


def test_list_offers_each_case_without_its_problem_text(client):
    cases = client.get("/api/cases").json()["cases"]
    assert [case["id"] for case in cases] == ["community-room"]
    assert set(cases[0]) == {"id", "title", "clientName", "clientRole", "summary"}


def test_detail_gives_the_problem_and_scenario_situations(client):
    body = client.get("/api/cases/community-room").json()
    assert set(body) == {"id", "title", "clientName", "clientRole", "summary", "problemMarkdown", "scenarios"}
    assert "Some notes never make it into the book" in body["problemMarkdown"]
    assert [scenario["id"] for scenario in body["scenarios"]] == ["sc.clash", "sc.no-smartphone", "sc.right-size"]
    assert all(set(scenario) == {"id", "given", "when", "then"} for scenario in body["scenarios"])


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_answers_never_leave_the_server(client, case):
    # Decoded, so an answer cannot slip past the check as \u escapes.
    sent = json.dumps([client.get("/api/cases").json(), client.get(f"/api/cases/{case.id}").json()], ensure_ascii=False)
    leaked = [text for text in answers(case) if json.dumps(text, ensure_ascii=False)[1:-1] in sent]
    assert leaked == []


def test_unknown_case_is_reported(client):
    response = client.get("/api/cases/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "unknown_case"


def test_a_new_folder_is_a_new_case_with_no_code_change(client, tmp_path, monkeypatch):
    write_case(tmp_path)
    cases = load_cases(tmp_path)
    monkeypatch.setattr(registry, "CASES", cases)
    monkeypatch.setattr(views, "CASES", cases)
    assert [case["title"] for case in client.get("/api/cases").json()["cases"]] == ["Volunteer Shifts"]
    assert client.get("/api/cases/volunteer-shifts").json()["problemMarkdown"] == PROBLEM


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"problem": "Something else entirely."}, "two shifts had nobody"),
        ({"expected_decisions": [{"id": "ed.other", "question": "q", "good_answer_notes": "n"}]}, "ed.cover"),
        ({"key_points": CONTENT["key_points"] * 2}, "repeated id"),
        ({"title": ""}, "title"),
        ({"clientname": "typo"}, "clientname"),
    ],
)
def test_a_broken_case_is_refused_by_name(tmp_path, changes, reason):
    write_case(tmp_path, **changes)
    with pytest.raises(ValueError, match="volunteer_shifts") as caught:
        load_cases(tmp_path)
    assert reason in str(caught.value)


def test_the_server_loads_cases_before_the_first_request():
    code = "import sys, config.asgi; sys.exit('design_it.cases.registry' not in sys.modules)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
