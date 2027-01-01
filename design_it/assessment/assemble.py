"""Puts the result together from the code checks and the judges' replies. No model calls: the same
replies always give the same result.
"""

from dataclasses import dataclass, field

from .layers.links import LinkResult, find_links, read_links
from .layers.overall_review import CharacteristicReview, read_review
from .layers.rationale import RationaleItem, rationale_questions, read_rationale
from .layers.scenario_adequacy import ScenarioResult, read_scenarios
from .layers.suggestions import Suggestion, read_suggestions
from .layers.traceability import Traceability, check_traceability
from .llm_judge.quotes import QuoteChecker
from .submission import Submission


@dataclass
class JudgeReplies:
    """What each judge answered, unchecked. None means it gave no answer."""

    rationale_runs: list[list] = field(default_factory=list)
    link_rationale: list | None = None
    scenario_path: list | None = None
    scenario_outcome: list | None = None
    overall_review: list | None = None
    suggestions: list | None = None


@dataclass(frozen=True)
class Assessment:
    """Separate results, never one score."""

    traceability: Traceability
    rationale: tuple[RationaleItem, ...]
    scenarios: tuple[ScenarioResult, ...]
    # None when the judge gave no answer.
    links: tuple[LinkResult, ...] | None
    overall_review: tuple[CharacteristicReview, ...] | None
    suggestions: tuple[Suggestion, ...]
    # How many AI quotes were thrown away because nobody wrote them.
    discarded_quotes: int


def assemble(submission: Submission, replies: JudgeReplies) -> Assessment:
    quotes = QuoteChecker()
    document = submission.document
    links, review = replies.link_rationale, replies.overall_review
    return Assessment(
        traceability=check_traceability(submission),
        rationale=read_rationale(rationale_questions(document), replies.rationale_runs, submission, quotes),
        scenarios=read_scenarios(submission, replies.scenario_path, replies.scenario_outcome, quotes),
        links=None if links is None else read_links(find_links(document), links, quotes),
        overall_review=None if review is None else read_review(submission, review, quotes),
        suggestions=read_suggestions(submission, replies.suggestions or [], quotes),
        discarded_quotes=quotes.discarded,
    )


def findings(assessment: Assessment) -> dict:
    """What the overall review and the suggestions are told about the measured layers."""
    trace = assessment.traceability
    return {
        "traceability": {
            "keyPoints": [
                {
                    "keyPointId": point.key_point_id,
                    "topic": point.label,
                    "state": point.state,
                    "requirementIds": point.requirement_ids,
                    "decisionIds": point.decision_ids,
                }
                for point in trace.key_points
            ],
            "uncitedRequirements": trace.uncited_requirements,
            "unsupportedDecisions": trace.unsupported_decisions,
            "unjustifiedNodes": trace.unjustified_nodes,
            "unexplainedEdges": trace.unexplained_edges,
        },
        "rationale": [
            {"itemId": item.item_id, "verdict": item.verdict, "reason": item.reason} for item in assessment.rationale
        ],
        "scenario_adequacy": [
            {
                "scenarioId": scenario.answer.scenario_id,
                "outcome": scenario.outcome,
                "pickProblems": [problem.message for problem in scenario.pick_problems],
            }
            for scenario in assessment.scenarios
        ],
    }
