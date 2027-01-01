from dataclasses import dataclass


@dataclass(frozen=True)
class JudgeTask:
    name: str
    # Reported with every result, so a stored assessment says which prompt produced it. Change it in
    # the same edit as the prompt; tests/test_llm_judge.py fails if you forget.
    version: str
    # The one key a reply must carry, holding a list.
    section: str
    prompt: str
