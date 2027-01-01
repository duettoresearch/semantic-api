"""The key, the condition and the permission that protect a call."""

from collections.abc import Iterator

from linter.inputs import Node
from linter.operations import Operation

HEADERS = {"idempotencyKey": "Idempotency-Key", "ifMatch": "If-Match"}


def guard_faults(bound: list[Operation], ops: list[Operation], _: Node) -> Iterator[str]:
    """A15 to A18 for every operation."""
    for op in bound:
        deferred = op.action["completion"] == "deferred"
        if deferred and "idempotencyKey" not in op.binding:
            yield f"A15 idempotency key: {op.at}/x-action: a deferred action needs idempotencyKey: required"
        elif "idempotencyKey" in op.binding and not (
                op.method in ("post", "patch") or deferred and op.method in ("put", "delete")):
            yield (f"A15 idempotency key: {op.at}/x-action/idempotencyKey is refused; it is for POST, PATCH "
                   "and a deferred PUT or DELETE")
        if "ifMatch" in op.binding and not (op.method in ("put", "patch", "delete", "post") and any(
                x.path == op.path and x.method == "get" and x.action["effect"] == "read" for x in bound)):
            yield (f"A16 If-Match: {op.at}/x-action/ifMatch is refused; it is for PUT, PATCH, DELETE and POST on a "
                   "path with a GET bound to a read")
        security = op.node.get("security", op.doc.get("security", []))
        if op.action["permissions"] and (not security or {} in security):
            yield (f"A18 anonymous call: {op.at}: {op.binding['id']} needs permissions, but the security of the "
                   f"operation is {security}")
    for op in ops:
        for field, header in HEADERS.items() if op.binding else ():
            param = op.params.get(("header", header.casefold()))
            if field in op.binding and (param is None or not param.get("required")):
                yield f"A17 header: {op.at}: the binding has {field}, so {header} must be a required header"
            elif field not in op.binding and param is not None:
                yield f"A17 header: {op.at}: the parameter {header} is refused without {field} in the binding"
