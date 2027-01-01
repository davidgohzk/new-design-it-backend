"""The parts of the assessment that are new, with results worked out by hand from the agreed rules."""

import pytest

from design_it.assessment.assemble import JudgeReplies, assemble, findings
from design_it.assessment.layers.traceability import check_traceability
from design_it.assessment.submission import ScenarioAnswer, read_submission
from design_it.cases.types import Case

F = "```"
CASE = Case(
    id="shifts",
    title="Volunteer Shifts",
    client_name="Ravi",
    client_role="Coordinator",
    summary="Shifts go unfilled.",
    problem="Volunteers sign up on a shared sheet. Last week two shifts had nobody.\n\nRavi said the\nfood bank turned people away. The sheet is public.",
    key_points=[
        {
            "id": "kp.gaps",
            "label": "Shifts go unfilled",
            "passages": ["Last week two shifts had nobody.", "food bank turned people away."],
        },
        {"id": "kp.public", "label": "Anyone can see the sheet", "passages": ["The sheet is public."]},
    ],
    expected_decisions=[{"id": "ed.cover", "question": "Who covers a gap?", "good_answer_notes": "The next match"}],
    scenarios=[
        {
            "id": "sc.dropout",
            "given": "a volunteer cancels",
            "when": "the shift is tomorrow",
            "then": "a replacement is asked",
            "expected_decision_ids": ["ed.cover"],
            "expected_node_types": ["datastore"],
        }
    ],
    rubric_anchors=[{"item": "decision", "verdict": "weak", "example": "Email everyone", "why": "Too broad"}],
)
ROTA = 'flowchart TD\n  Rota[("Rota [datastore]")]'
ANSWER = ScenarioAnswer("sc.dropout", ("D1",), ("Rota",), "The rota asks the next person")


def design(quote="two shifts had nobody", because="[R1](#R1)", sketch=ROTA, final=ROTA):
    drawn = f"  {F}mermaid\n{sketch}\n  {F}\n" if sketch else ""
    return (
        f'- **R1** Every shift is filled — [Problem](#cs "{quote}")\n'
        f"- **D1** Ask the next match\n  - Because: {because}\n  - Instead of: email everyone\n{drawn}"
        f"\n## Final diagram\n{F}mermaid\n{final}\n{F}\n"
    )


def submit(markdown, *answers):
    return read_submission(CASE, markdown, answers)


def states(markdown):
    return {point.key_point_id: point.state for point in check_traceability(submit(markdown)).key_points}


@pytest.mark.parametrize(
    ("changes", "state"),
    [
        ({}, "carried_through"),
        ({"quote": "The sheet is public"}, "missed"),
        ({"quote": "three shifts had nobody"}, "missed"),
        ({"because": "[R2](#R2)"}, "unused"),
        ({"sketch": None}, "not_drawn"),
        ({"sketch": "flowchart TD\n  Rota -->"}, "not_drawn"),
        ({"final": "flowchart TD\n  Other"}, "not_drawn"),
        ({"final": "flowchart TD\n  Rota -->"}, "not_drawn"),
    ],
)
def test_a_key_point_stops_where_the_chain_breaks(changes, state):
    assert states(design(**changes))["kp.gaps"] == state


@pytest.mark.parametrize(
    ("quote", "picked_up"),
    [
        ("Last week two shifts had nobody.", True),
        ("LAST   week", True),
        ("food bank turned people away", True),
        ("shared sheet. Last week two shifts", True),
        ("said the food bank turned", True),
        ("Volunteers sign up", False),
        ("the", False),
        ("sheet", False),
    ],
)
def test_a_quote_picks_up_a_point_only_if_it_lands_on_it_in_one_place(quote, picked_up):
    assert (states(design(quote=quote))["kp.gaps"] != "missed") is picked_up


def test_a_trace_names_the_items_it_went_through_and_the_gaps_are_listed():
    markdown = design(final='flowchart TD\n  Rota[("Rota [datastore]")] --> Mail["Mail [system]"]').replace(
        "- **D1**", "- **R2** Nobody quoted this\n- **D2** Just because\n- **D3** Cites a ghost\n  - Because: [R9](#R9)\n- **D1**"
    )
    result = check_traceability(submit(markdown))
    gaps, public = result.key_points
    assert (gaps.state, gaps.requirement_ids, gaps.decision_ids) == ("carried_through", ("R1",), ("D1",))
    assert (public.state, public.requirement_ids, public.decision_ids) == ("missed", (), ())
    assert result.uncited_requirements == ("R2",)
    assert result.unsupported_decisions == ("D2", "D3")
    assert result.unjustified_nodes == ("Mail",)
    assert result.unexplained_edges == (("Rota", "Mail"),)


PATH = [{"scenarioId": "sc.dropout", "decision": "sound", "diagram": "sound", "justification": "weak", "quotes": [{"source": "answer", "text": "asks the next person"}]}]
OUTCOME = [{"scenarioId": "sc.dropout", "verdict": "handled", "reason": "Covered", "quotes": [{"source": "answer", "text": "asks the next person"}]}]


@pytest.mark.parametrize(
    ("path", "backup", "outcome"),
    [(PATH, OUTCOME, "partly"), (None, OUTCOME, "handled"), (PATH, None, "partly"), (None, None, "uncertain")],
)
def test_the_backup_judge_counts_only_when_the_main_one_gave_no_answer(path, backup, outcome):
    result = assemble(submit(design(), ANSWER), JudgeReplies(scenario_path=path, scenario_outcome=backup))
    assert result.scenarios[0].outcome == outcome


@pytest.mark.parametrize(
    "answer",
    [None, ScenarioAnswer("sc.dropout", (), ("Rota",), "x"), ScenarioAnswer("sc.dropout", ("D1",), (), "  ")],
)
def test_an_incomplete_answer_is_not_handled(answer):
    result = assemble(submit(design(), *([answer] if answer else [])), JudgeReplies(scenario_path=PATH))
    assert result.scenarios[0].outcome == "not_handled"


def test_missing_replies_leave_the_measured_layers_standing():
    result = assemble(submit(design(), ANSWER), JudgeReplies())
    assert result.traceability.key_points[0].state == "carried_through"
    assert {item.verdict for item in result.rationale} == {"uncertain"}
    assert (result.links, result.overall_review, result.suggestions) == (None, None, ())


def test_invented_quotes_are_dropped_and_counted():
    run = [{"itemId": "R1", "verdict": "sound", "reason": "ok", "quotes": [{"source": "doc", "text": "nobody wrote this"}]}]
    result = assemble(submit(design(), ANSWER), JudgeReplies(rationale_runs=[run, run, run]))
    assert result.rationale[0].verdict == "uncertain"
    assert result.discarded_quotes == 3


def test_findings_tell_the_later_judges_what_was_measured():
    told = findings(assemble(submit(design(), ANSWER), JudgeReplies(scenario_outcome=OUTCOME)))
    assert set(told) == {"traceability", "rationale", "scenario_adequacy"}
    assert told["traceability"]["keyPoints"][0]["state"] == "carried_through"
    assert told["scenario_adequacy"] == [{"scenarioId": "sc.dropout", "outcome": "handled", "pickProblems": []}]


def test_a_passage_must_be_in_one_place():
    with pytest.raises(ValueError, match="exactly once"):
        Case(**{**CASE.model_dump(), "problem": CASE.problem + " The sheet is public."})
