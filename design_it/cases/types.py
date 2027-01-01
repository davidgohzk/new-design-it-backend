"""What a case is. Only the title, client, summary, problem and scenario situations are shown to the
engineer; everything else is for the assessment (see serializers.py).
"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Text = Field(min_length=1)

# C4-style box types for the diagrams.
NodeType = Literal["person", "system", "container", "datastore", "external"]


class _CaseModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class KeyPoint(_CaseModel):
    """Something a good design must take from the problem, found where the problem says it."""

    id: str = Text
    label: str = Text
    # Exact text from the problem. Quoting any one of these picks up the point, so each must be enough
    # on its own, and every sentence that makes the point should be here.
    passages: tuple[str, ...] = Field(min_length=1)


class ExpectedDecision(_CaseModel):
    id: str = Text
    question: str = Text
    good_answer_notes: str = Text


class Scenario(_CaseModel):
    id: str = Text
    given: str = Text
    when: str = Text
    then: str = Text
    expected_decision_ids: tuple[str, ...] = Field(min_length=1)
    expected_node_types: tuple[NodeType, ...]


class RubricAnchor(_CaseModel):
    """A worked example that shows the rationale judge what a verdict means for this case."""

    item: Literal["requirement", "decision", "sketch"]
    verdict: Literal["sound", "weak", "unsound"]
    example: str = Text
    why: str = Text


class Case(_CaseModel):
    id: str = Text
    title: str = Text
    client_name: str = Text
    client_role: str = Text
    summary: str = Text
    problem: str = Text
    key_points: tuple[KeyPoint, ...] = Field(min_length=1)
    expected_decisions: tuple[ExpectedDecision, ...] = Field(min_length=1)
    scenarios: tuple[Scenario, ...] = Field(min_length=1)
    rubric_anchors: tuple[RubricAnchor, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check_references(self) -> Self:
        for name in ("key_points", "expected_decisions", "scenarios"):
            ids = [item.id for item in getattr(self, name)]
            if len(ids) != len(set(ids)):
                raise ValueError(f"{name} has a repeated id.")
        for point in self.key_points:
            for passage in point.passages:
                if not passage.strip() or self.problem.count(passage) != 1:
                    raise ValueError(f"{point.id}: the problem does not contain this exactly once: {passage!r}.")
        known = {decision.id for decision in self.expected_decisions}
        for scenario in self.scenarios:
            if unknown := set(scenario.expected_decision_ids) - known:
                raise ValueError(f"{scenario.id}: unknown expected decisions {sorted(unknown)}.")
        return self
