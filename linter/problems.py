"""A19: every problem that a caller can expect is declared, with its status and its exact `type`."""

from collections.abc import Iterator

from linter.actions import RESERVED
from linter.forms import mismatch
from linter.inputs import Node
from linter.operations import Operation

MEDIA = "application/problem+json"


def expected_problems(op: Operation) -> list[str]:
    """Ids of the problems that follow from the action and the binding."""
    action = op.action
    found = list(action["errors"])
    if action["permissions"]:
        found.append("permission_denied")
    if "from" in action or (action["completion"] == "deferred" and action["scope"] == "one"):
        found.append("state_conflict")
    if "ifMatch" in op.binding:
        found += ["precondition_failed", "precondition_required"]
    if "idempotencyKey" in op.binding:
        found += ["key_missing", "key_in_progress", "key_reused"]
    return found


def problem_faults(bound: list[Operation], _: list[Operation], catalog: Node) -> Iterator[str]:
    known = catalog.get("problems", {})
    for op in bound:
        if op.method == "head":
            continue  # it has the statuses of its GET, without content
        expected = expected_problems(op)
        for pid in expected:
            if pid not in known:
                yield f"A19 problem: {op.at} can answer {pid}, which is not in the problems of the catalog"
        types: dict[str, list[str]] = {}
        for pid in (p for p in expected if p in known):
            types.setdefault(str(RESERVED.get(pid) or known[pid]["status"]), []).append(known[pid]["type"])
        for status, uris in sorted(types.items()):
            if fault := response_fault(op.responses.get(status), uris):
                yield f"A19 problem: {op.at}/responses/{status}{fault}"


def response_fault(response: Node | None, uris: list[str]) -> str | None:
    if response is None:
        return f" is missing; expected {', '.join(uris)}"
    media = response.get("content", {}).get(MEDIA)
    if media is None:
        return f" has no body of the type {MEDIA}"
    form = {"type": "object", "required": ["type"], "properties": {"type": {"type": "string", "enum": uris}}}
    found = mismatch({k: v for k, v in media["schema"].items() if k != "additionalProperties"}, form)
    return f"/content/{MEDIA.replace('/', '~1')}/schema{found}" if found else None
