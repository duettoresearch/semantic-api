"""The rules that a contract with actions must meet. They start here, and A3 and A4 are here."""

from collections.abc import Iterator

from linter.actions import concepts_with
from linter.guards import guard_faults
from linter.home import home_faults
from linter.inputs import InputError, Node
from linter.mapping import mapping_faults, refused_body
from linter.methods import method_faults, refused_method_or_code
from linter.monitor import monitor_faults
from linter.operations import Operation, operations
from linter.problems import problem_faults

REFUSALS = (refused_method_or_code, refused_body)  # a form that the linter does not read
RULES = (method_faults, mapping_faults, guard_faults, problem_faults, monitor_faults, home_faults)


def rules_apply(doc: Node, catalog: Node) -> bool:
    """The catalog has an action, or an operation under `paths` has `x-action`."""
    paths = doc.get("paths")
    items = [x for x in paths.values() if isinstance(x, dict)] if isinstance(paths, dict) else []
    return bool(concepts_with(catalog, "action")) or any(
        isinstance(op, dict) and "x-action" in op for item in items for op in item.values())


def check_actions(doc: Node, catalog: Node) -> list[str]:
    """Return every broken rule. Raise InputError on a form that the linter does not read."""
    if not rules_apply(doc, catalog):
        return []
    ops = operations(doc, catalog)
    if refused := [line for refusals in REFUSALS for op in ops for line in refusals(op)]:
        raise InputError(*refused)
    if errs := [*unbound(ops), *wrong_ids(ops)]:
        return errs  # the other rules need to know the action of every operation
    bound = [op for op in ops if op.action is not None]
    return [line for rule in RULES for line in rule(bound, ops, catalog)]


def unbound(ops: list[Operation]) -> Iterator[str]:
    """A3: every operation under `paths` has `x-action`."""
    for op in ops:
        if "x-action" not in op.node:
            yield f"A3 operation without an action: {op.at} has no x-action"


def wrong_ids(ops: list[Operation]) -> Iterator[str]:
    """A4: the id is an action, the protocol form is for OPTIONS only, and a path binds an action once."""
    seen: dict[tuple[str, str], str] = {}
    for op in ops:
        if not op.binding:
            continue
        cid = op.binding.get("id")
        if (op.method == "options") != (cid is None):
            yield (f"A4 wrong binding: {op.at}/x-action: OPTIONS has the form {{protocol: options}}, "
                   "and no other method has it")
        elif cid is not None and op.action is None:
            yield f"A4 wrong binding: {op.at}/x-action/id: {cid!r} is not an action of the catalog"
        elif cid is not None and op.method != "head":
            other = seen.setdefault((op.path, cid), op.method)
            if other != op.method:
                yield f"A4 wrong binding: {op.at}/x-action/id: {cid} is bound to {other} on the same path already"
