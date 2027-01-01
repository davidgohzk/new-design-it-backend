import json
from dataclasses import dataclass

from design_it.core.errors import ApiError
from design_it.llm.client import LLM
from design_it.llm.completion import complete, parse_json_object

from .task import JudgeTask

MAX_ATTEMPTS = 3
# Includes the model's thinking, which is most of it: 17 items took about 8,200 tokens. Much higher and a
# reply could outlast the read timeout in llm/client.py.
MAX_TOKENS = 24_000


@dataclass(frozen=True)
class JudgeAnswer:
    # Unchecked.
    answers: list
    model: str


def _read_section(content: str, section: str) -> list:
    value = parse_json_object(content).get(section)
    if not isinstance(value, list):
        raise ValueError(f"{section} is not a list.")
    return value


async def ask_judge(llm: LLM, task: JudgeTask, evidence: dict) -> JudgeAnswer:
    """Only an unreadable reply is asked for again; an error from the AI service is raised straight away."""
    messages = [
        {"role": "system", "content": task.prompt},
        {"role": "user", "content": json.dumps(evidence, ensure_ascii=False, separators=(",", ":"))},
    ]
    for _attempt in range(MAX_ATTEMPTS):
        # At temperature 0, repeated runs differ only where the model is unsure.
        completion = await complete(llm, messages, temperature=0, max_tokens=MAX_TOKENS)
        try:
            return JudgeAnswer(_read_section(completion.text, task.section), completion.model)
        except ValueError:
            continue
    raise ApiError(502, "judge_failed", f"The {task.name} check got no readable answer from the AI. Please retry.")
