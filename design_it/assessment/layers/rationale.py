"""L3: does each requirement, decision and sketch follow from what it cites?"""

import re
from dataclasses import dataclass
from typing import Literal

from design_it.cases.types import Case
from design_it.design_document.consistency import usable_sketches
from design_it.design_document.text import trim
from design_it.design_document.types import DesignDocument

from ..llm_judge.quotes import QuoteChecker
from ..llm_judge.reading import dicts, first_words
from ..llm_judge.vote import unanimous
from ..submission import Submission
from .links import Verdict

# Every item is judged this many times, and a verdict needs every run to agree.
RUNS = 3

Kind = Literal["requirement", "decision", "sketch"]
_NO_ANSWER = "The judge gave no answer."
_NO_AGREEMENT = "The judge's runs didn't agree, or didn't back their verdict with a quote."


@dataclass(frozen=True)
class RationaleItem:
    item_id: str
    kind: Kind
    verdict: Verdict | Literal["not_judged"]
    reason: str | None
    quotes: tuple[str, ...] = ()
    runs: tuple[Verdict, ...] = ()


@dataclass(frozen=True)
class RationaleQuestions:
    """The items worth judging, as the judge sees them, and the ones with nothing to judge yet."""

    send: list[dict]
    skipped: list[RationaleItem]


@dataclass(frozen=True)
class _Answer:
    verdict: Verdict
    reason: str | None
    quotes: tuple[str, ...]


def own_words(markdown: str) -> str:
    """What the engineer wrote, with each citation cut down to its label."""
    text = re.sub(r'\[([^\]]+)\]\((?:[^()"]|"(?:[^"\\]|\\[^\n\r\u2028\u2029])*")*\)', r"\1", markdown)
    return trim(re.sub(r"\*\*|__|`", "", text))


def rationale_questions(document: DesignDocument) -> RationaleQuestions:
    send: list[dict] = []
    skipped: list[RationaleItem] = []

    def skip(item_id: str, kind: Kind, why: str) -> None:
        skipped.append(RationaleItem(item_id, kind, "not_judged", f"Not judged: {why}"))

    wording = {requirement.id: own_words(requirement.text) for requirement in document.requirements}
    sketched = {decision.id for decision in usable_sketches(document.decisions)}
    for requirement in document.requirements:
        if not trim(requirement.text):
            continue
        cites = [{"source": "problem", "quote": each.excerpt} for each in requirement.citations if each.valid]
        if cites:
            text = own_words(requirement.text)
            send.append({"itemId": requirement.id, "kind": "requirement", "text": text, "cites": cites})
        else:
            skip(requirement.id, "requirement", "it has no citation that verifies.")
    for decision in document.decisions:
        if not decision.because:
            skip(decision.id, "decision", "it has no Because:.")
        elif not decision.instead_of:
            skip(decision.id, "decision", "it has no Instead of:.")
        else:
            send.append(
                {
                    "itemId": decision.id,
                    "kind": "decision",
                    "text": decision.title,
                    "because": [{"id": each, "text": wording.get(each, "(missing)")} for each in decision.because],
                    "insteadOf": decision.instead_of,
                    "tradeOff": decision.trade_off,
                }
            )
        sketch_id = f"{decision.id}-sketch"
        if decision.id in sketched:
            send.append(
                {"itemId": sketch_id, "kind": "sketch", "text": decision.title, "sketch": decision.sketch_code}
            )
        else:
            skip(sketch_id, "sketch", "there is no sketch to check.")
    return RationaleQuestions(send, skipped)


def rationale_evidence(case: Case, questions: RationaleQuestions) -> dict:
    return {"rubricAnchors": [anchor.model_dump() for anchor in case.rubric_anchors], "items": questions.send}


def _read_run(
    answers: list, sent: set[str], submission: Submission, quotes: QuoteChecker
) -> dict[str, _Answer]:
    """One run's answers. A verdict without a genuine quote is only "uncertain"."""
    read: dict[str, _Answer] = {}
    for answer in dicts(answers):
        item_id, verdict = answer.get("itemId"), answer.get("verdict")
        if not isinstance(item_id, str) or item_id not in sent or item_id in read:
            continue
        if verdict not in ("sound", "weak", "unsound"):
            continue
        found = []
        for quote in dicts(answer.get("quotes")):
            source = submission.case.problem if quote.get("source") == "problem" else submission.markdown
            if kept := quotes.check(source, quote.get("text")):
                found.append(kept)
        reason = first_words(answer.get("reason"), 25)
        read[item_id] = _Answer(verdict if found else "uncertain", reason, tuple(found))
    return read


def _document_order(item: RationaleItem) -> tuple:
    """Requirements, then each decision followed by its sketch."""
    match = re.fullmatch(r"([RD])([0-9]+)(-sketch)?", item.item_id)
    return ("RD".index(match[1]), int(match[2]), bool(match[3]))


def read_rationale(
    questions: RationaleQuestions, runs: list[list], submission: Submission, quotes: QuoteChecker
) -> tuple[RationaleItem, ...]:
    sent = {item["itemId"] for item in questions.send}
    read = [_read_run(answers, sent, submission, quotes) for answers in runs]
    items = list(questions.skipped)
    for question in questions.send:
        item_id = question["itemId"]
        answers = [run.get(item_id) for run in read]
        verdicts = tuple(answer.verdict if answer else "uncertain" for answer in answers)
        agreed = unanimous(verdicts) or "uncertain"
        agreeing = [answer for answer in answers if answer and answer.verdict == agreed]
        reason = agreeing[0].reason if agreed != "uncertain" else _NO_AGREEMENT if runs else _NO_ANSWER
        kept = tuple(dict.fromkeys(quote for answer in agreeing for quote in answer.quotes))
        items.append(RationaleItem(item_id, question["kind"], agreed, reason, kept, verdicts))
    return tuple(sorted(items, key=_document_order))
