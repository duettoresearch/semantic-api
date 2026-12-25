"""Rules for one measure value and for the state of a ratio."""

import math
from typing import Any

from linter.inputs import Node

STATES = {"present", "not_captured", "not_applicable", "unavailable"}


def state_fault(value: Any) -> str | None:
    """Say why a MetricValue is not a legal state and value pair, or None."""
    if not isinstance(value, dict) or "state" not in value or "value" not in value:
        return "state or value is missing"
    state, number = value["state"], value["value"]
    if not isinstance(state, str) or state not in STATES:
        return f"unknown state {state!r}"
    if state != "present":
        return None if number is None else f"{state} with the value {number!r}"
    if isinstance(number, bool) or not isinstance(number, int | float):
        return f"present with the value {number!r}"
    try:
        finite = math.isfinite(number)
    except OverflowError:
        finite = False
    return None if finite else "present with a value that is not a finite number"


def ratio_states(top: Node, bottom: Node) -> set[str]:
    """States a ratio may have, given its two parts. `unavailable` is legal whenever the ratio has no value."""
    states = {top["state"], bottom["state"]}
    if states == {"present"}:
        return {"present"} if bottom["value"] != 0 else {"not_applicable", "unavailable"}
    if "not_captured" in states:
        return {"not_captured", "unavailable"}
    return {"unavailable"} if "unavailable" in states else {"not_applicable", "unavailable"}
