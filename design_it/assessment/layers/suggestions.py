"""One piece of advice per layer. Teaching only: never a measure."""

import re
from dataclasses import dataclass

from design_it.design_document.text import WS, trim

from ..llm_judge.quotes import QuoteChecker
from ..llm_judge.reading import dicts, first_words
from ..submission import Submission

LAYERS = ("traceability", "rationale", "scenario_adequacy")
# A quoted span of more than three words claims to be someone's words; a shorter one is a turn of phrase.
_QUOTED = re.compile("[\"“']([^\"”']{12,})[\"”']")


@dataclass(frozen=True)
class Suggestion:
    layer: str
    text: str
    refs: tuple[str, ...]


def suggestion_evidence(submission: Submission, findings: dict) -> dict:
    return {"findings": findings, "ids": sorted(submission.known_ids)}


def _quoted_spans(text: str) -> list[str]:
    return [span for span in _QUOTED.findall(text) if len(re.split(f"{WS}+", trim(span))) > 3]


def read_suggestions(submission: Submission, answers: list, quotes: QuoteChecker) -> tuple[Suggestion, ...]:
    """Drops advice that names an id nobody has, or quotes words nobody wrote."""
    work = f"{submission.markdown} {submission.case.problem}"
    kept: dict[str, Suggestion] = {}
    for answer in dicts(answers):
        layer, text = answer.get("stage"), answer.get("text")
        if not isinstance(text, str) or layer not in LAYERS or layer in kept:
            continue
        given = answer.get("refs") if isinstance(answer.get("refs"), list) else []
        refs = tuple(each for each in given if isinstance(each, str))
        if set(refs) - submission.known_ids:
            continue
        text = first_words(trim(text), 40)
        for point in submission.case.key_points:
            # Key point ids are ours, not the engineer's, so one left in the text becomes its name.
            name = point.label.lower().replace("\\", r"\\")
            text = re.sub(rf"[\"'‘“]?{re.escape(point.id)}[\"'’”]?", name, text)
        if text and all(quotes.check(work, span) for span in _quoted_spans(text)):
            kept[layer] = Suggestion(layer, text, refs)
    return tuple(kept[layer] for layer in LAYERS if layer in kept)
