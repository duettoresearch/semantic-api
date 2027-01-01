"""A23 and A24: an entity with actions has a home read, and that read lists the actions."""

from collections.abc import Iterator

from linter.forms import body_faults, declares
from linter.inputs import Node
from linter.operations import Operation

NAME = "availableActions"


def list_form(ids: list[str]) -> Node:
    return {"type": "object", "properties": {NAME: {"type": "array", "items": {
        "type": "object", "required": ["action", "available"], "properties": {
            "action": {"type": "string", "enum": ids}, "available": {"type": "boolean"},
            "reason": {"type": "string", "enum": ["state", "unspecified"]},
            "href": {"type": "string", "format": "uri-reference"}}}}}}


def is_home_read(op: Operation) -> bool:
    action = op.action
    return op.method == "get" and action["effect"] == "read" and action["scope"] == "one" and action["result"] == {
        "cardinality": "one", "concept": action["target"]}


def home_faults(bound: list[Operation], ops: list[Operation], __: Node) -> Iterator[str]:
    ids: dict[str, list[str]] = {}  # entity -> the actions on one instance that the contract binds
    for op in bound:
        listed = ids.setdefault(op.action["target"], [])
        if op.action["scope"] == "one" and op.action["effect"] != "read" and op.binding["id"] not in listed:
            listed.append(op.binding["id"])
    homes = {op.action["target"] for op in bound if is_home_read(op)}
    for entity in sorted(ids.keys() - homes):
        if ids[entity]:
            yield f"A23 no home read: {entity} has {', '.join(ids[entity])}, but no GET reads one {entity}"
    for op in ops:
        actions = ids[op.action["target"]] if op.action is not None and is_home_read(op) else []
        if actions:
            for fault in body_faults(op.doc, op.responses.get("200"), list_form(actions)):
                yield f"A24 available actions: {op.at}/responses/200{fault}"
        for code in sorted(op.responses.keys() - ({"200"} if actions else set())):
            for media in op.responses[code].get("content", {}).values():
                if declares(op.doc, media["schema"], NAME):
                    yield (f"A24 available actions: {op.at}/responses/{code} declares {NAME}; it belongs only in the "
                           "200 of a GET that reads one entity with actions")
