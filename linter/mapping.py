"""The target and the inputs of an action must reach real fields of the operation, and nothing else may be required."""

from collections.abc import Iterator

from linter.guards import HEADERS
from linter.inputs import Node, escape
from linter.operations import Operation, direct

TAKES_BODY = ("post", "put", "patch")
PATCH_MEDIA = "application/merge-patch+json"  # a limit of this version, not a rule of the profile


def refused_body(op: Operation) -> Iterator[str]:
    """A12: a request body in which the inputs can be found."""
    if op.action is None or op.body is None or op.method not in TAKES_BODY:
        return
    content, at = op.body.get("content", {}), f"A12 {op.at}/requestBody"
    if not content:
        yield f"{at}: a body without a media type is refused; its fields cannot be found"
    for media, x in content.items():
        here = f"{at}/content/{escape(media)}"
        if op.method == "patch" and media != PATCH_MEDIA:
            yield f"{here}: media type {media!r} is not yet supported for PATCH; the linter reads {PATCH_MEDIA}"
        schema = direct(op.doc, x["schema"])
        if schema is None or schema.get("type") != "object" or "properties" not in schema or (
                {"allOf", "oneOf"} & schema.keys()):
            yield (f"{here}/schema: this form is refused; expected type: object with properties, inline or in a "
                   "component, without allOf or oneOf at the top")


def bodies(op: Operation) -> list[Node]:
    """The schema of each media type of the request body. refused_body has proven that each can be read."""
    content = op.body.get("content", {}) if op.body and op.method in TAKES_BODY else {}
    return [schema for x in content.values() if (schema := direct(op.doc, x["schema"])) is not None]


def mapping_faults(bound: list[Operation], _: list[Operation], __: Node) -> Iterator[str]:
    """A8, A9 and A10 for every operation with an action."""
    for op in bound:
        yield from target_faults(op)
        for role in sorted(op.action["inputs"].keys() - op.binding.get("inputs", {}).keys()):
            if op.action["inputs"][role]["required"]:
                yield f"A9 inputs: {op.at}/x-action/inputs: the required input {role} is not mapped"
        for role, place in op.binding.get("inputs", {}).items():
            if role not in op.action["inputs"]:
                yield f"A9 inputs: {op.at}/x-action/inputs/{role}: {op.binding['id']} has no such input"
            else:
                yield from (f"A9 inputs: {op.at}/x-action/inputs/{role}: {message}" for message in place_faults(
                    op, place["in"], place["name"], op.action["inputs"][role]["required"]))
        if op.method != "head":  # it has the x-action of its GET, so the GET reports this
            yield from shared_fields(op)
        yield from unmapped(op)


def target_faults(op: Operation) -> Iterator[str]:
    """A8: `target` names the path parameter of the instance, for an action on one instance only."""
    name = op.binding.get("target")
    if (op.action["scope"] == "one") != (name is not None):
        yield (f"A8 target: {op.at}/x-action/target is {'missing' if name is None else 'refused'}; "
               f"{op.binding['id']} has the scope {op.action['scope']}")
    elif name is not None and (("path", name) not in op.params or f"{{{name}}}" not in op.path):
        yield f"A8 target: {op.at}/x-action/target: {name!r} is not a path parameter"


def place_faults(op: Operation, where: str, name: str, required: bool) -> Iterator[str]:
    """One mapped input: its field exists, and is required when the input is."""
    if where != "body":
        param = op.params.get((where, name))
        if param is None:
            yield f"{where} has no parameter {name!r}"
        elif required and not param.get("required"):
            yield f"the input is required, but the {where} parameter {name!r} is not"
        return
    schemas = bodies(op)
    if not schemas or any(name not in s["properties"] for s in schemas):
        yield f"the request body has no property {name!r}"
    elif required and any(name not in s.get("required", []) for s in schemas):
        yield f"the input is required, but the body property {name!r} is not"
    elif required and not op.body.get("required"):
        yield f"the input is required, but requestBody.required is not true, so {name!r} may be left out"


def shared_fields(op: Operation) -> Iterator[str]:
    """A9: each input has a field of its own. The same name in two places is two fields."""
    owners: dict[tuple[str, str], str] = {}
    for role, place in op.binding.get("inputs", {}).items():
        where, name = place["in"], place["name"]
        if (where, name) == ("path", op.binding.get("target")):
            yield (f"A9 inputs: {op.at}/x-action/inputs/{role}: the path parameter {name!r} is the target already; "
                   f"the input {role} needs a field of its own")
        elif (other := owners.setdefault((where, name), role)) != role:
            yield (f"A9 inputs: {op.at}/x-action/inputs/{role}: the {where} field {name!r} is mapped to the input "
                   f"{other} already; the input {role} needs a field of its own")


def unmapped(op: Operation) -> Iterator[str]:
    """A10: a field that the caller must send is the target, an input, or one of the two headers of A17."""
    known = {(x["in"], x["name"]) for x in op.binding.get("inputs", {}).values()} | {
        ("path", op.binding.get("target"))} | {("header", h.casefold()) for h in HEADERS.values()}
    needed = [key for key, param in op.params.items() if param.get("required")]
    needed += [("body", name) for s in bodies(op) for name in s.get("required", [])]
    for where, name in dict.fromkeys(needed):
        if (where, name) not in known:
            yield f"A10 unexplained field: {op.at}: the {where} field {name!r} is required, but no input names it"
