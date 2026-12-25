"""Rules for one measure value and for the state of a ratio."""

import math
from collections.abc import Iterator
from typing import Any

from jsonschema import Draft202012Validator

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


def definition_faults(definition: Node) -> Iterator[str]:
    """Say where the contract's own MetricValue differs from section 6 of docs/profile.md.

    Why: a client trusts this definition, and a weak one allows values that `state_fault` calls illegal.
    What: tries every state with every sort of value, and compares the answer with `state_fault`.
    Test: test_weak_metric_value_definition, test_definition_that_forbids_a_legal_value
    """
    listed: list[Any] = []  # constants in the definition, which could be let in by name
    for part in (definition, *definition.get("oneOf", [])):
        for rule in part.get("properties", {}).values():
            listed += [*rule.get("enum", []), *([rule["const"]] if "const" in rule else [])]
    numbers = [x for x in listed if isinstance(x, int | float) and not isinstance(x, bool)]
    unlisted = max([0, *numbers]) + 0.5
    states = [*sorted(STATES), "no such state", None, 1, *listed]
    values = [None, 0, 1, -1, unlisted, "1", "", True, [], {}, *listed]
    tries: list[Any] = [{"state": s, "value": v} for s in states for v in values]
    tries += [{"state": s} for s in states] + [{"value": v} for v in values] + [{}, None, 1, "present", []]
    validator = Draft202012Validator(definition)
    wrong = [(x, legal) for x in tries if validator.is_valid(x) != (legal := state_fault(x) is None)]
    for legal, verb in ((False, "allows"), (True, "refuses")):
        found = [x for x, was_legal in wrong if was_legal == legal]
        if found:
            yield f"the definition {verb} {found[0]!r}, against section 6 of docs/profile.md"


def ratio_states(top: Node, bottom: Node) -> set[str]:
    """States a ratio may have, given its two parts. `unavailable` is legal whenever the ratio has no value."""
    states = {top["state"], bottom["state"]}
    if states == {"present"}:
        return {"present"} if bottom["value"] != 0 else {"not_applicable", "unavailable"}
    if "not_captured" in states:
        return {"not_captured", "unavailable"}
    return {"unavailable"} if "unavailable" in states else {"not_applicable", "unavailable"}
