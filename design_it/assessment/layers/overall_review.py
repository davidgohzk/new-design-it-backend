"""A critique of the whole design against ISO/IEC 25010:2023. Feedback only, never a score."""

from dataclasses import dataclass
from typing import Literal

from ..llm_judge.quotes import QuoteChecker
from ..llm_judge.reading import by_id, dicts, shortened
from ..submission import Submission

# Each characteristic's id, name and what the standard says it covers.
CHARACTERISTICS = (
    ("functional-suitability", "Functional suitability", "Whether the design does what is needed: completeness, correctness and appropriateness of its functions."),
    ("performance-efficiency", "Performance efficiency", "How it behaves under load: time behaviour, use of resources and capacity."),
    ("compatibility", "Compatibility", "How it works alongside other things: coexistence and interoperability with the systems around it."),
    ("interaction-capability", "Interaction capability", "How people use it: recognisability, learnability, operability, error protection, engagement, assistance and inclusivity."),
    ("reliability", "Reliability", "Whether it keeps working: faultlessness, availability, fault tolerance and recoverability."),
    ("security", "Security", "Whether it protects what it holds: confidentiality, integrity, non-repudiation, accountability, authenticity and resistance."),
    ("maintainability", "Maintainability", "Whether it can be changed safely: modularity, reusability, analysability, modifiability and testability."),
    ("flexibility", "Flexibility", "Whether it can move and grow: adaptability, scalability, installability and replaceability."),
    ("safety", "Safety", "Whether it avoids harm: operational constraint, risk identification, fail-safe behaviour, hazard warning and safe integration."),
)


@dataclass(frozen=True)
class ReviewPoint:
    point: str
    refs: tuple[str, ...]
    # None when the judge gave no quote, or one that is not in the design. The point is kept either way.
    quote: str | None


@dataclass(frozen=True)
class CharacteristicReview:
    id: str
    label: str
    verdict: Literal["strong", "adequate", "weak", "not_addressed"]
    summary: str
    strengths: tuple[ReviewPoint, ...]
    weaknesses: tuple[ReviewPoint, ...]
    improvements: tuple[ReviewPoint, ...]


def review_evidence(submission: Submission, findings: dict) -> dict:
    return {
        "characteristics": [{"id": each, "label": label, "covers": covers} for each, label, covers in CHARACTERISTICS],
        # The final diagram is a section of the document.
        "submittedWork": {"doc": submission.markdown},
        "findings": findings,
        "ids": sorted(submission.known_ids),
    }


def _points(value: object, submission: Submission, quotes: QuoteChecker) -> tuple[ReviewPoint, ...]:
    points = []
    for item in dicts(value):
        text = item.get("point")
        if len(points) == 2 or not isinstance(text, str) or not text.strip():
            continue
        refs = item.get("refs") if isinstance(item.get("refs"), list) else []
        known = tuple(each for each in refs if isinstance(each, str) and each in submission.known_ids)
        points.append(ReviewPoint(text[:400], known, quotes.check(submission.markdown, item.get("quote"))))
    return tuple(points)


def read_review(submission: Submission, answers: list, quotes: QuoteChecker) -> tuple[CharacteristicReview, ...]:
    judged = by_id(answers, "id")
    reviews = []
    for each, label, _covers in CHARACTERISTICS:
        answer = judged.get(each, {})
        verdict, summary = answer.get("verdict"), answer.get("summary")
        reviews.append(
            CharacteristicReview(
                id=each,
                label=label,
                verdict=verdict if verdict in ("strong", "adequate", "weak") else "not_addressed",
                summary=shortened(summary, 300)
                if isinstance(summary, str) and summary.strip()
                else "Not judged in this review.",
                strengths=_points(answer.get("strengths"), submission, quotes),
                weaknesses=_points(answer.get("weaknesses"), submission, quotes),
                improvements=_points(answer.get("improvements"), submission, quotes),
            )
        )
    return tuple(reviews)
