"""Asks the real judges about one example design and saves their replies beside it. About 8 AI calls.

    python tools/record_example.py community-room complete

Run it after changing the example, its case, or a judge's prompt. Read the printed verdicts before you
keep the file: an example should not teach from a mistake the judge made.
"""

import asyncio
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from design_it.assessment.examples import example_submission, examples_folder, fingerprint
from design_it.assessment.pipeline import run_assessment
from design_it.cases.registry import get_case
from design_it.llm.client import get_llm


def main() -> None:
    case, name = get_case(sys.argv[1]), sys.argv[2]
    folder = examples_folder(case)
    submission = example_submission(case, folder, name)
    completed = asyncio.run(run_assessment(submission, get_llm(), lambda check, status: print(check, status, flush=True)))
    if completed.failed_checks:
        sys.exit(f"Not saved: no answer from {', '.join(completed.failed_checks)}. Run it again.")
    recorded = {
        "recorded_from": fingerprint(submission),
        "assessed_at": completed.assessed_at.isoformat(timespec="seconds"),
        "models": completed.models,
        "prompt_versions": completed.prompt_versions,
        "replies": asdict(completed.replies),
    }
    path = folder / f"{name}.recorded.json"
    path.write_text(json.dumps(recorded, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    result = completed.assessment
    for point in result.traceability.key_points:
        print("TRACE", point.state, "|", point.label)
    trace = result.traceability
    print("GAPS", trace.uncited_requirements, trace.unsupported_decisions, trace.unjustified_nodes, trace.unexplained_edges)
    for item in result.rationale:
        print("RATIONALE", item.item_id, item.verdict, "|", item.reason)
    for link in result.links or ():
        print("LINK", link.id, link.verdict, "|", link.reason)
    for scenario in result.scenarios:
        print("SCENARIO", scenario.answer.scenario_id, scenario.outcome, "|", [problem.message for problem in scenario.pick_problems])
        if scenario.path:
            for part in ("decision", "diagram", "justification"):
                print("   ", part, getattr(scenario.path, part).verdict, "|", getattr(scenario.path, part).reason)
    for review in result.overall_review or ():
        print("REVIEW", review.label, review.verdict, "|", review.summary)
    for suggestion in result.suggestions:
        print("ADVICE", suggestion.layer, "|", suggestion.text)
    print("saved", path)


main()
