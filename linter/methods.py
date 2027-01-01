"""What the HTTP method and the success codes say must agree with the action."""

from collections.abc import Iterator

from linter.inputs import Node
from linter.operations import Operation

SUCCESSES = {"200", "201", "202", "204"}
DONE = {"200", "201", "204"}
EFFECTS = {"get": ("read", "compute"), "put": ("replace",), "patch": ("modify", "transition"),
           "delete": ("retire", "erase")}  # method -> the effects it may have; POST may have any
FIXED = {"put": {"scope": "one", "repeat": "same_effect"}, "patch": {"scope": "one"},
         "delete": {"scope": "one", "repeat": "same_effect"},
         "get": {"repeat": "same_effect", "completion": "immediate", "sideEffects": []}}
MAY_CREATE = {"put": ("replace",), "post": ("create", "modify", "transition")}
WITH_BODY, WITHOUT_BODY = ("put", "patch"), ("get", "head", "options", "delete")


def refused_method_or_code(op: Operation) -> Iterator[str]:
    """A5: no TRACE, and no success code but the four that the rules know."""
    if op.method == "trace":
        yield f"A5 {op.at}: TRACE is refused; no action has this method"
    for code in sorted(op.successes - SUCCESSES):
        yield (f"A5 {op.at}/responses/{code}: name {code!r} is refused; a success is one of "
               f"{', '.join(sorted(SUCCESSES))}")


def method_faults(bound: list[Operation], ops: list[Operation], _: Node) -> Iterator[str]:
    """A6, A7, A11, A13 and A14 for every operation."""
    for op in bound:
        yield from head_faults(op, ops) if op.method == "head" else effect_faults(op)
        if op.method != "head":  # a HEAD has the statuses of its GET
            yield from success_faults(op)
    for op in ops:
        if op.binding and (op.body is None if op.method in WITH_BODY else
                           op.body is not None and op.method in WITHOUT_BODY):
            yield f"A11 request body: {op.at}: {op.method} {'needs' if op.body is None else 'must not have'} one"


def effect_faults(op: Operation) -> Iterator[str]:
    """A6: the method allows the effect of the action."""
    allowed = EFFECTS.get(op.method, (op.action["effect"],))
    if op.action["effect"] not in allowed:
        yield (f"A6 method and action disagree: {op.at}: {op.binding['id']} has the effect {op.action['effect']}; "
               f"{op.method} allows {' or '.join(allowed)}")
        return
    for key, value in FIXED.get(op.method, {}).items():
        if op.action[key] != value:
            yield (f"A6 method and action disagree: {op.at}: {op.binding['id']} has {key} {op.action[key]!r}; "
                   f"{op.method} needs {value!r}")


def head_faults(op: Operation, ops: list[Operation]) -> Iterator[str]:
    """A7: HEAD is the GET of its path without content."""
    get = next((x for x in ops if x.path == op.path and x.method == "get"), None)
    if get is None:
        yield f"A7 HEAD differs from GET: {op.at}: the path has no GET"
        return
    if op.binding != get.binding:
        yield f"A7 HEAD differs from GET: {op.at}/x-action is not the x-action of the GET"
    if op.responses.keys() != get.responses.keys():
        differs = ", ".join(sorted(op.responses.keys() ^ get.responses.keys()))
        yield f"A7 HEAD differs from GET: {op.at}/responses: only one of the two declares {differs}"
    for code, response in op.responses.items():
        if "content" in response:
            yield f"A7 HEAD differs from GET: {op.at}/responses/{code}: a HEAD has no content"


def success_faults(op: Operation) -> Iterator[str]:
    """A13 and A14: the success codes agree with the completion, the effect and the method."""
    codes, start = op.successes, f"A13 success code: {op.at}/responses"
    if op.action["completion"] == "deferred":
        if codes != {"202"}:
            yield f"{start}: a deferred action declares 202 and no other success, got {sorted(codes)}"
        return
    if "202" in codes or not codes & DONE:
        yield f"{start}: an immediate action declares one of 200, 201 and 204, and no 202, got {sorted(codes)}"
    if "201" not in codes:
        return
    if op.action["effect"] not in MAY_CREATE.get(op.method, ()):
        yield f"{start}/201: {op.method} with the effect {op.action['effect']} creates nothing"
    elif op.method == "put":
        if not codes & {"200", "204"}:
            yield f"{start}: a PUT that declares 201 also declares 200 or 204, for an instance that exists"
        needs = [name for name, found in (("from", "from" in op.action), ("ifMatch", "ifMatch" in op.binding)) if found]
        if needs:
            yield f"A14 PUT that creates: {op.at} declares 201, but an instance must exist for {' and '.join(needs)}"
