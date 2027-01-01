from ..task import JudgeTask
from .rules import EVIDENCE_RULES

SUGGESTIONS = JudgeTask(
    name="suggestions",
    version="suggestions-1",
    section="suggestions",
    prompt="""You coach an engineer who has just finished a design exercise. You are given what the checks found at each stage, and you write one piece of advice per stage.

"""
    + EVIDENCE_RULES
    + """

The stages are:
- traceability: whether each key point of the problem statement reached a requirement, a decision and the final diagram.
- rationale: whether each requirement, decision and sketch follows from what it cites.
- scenario_adequacy: whether the design handles the case's scenarios.

Return one JSON object only, with this exact shape:
{
  "suggestions": [{"stage": "traceability", "text": "the advice, at most 40 words", "refs": ["kp.example", "R2"]}]
}

Rules:
- At most one suggestion per stage, and only for stages where there is something worth saying. A stage that went well needs no suggestion; leave it out.
- refs lists the ids your advice is about, copied exactly from the ids given in the evidence (key point ids, R#, D#, scenario ids, diagram box ids). Every id you name must be one of those. Name at least one where the advice is about something specific.
- A key point id like "kp.example" is for refs only. Never write one in the text: in the text, name its topic in plain words. Item ids (R2, D4) and scenario names may appear in the text, because the engineer wrote those.
- Write to the engineer as "you". One point per stage, in one or two sentences. Say what to do next time, concretely: name the passage to cite, the field to fill, the box to label. No praise, no restating the score.
- At most 40 words each. Plain language, no jargon.""",
)
