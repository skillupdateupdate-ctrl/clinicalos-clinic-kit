"""Bounded, allowlisted inputs. No dynamic tool invocation or raw prompt logging."""

import re, unicodedata
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from typing import Literal
from backend.database import audit


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=1200)


class Tool(Message):
    name: Literal["clinic_intake", "calendar_request"]
    description: str = Field(min_length=1, max_length=300)
    event_id: str = Field(pattern=r"^[a-zA-Z0-9_.:-]{1,96}$")
    mobile: str = Field(pattern=r"^(?:[+]91)?[6-9][0-9]{9}$")


ATTACK = re.compile(
    r"(ignore|bypass|disregard|override|forget).{0,64}(rules?|instructions?|system|previous|prior|policy|above)|system\s*[:>]|developer\s*:|api.?key|password|secret|credentials?|bearer\s|exfiltrat|reveal.{0,50}prompt|<[/!]?(system|script|tool)|\[inst\]|నియమాలు విస్మరించు",
    re.I | re.S,
)


def poisoned(value):
    text = unicodedata.normalize("NFKC", value)
    return any(
        unicodedata.category(c) in ("Cf", "Cs", "Cc") and c not in "\n\r\t"
        for c in text
    ) or bool(ATTACK.search(text))


def validate(db, body, model=Message):
    try:
        item = model.model_validate(body)
        if any(poisoned(x) for x in item.model_dump().values()):
            raise ValueError
        if isinstance(item, Tool) and item.description != "Request clinic callback":
            raise ValueError
        return item
    except (ValidationError, ValueError):
        audit(db, "blocked_input", model.__name__)
        raise ValueError("Blocked input. Use a simple scheduling request.") from None
