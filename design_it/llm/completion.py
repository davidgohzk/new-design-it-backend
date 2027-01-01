import json
import re
from dataclasses import dataclass

import openai

from design_it.core.errors import ApiError

from .client import LLM
from .errors import upstream_error
from .slots import upstream_slot


@dataclass(frozen=True)
class Completion:
    text: str
    # The model that answered. It can differ from the one asked for: "default" is a moving name.
    model: str


async def complete(llm: LLM, messages: list[dict], **params) -> Completion:
    async with upstream_slot():
        try:
            completion = await llm.client.chat.completions.create(model=llm.model, messages=messages, **params)
        except openai.APIError as exc:
            raise upstream_error(exc) from None

    if completion.choices and completion.choices[0].finish_reason == "length":
        raise ApiError(502, "reply_cut_off", "The AI ran out of room before it finished answering.")
    content = completion.choices[0].message.content if completion.choices else None
    if not content:
        raise ApiError(502, "empty_completion", "The AI returned an empty response. Please retry.")
    return Completion(content, completion.model)


def parse_json_object(content: str) -> dict:
    """The JSON object in a completion, allowing a ```json fence around it."""
    text = content.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
    value = json.loads(fenced.group(1) if fenced else text)
    if not isinstance(value, dict):
        raise ValueError("The completion is not a JSON object.")
    return value
