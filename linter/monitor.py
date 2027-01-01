"""A20 to A22: a deferred action answers 202 and names a monitor that its caller may read."""

from collections.abc import Iterator

from linter.forms import body_faults
from linter.inputs import Node
from linter.operations import Operation

STATES = ["pending", "effective", "rejected", "failed"]
ACCEPTED: Node = {"type": "object", "required": ["status", "monitor"], "properties": {
    "status": {"type": "string", "enum": ["accepted"]}, "monitor": {"type": "string", "format": "uri-reference"}}}
PROGRESS: Node = {"type": "object", "required": ["status"], "properties": {
    "status": {"type": "string", "enum": STATES}, "effectiveAt": {"type": "string", "format": "date-time"},
    "problem": {"type": "object", "properties": {"type": {"type": "string"}}}}}


def monitor_faults(bound: list[Operation], ops: list[Operation], catalog: Node) -> Iterator[str]:
    monitors: dict[str, Operation] = {}
    for op in bound:
        deferred, name = op.action["completion"] == "deferred", op.binding.get("monitor")
        if deferred != (name is not None):
            yield (f"A20 monitor: {op.at}/x-action/monitor is {'missing' if deferred else 'refused'}; "
                   f"{op.binding['id']} is {op.action['completion']}")
        if deferred and "202" in op.responses:
            yield from (f"A22 accepted and effective: {op.at}/responses/202{fault}"
                        for fault in body_faults(op.doc, op.responses["202"], ACCEPTED))
        if not deferred or name is None:
            continue
        monitor = next((x for x in ops if x.node.get("operationId") == name), None)
        if monitor is None or monitor.method != "get" or not reads_progress(monitor, catalog):
            yield (f"A20 monitor: {op.at}/x-action/monitor: {name!r} is not a GET bound to a read of an entity with "
                   f"exactly the states {', '.join(STATES)}")
            continue
        monitors[name] = monitor
        extra = sorted(set(monitor.action["permissions"]) - set(op.action["permissions"]))
        if extra:
            yield f"A21 monitor: {op.at}: the monitor {name} also needs {', '.join(extra)}, so its caller cannot watch"
        barred = sorted(set(op.action["actors"]) - set(monitor.action["actors"]))
        if barred:
            yield f"A21 monitor: {op.at}: the monitor {name} does not allow {', '.join(barred)}"
    for op in monitors.values():
        yield from (f"A22 accepted and effective: {op.at}/responses/200{fault}"
                    for fault in body_faults(op.doc, op.responses.get("200"), PROGRESS))


def reads_progress(op: Operation, catalog: Node) -> bool:
    if op.action is None or op.action["effect"] != "read":
        return False
    return sorted(catalog["concepts"][op.action["target"]].get("states", [])) == sorted(STATES)
