"""Small readers for a judge's answers, which may hold anything JSON can."""

import re

from design_it.design_document.text import WS

NO_JUDGMENT = "No verified judgment available."


def dicts(value: object) -> list[dict]:
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def by_id(answers: object, key: str) -> dict[str, dict]:
    """The first answer given for each id."""
    found: dict[str, dict] = {}
    for answer in dicts(answers):
        if isinstance(answer.get(key), str):
            found.setdefault(answer[key], answer)
    return found


def first_words(value: object, count: int) -> str | None:
    return " ".join(re.split(f"{WS}+", value)[:count]) if isinstance(value, str) else None


def shortened(value: object, length: int, default: str = NO_JUDGMENT) -> str:
    return value[:length] if isinstance(value, str) else default
