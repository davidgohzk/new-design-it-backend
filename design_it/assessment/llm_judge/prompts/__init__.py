"""One file per judge. TASKS is every judge there is."""

from .link_rationale import LINK_RATIONALE
from .overall_review import OVERALL_REVIEW
from .rationale import RATIONALE
from .scenario_outcome import SCENARIO_OUTCOME
from .scenario_path import SCENARIO_PATH
from .suggestions import SUGGESTIONS

TASKS = (RATIONALE, LINK_RATIONALE, SCENARIO_OUTCOME, SCENARIO_PATH, OVERALL_REVIEW, SUGGESTIONS)
