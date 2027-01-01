import json
from pathlib import Path

from design_it.core.errors import ApiError

from .types import Case


def load_cases(root: Path) -> dict[str, Case]:
    """Every case folder under `root`, by id. The folder name is the id, with underscores for hyphens."""
    cases = {}
    for path in sorted(root.glob("*/case.json")):
        folder = path.parent
        try:
            content = json.loads(path.read_text(encoding="utf-8"))
            problem = (folder / "problem.md").read_text(encoding="utf-8")
            case = Case(id=folder.name.replace("_", "-"), problem=problem, **content)
        except (OSError, TypeError, ValueError) as error:
            raise ValueError(f"Case {folder.name} is broken: {error}") from error
        cases[case.id] = case
    return cases


CASES = load_cases(Path(__file__).parent)


def get_case(case_id: str) -> Case:
    if case_id not in CASES:
        raise ApiError(404, "unknown_case", "There is no case with that id.")
    return CASES[case_id]
