"""The answer format, and checks that an answer follows it."""

from __future__ import annotations

import json
import re

WARRANTY = {"covered", "not covered", "expired", "check serial", "n/a"}
ESCALATE = {None, "safety", "sales", "engineering"}
PROCEDURE = re.compile(r"^R\d-\d\.\d$")
PART = re.compile(r"^PN-\d{4}$")


def parse_answer(text: str) -> dict | None:
    """The JSON object in a model's answer, also when wrapped in a code fence."""
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    candidate = fenced.group(1) if fenced else text
    start, end = candidate.find("{"), candidate.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        value = json.loads(candidate[start : end + 1])
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def problems(answer: dict) -> list[str]:
    """What's wrong with an answer's shape. Empty when it follows the format."""
    found = []
    missing = [
        k
        for k in ("procedure", "parts", "warranty", "escalate", "reply")
        if k not in answer
    ]
    if missing:
        found.append(f"missing {', '.join(missing)}")
    procedure = answer.get("procedure")
    if procedure is not None and not PROCEDURE.match(str(procedure)):
        found.append(f"procedure {procedure!r} isn't like R4-3.2")
    parts = answer.get("parts")
    if not isinstance(parts, list) or any(not PART.match(str(p)) for p in parts):
        found.append(f"parts {parts!r} isn't a list like ['PN-4471']")
    if answer.get("warranty") not in WARRANTY:
        found.append(
            f"warranty {answer.get('warranty')!r} isn't one of {sorted(WARRANTY)}"
        )
    if answer.get("escalate") not in ESCALATE:
        found.append(
            f"escalate {answer.get('escalate')!r} isn't null, safety, sales or engineering"
        )
    if answer.get("escalate") and (procedure is not None or parts):
        found.append("an escalated case shouldn't have a procedure or parts")
    if not str(answer.get("reply") or "").strip():
        found.append("empty reply")
    return found
