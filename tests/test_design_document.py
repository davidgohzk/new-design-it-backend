import json
from dataclasses import asdict
from pathlib import Path

import pytest

from design_it.design_document.consistency import check_consistency
from design_it.design_document.parse import parse_design_document

GOLDEN = json.loads((Path(__file__).parent / "golden" / "design_documents.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("sample", GOLDEN["samples"], ids=lambda sample: sample["name"])
def test_reads_a_document_exactly_as_the_browser_does(sample):
    document = parse_design_document(sample["markdown"], GOLDEN["problem"])
    answer = {**asdict(document), "consistency": asdict(check_consistency(document))}
    # Through JSON, so tuples compare equal to the lists in the file.
    assert json.loads(json.dumps(answer)) == sample["expected"]


def test_a_short_line_cannot_ask_for_millions_of_arrows():
    fan = "&".join(["A"] * 3000) + "-->" + "&".join(["B"] * 3000)
    final = parse_design_document(f"## Final diagram\n```mermaid\nflowchart TD\n{fan}\n```", "problem").final
    assert final.edges == ()
    assert final.parse_error == "Line 2: the diagram has more than 1000 arrows."


@pytest.mark.parametrize("ending", ["\r\n", "\r"])
def test_any_line_ending_reads_the_same(ending):
    sound = next(sample for sample in GOLDEN["samples"] if sample["name"] == "sound design")["markdown"]
    expected = parse_design_document(sound, GOLDEN["problem"])
    assert expected.requirements and expected.decisions and expected.final.nodes
    assert parse_design_document(sound.replace("\n", ending), GOLDEN["problem"]) == expected
