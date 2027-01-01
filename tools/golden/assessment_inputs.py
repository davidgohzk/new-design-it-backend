"""Makes the inputs for assessment.capture.test.ts: designs, scenario answers, and AI replies that are
right, wrong, malformed or dishonest in random ways. The same seed always makes the same file.

    python tools/golden/assessment_inputs.py <out.json> [count] [seed]
"""

import json
import random
import sys
from pathlib import Path

GOLDEN = Path(__file__).parents[2] / "tests" / "golden" / "design_documents.json"
# Only the samples with enough in them to judge.
DOCUMENTS = (
    "sound design",
    "older one-line decisions",
    "citations of every kind",
    "labelled fields in odd forms",
    "code blocks that are not the sketch",
    "sketch with a broken line",
    "sketches that disagree with the final diagram",
    "two decisions with the same number",
    "broken final diagram is not compared",
    "empty document",
)
CASE = {
    "title": "Sample",
    "client_name": "Mei",
    "client_role": "Front desk",
    "summary": "Double bookings.",
    "key_points": [
        {"id": "kp.double", "label": "Double Bookings", "passages": ["The centre keeps getting double bookings"]},
        {"id": "kp.notes", "label": "Lost notes", "passages": ["Some notes never make it into the book."]},
    ],
    "expected_decisions": [
        {"id": "ed.one", "question": "Where do bookings live?", "good_answer_notes": "One shared place"},
        {"id": "ed.two", "question": "Who enters them?", "good_answer_notes": "Staff"},
    ],
    "scenarios": [
        {"id": "sc.a", "given": "a clash", "when": "both save", "then": "one is kept", "expected_decision_ids": ["ed.one", "ed.two"], "expected_node_types": ["datastore"]},
        {"id": "sc.b", "given": "a caller", "when": "she books", "then": "it is saved", "expected_decision_ids": ["ed.two"], "expected_node_types": ["person", "datastore"]},
        {"id": "sc.c", "given": "a small centre", "when": "it is set up", "then": "nobody maintains it", "expected_decision_ids": ["ed.one"], "expected_node_types": []},
    ],
    "rubric_anchors": [{"item": "decision", "verdict": "weak", "example": "Email everyone", "why": "Too broad"}],
}
QUALITIES = ["functional-suitability", "performance-efficiency", "compatibility", "interaction-capability", "reliability", "security", "maintainability", "flexibility", "safety"]
JUNK = [None, 7, True, "", "text", [], {}, [None], {"a": 1}]


class Maker:
    def __init__(self, seed: int) -> None:
        self.r = random.Random(seed)

    def often(self, usual, rare, chance=0.9):
        return usual if self.r.random() < chance else rare

    def junk(self):
        return self.r.choice(JUNK)

    def span(self, text: str) -> str:
        words = text.split(" ")
        start = self.r.randrange(len(words))
        return " ".join(words[start : start + self.r.randint(1, 8)])

    def quote(self, *sources: str):
        return self.often(self.span(self.r.choice(sources)), self.r.choice(["words nobody wrote", "", self.junk()]), 0.8)

    def sentence(self, *names: str) -> str:
        words = ["the", "design", "stores", "every", "booking", " ", "once", "and", *names]
        return " ".join(self.r.choice(words) for _ in range(self.r.choice([3, 12, 30, 70])))

    def answers(self, items: list) -> object:
        """A judge's list, with entries missing, repeated, out of order or not entries at all."""
        out = [item for item in items if self.r.random() < 0.93]
        if out and self.r.random() < 0.2:
            out.append(self.r.choice(out))
        if self.r.random() < 0.2:
            out.insert(self.r.randint(0, len(out)), self.junk())
        if self.r.random() < 0.15:
            self.r.shuffle(out)
        return out

    def quotes(self, kinds: list[str], *sources: str):
        found = [{"source": self.r.choice([*kinds, "other"]), "text": self.quote(*sources)} for _ in range(self.r.randint(0, 3))]
        return self.often(found, self.junk(), 0.95)

    def points(self, ids: list[str], markdown: str):
        make = lambda: {"point": self.often(self.sentence(), self.junk()), "refs": self.often(self.r.sample(ids, min(2, len(ids))), ["X9", 3]), "quote": self.quote(markdown)}  # noqa: E731
        return self.often([self.often(make(), self.junk()) for _ in range(self.r.randint(0, 4))], self.junk(), 0.95)

    def sample(self, name: str, document: dict, problem: str) -> dict:
        r, expected, markdown = self.r, document["expected"], document["markdown"]
        decisions = [each["id"] for each in expected["decisions"]]
        nodes = [each["id"] for each in expected["final"]["nodes"]] + [n["id"] for d in expected["decisions"] if d["sketch"] for n in d["sketch"]["nodes"]]
        requirements = [each["id"] for each in expected["requirements"]]
        ids = ["kp.double", "sc.a", *requirements, *decisions, *nodes]
        scenario_ids = [each["id"] for each in CASE["scenarios"]]
        text = markdown or "nothing"
        explanations = ["Staff save it in the shared calendar", "The calendar refuses the second booking", "", "  "]
        verdict = lambda: self.often(r.choice(["sound", "sound", "weak", "unsound"]), r.choice(["great", *JUNK]))  # noqa: E731
        steady = {item: r.choice(["sound", "weak", "unsound"]) for item in [*requirements, *decisions, *(f"{d}-sketch" for d in decisions)]}
        picked = [
            {
                "scenario_id": each,
                "decision_ids": r.sample(decisions, min(len(decisions), r.randint(0, 2))) + self.often([], ["D99"]),
                "node_ids": r.sample(nodes, min(len(nodes), r.randint(0, 3))) + self.often([], ["Ghost"]),
                "explanation": r.choice(explanations[:2] * 4 + explanations),
                "not_handled": r.random() < 0.1,
            }
            for each in scenario_ids
            if r.random() < 0.93
        ]
        links = [f"problem>{each}" for each in requirements] + [f"{b}>{d['id']}" for d in expected["decisions"] for b in d["because"]] + [f"{d}>{d}-sketch" for d in decisions] + [f"{d}-sketch>{n}" for d in decisions for n in nodes]
        said = [each["explanation"] or "x" for each in picked] or ["x"]
        return {
            "document": name,
            "answers": picked,
            "replies": {
                "rationale_runs": [
                    self.answers([{"itemId": item, "verdict": self.often(usual, verdict(), 0.92), "reason": self.often(self.sentence(), self.junk()), "quotes": self.quotes(["doc", "problem"], text, problem)} for item, usual in steady.items()])
                    for _ in range(r.choice([3, 3, 3, 2]))
                ],
                "link_rationale": self.answers([{"id": each, "verdict": verdict(), "reason": self.often(self.sentence(), self.junk()), "quote": self.quote(text, problem)} for each in links]),
                "scenario_path": self.answers([{"scenarioId": each, "decision": verdict(), "diagram": verdict(), "justification": verdict(), "reasons": self.often({key: self.often(self.sentence(), self.junk()) for key in ("decision", "diagram", "justification")}, self.junk()), "quotes": self.quotes(["doc", "answer"], text, *said)} for each in scenario_ids]),
                "scenario_outcome": self.answers([{"scenarioId": each, "verdict": self.often(r.choice(["handled", "partly", "not_handled"]), self.junk()), "reason": self.often(self.sentence(), self.junk()), "quotes": self.quotes(["doc", "answer"], text, *said)} for each in scenario_ids]),
                "overall_review": self.answers([{"id": each, "verdict": self.often(r.choice(["strong", "adequate", "weak", "not_addressed"]), self.junk()), "summary": self.often(self.sentence(), self.junk()), **{kind: self.points(ids, text) for kind in ("strengths", "weaknesses", "improvements")}} for each in QUALITIES]),
                "suggestions": self.answers([{"stage": self.often(stage, "other"), "text": self.often(self.sentence("kp.double", '"kp.notes"', f'"{self.span(text)}"', '"these five words are invented"', "D1"), self.junk()), "refs": self.often(r.sample(ids, min(2, len(ids))), r.choice([["X9"], [4], None]))} for stage in ("rationale", "traceability", "scenario_adequacy")]),
            },
        }


def main() -> None:
    out = sys.argv[1]
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 20
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    documents = {each["name"]: each for each in golden["samples"]}
    maker = Maker(seed)
    samples = [maker.sample(name, documents[name], golden["problem"]) for name in (DOCUMENTS[i % len(DOCUMENTS)] for i in range(count))]
    Path(out).write_text(json.dumps({"case": CASE, "samples": samples}, ensure_ascii=False), encoding="utf-8")


main()
