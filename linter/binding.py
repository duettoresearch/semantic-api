"""A2: the two forms of `x-action`, which binds an operation to an action of the catalog."""

import re
from collections.abc import Iterator
from typing import Any

from linter.inputs import escape

BINDING_KEYS = {"id", "target", "inputs", "idempotencyKey", "ifMatch", "monitor"}
PLACES = ("path", "query", "body")


def binding_refusals(node: Any, at: str, outbound: bool) -> Iterator[str]:
    """Every part of one `x-action` that is not in an accepted form."""
    if outbound:
        yield f"{at}: x-action is refused below a webhook or a callback; the rules for actions do not cover them"
    elif not isinstance(node, dict):
        yield f"{at}: x-action {node!r} is refused; expected an object"
    elif "protocol" in node:
        if node != {"protocol": "options"}:
            yield f"{at}: x-action {node!r} is refused; the protocol form is {{protocol: options}} and nothing else"
    else:
        yield from _action_form(node, at)


def _action_form(node: dict[str, Any], at: str) -> Iterator[str]:
    for key in sorted(node.keys() - BINDING_KEYS):
        yield f"{at}/{escape(key)}: keyword {key!r} is refused; it is not on the accept-list of x-action"
    if "id" not in node:
        yield f"{at}: x-action without an id is refused"
    for key in ("id", "target", "monitor"):
        if key in node and not isinstance(node[key], str):
            yield f"{at}/{key}: {node[key]!r} is refused; expected text"
    for key in ("idempotencyKey", "ifMatch"):
        if key in node and node[key] != "required":
            yield f"{at}/{key}: {node[key]!r} is refused; the only value is 'required'"
    if "inputs" not in node:
        return
    if not isinstance(node["inputs"], dict) or not node["inputs"]:
        yield f"{at}/inputs: {node['inputs']!r} is refused; expected at least one input"
        return
    for role, place in node["inputs"].items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", role):
            yield f"{at}/inputs: name {role!r} is refused"
        elif not isinstance(place, dict) or place.keys() != {"in", "name"}:
            yield f"{at}/inputs/{role}: {place!r} is refused; expected in and name"
        elif place["in"] not in PLACES:
            yield f"{at}/inputs/{role}/in: {place['in']!r} is refused; expected one of {', '.join(PLACES)}"
        elif not isinstance(place["name"], str):
            yield f"{at}/inputs/{role}/name: {place['name']!r} is refused; expected text"
