"""Runs every check on one submission and reports progress along the way."""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cached_property
from typing import Literal

from design_it.core.errors import ApiError
from design_it.llm.client import LLM

from .assemble import Assessment, JudgeReplies, assemble, findings
from .layers.links import find_links, link_evidence
from .layers.overall_review import review_evidence
from .layers.rationale import RUNS, rationale_evidence, rationale_questions
from .layers.scenario_adequacy import scenario_evidence
from .layers.suggestions import suggestion_evidence
from .llm_judge.prompts import (
    LINK_RATIONALE,
    OVERALL_REVIEW,
    RATIONALE,
    SCENARIO_OUTCOME,
    SCENARIO_PATH,
    SUGGESTIONS,
)
from .llm_judge.request import ask_judge
from .llm_judge.task import JudgeTask
from .submission import Submission

logger = logging.getLogger("design_it.assessment")

# Measured on SoCLaaS: 1 at a time took 84 s, 2 took 61 s and 3 took 57 s.
CALLS_AT_ONCE = 2

Status = Literal["running", "done", "skipped", "failed"]
Report = Callable[[str, Status], None]


@dataclass(frozen=True)
class CompletedAssessment:
    submission: Submission
    replies: JudgeReplies
    assessed_at: datetime
    # Every model that answered, and the prompt version of every judge that did, by judge name.
    models: tuple[str, ...]
    prompt_versions: dict[str, str]
    # Judges that were asked and gave no usable answer.
    failed_checks: tuple[str, ...]

    @cached_property
    def assessment(self) -> Assessment:
        return assemble(self.submission, self.replies)


@dataclass
class _Judges:
    llm: LLM
    report: Report
    limit: asyncio.Semaphore = field(default_factory=lambda: asyncio.Semaphore(CALLS_AT_ONCE))
    models: set[str] = field(default_factory=set)
    answered: dict[str, str] = field(default_factory=dict)
    failures: dict[str, ApiError] = field(default_factory=dict)
    running: set[str] = field(default_factory=set)

    async def _ask(self, task: JudgeTask, evidence: dict) -> list:
        async with self.limit:
            if task.name not in self.running:
                self.running.add(task.name)
                self.report(task.name, "running")
            answer = await ask_judge(self.llm, task, evidence)
        self.models.add(answer.model)
        return answer.answers

    async def ask(self, task: JudgeTask, evidence: dict | None, runs: int = 1) -> list[list] | None:
        """One list of answers per run, or None when there was nothing to ask or a run failed."""
        if evidence is None:
            self.report(task.name, "skipped")
            return None
        results = await asyncio.gather(*(self._ask(task, evidence) for _ in range(runs)), return_exceptions=True)
        for result in results:
            if isinstance(result, ApiError):
                logger.warning("The %s judge failed: %s", task.name, result.code)
                self.failures[task.name] = result
                self.report(task.name, "failed")
                return None
            if isinstance(result, BaseException):
                raise result
        self.answered[task.name] = task.version
        self.report(task.name, "done")
        return results


def _only(results: list[list] | None) -> list | None:
    return results[0] if results else None


async def run_assessment(submission: Submission, llm: LLM, report: Report) -> CompletedAssessment:
    """One judge failing leaves the rest standing. If every judge of the design fails, that error is raised."""
    judges = _Judges(llm, report)
    document = submission.document
    questions, links, scenarios = rationale_questions(document), find_links(document), scenario_evidence(submission)
    report("traceability", "done")

    to_judge = scenarios if scenarios["scenarios"] else None
    rationale, link_rationale, path, outcome = await asyncio.gather(
        judges.ask(RATIONALE, rationale_evidence(submission.case, questions) if questions.send else None, RUNS),
        judges.ask(LINK_RATIONALE, link_evidence(links) if links else None),
        judges.ask(SCENARIO_PATH, to_judge),
        judges.ask(SCENARIO_OUTCOME, to_judge),
    )
    if judges.failures and not judges.answered:
        raise next(iter(judges.failures.values()))

    # A judge with nothing to ask has answered, with nothing. None would mean it failed.
    replies = JudgeReplies(
        rationale_runs=rationale or [],
        link_rationale=_only(link_rationale) if links else [],
        scenario_path=_only(path) if to_judge else [],
        scenario_outcome=_only(outcome) if to_judge else [],
    )
    measured = findings(assemble(submission, replies))
    written = bool(document.requirements or document.decisions)
    review, suggestions = await asyncio.gather(
        judges.ask(OVERALL_REVIEW, review_evidence(submission, measured) if written else None),
        judges.ask(SUGGESTIONS, suggestion_evidence(submission, measured)),
    )
    replies.overall_review, replies.suggestions = _only(review), _only(suggestions)
    return CompletedAssessment(
        submission=submission,
        replies=replies,
        assessed_at=datetime.now(UTC),
        models=tuple(sorted(judges.models)),
        prompt_versions=judges.answered,
        failed_checks=tuple(judges.failures),
    )
