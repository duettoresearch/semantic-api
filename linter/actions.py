"""Business actions in the catalog: their shape, and the names and concepts they refer to."""

from collections.abc import Iterator
from typing import Any

from linter.inputs import Node

READ_ONLY = ("read", "compute")
RESERVED = {"permission_denied": 403, "state_conflict": 409, "precondition_failed": 412, "precondition_required": 428,
            "key_missing": 400, "key_in_progress": 409, "key_reused": 422}  # problem id -> its fixed status
MAY_SET_STATE = ("create", "replace", "modify", "transition", "retire")
ACTION_IDENTITY = ("target", "scope", "effect", "to", "erases", "result", "sideEffects", "completion", "repeat")
WORD: Node = {"type": "string", "pattern": r"^\S+$"}
WORDS: Node = {"type": "array", "items": WORD, "uniqueItems": True}
SOME_WORDS: Node = WORDS | {"minItems": 1}


def _object(needs: list[str], /, **properties: Any) -> Node:
    return {"type": "object", "required": needs, "additionalProperties": False, "properties": properties}


ACTION_SCHEMA = _object(
    ["target", "scope", "effect", "actors", "permissions", "inputs", "result", "sideEffects", "completion", "repeat",
     "errors"],
    target=WORD,
    scope={"enum": ["one", "set"]},
    effect={"enum": ["read", "compute", "create", "replace", "modify", "transition", "retire", "erase"]},
    actors=SOME_WORDS,
    permissions=WORDS,
    inputs={"type": "object", "propertyNames": {"pattern": r"^[a-z][a-z0-9_]*$"},
            "additionalProperties": _object(["required"], required={"type": "boolean"}, concept=WORD)},
    result=_object(["cardinality"], cardinality={"enum": ["none", "one", "many"]}, concept=WORD),
    sideEffects={"type": "array", "items": _object(["kind"], concept=WORD, kind={"enum": [
        "message_sent", "external_system_updated", "money_moved", "other_resource_changed"]})},
    completion={"enum": ["immediate", "deferred"]},
    repeat={"enum": ["same_effect", "additional_effect"]},
    errors=WORDS,
    **{"from": SOME_WORDS, "to": WORD, "erases": SOME_WORDS},
)
PROBLEMS_SCHEMA: Node = {
    "type": "object",
    "propertyNames": {"pattern": r"^\S+$"},
    "additionalProperties": _object(
        ["type"], type={"type": "string", "pattern": r"^[A-Za-z][A-Za-z0-9+.-]*:\S+$"},
        status={"type": "integer", "minimum": 400, "maximum": 599}),
}
# What a catalog with actions may hold beside the keys of every catalog:
TOP_KEYS: Node = {"actors": SOME_WORDS, "permissions": SOME_WORDS, "problems": PROBLEMS_SCHEMA}
CONCEPT_KEYS: Node = {"states": SOME_WORDS, "action": ACTION_SCHEMA}


def concepts_with(catalog: Node, key: str) -> list[str]:
    """Ids of the concepts that have this key. The catalog may still be of any shape."""
    concepts = catalog.get("concepts")
    return [cid for cid, c in concepts.items() if isinstance(c, dict) and key in c] if isinstance(
        concepts, dict) else []


def kind_of(concept: Node) -> str:
    """A measure, an action or a group. A group that an action uses is called an entity."""
    return "measure" if "unit" in concept else "action" if "action" in concept else "group"


def action_faults(catalog: Node) -> Iterator[str]:
    """A1: everything the shape cannot say, in a catalog of valid shape."""
    concepts, problems = catalog["concepts"], catalog.get("problems", {})
    for cid, c in concepts.items():
        others = sorted({"unit", "aggregation", "qualifiers", "states"} & c.keys()) if "action" in c else []
        if "states" in c and "unit" in c:
            others = ["states"]
        for key in others:
            yield f"A1 catalog: {cid}: {key} is refused on {'an action' if 'action' in c else 'a measure'}"
        if "action" in c and not others:
            for path, message in [*field_faults(c["action"]), *reference_faults(c["action"], catalog)]:
                yield f"A1 catalog: {cid}/action/{path}: {message}"
    owners: dict[str, str] = {}
    for pid, problem in problems.items():
        if pid in RESERVED and "status" in problem:
            yield f"A1 catalog: problems/{pid}/status: refused; this problem always has {RESERVED[pid]}"
        elif pid not in RESERVED and "status" not in problem:
            yield f"A1 catalog: problems/{pid}: status is missing"
        if owners.setdefault(problem["type"], pid) != pid:
            yield f"A1 catalog: problems/{pid}/type: {problem['type']} is also the type of {owners[problem['type']]}"


def field_faults(action: Node) -> Iterator[tuple[str, str]]:
    """Fields that the effect of the action needs, refuses or fixes."""
    effect = action["effect"]
    if effect == "transition":
        yield from ((key, "is missing; a transition needs it") for key in ("from", "to") if key not in action)
    if "to" in action and effect not in MAY_SET_STATE:
        yield "to", f"is refused with the effect {effect}"
    if ("erases" in action) != (effect == "erase"):
        yield "erases", f"is {'refused' if 'erases' in action else 'missing'} with the effect {effect}"
    fixed: Node = {"sideEffects": [], "completion": "immediate", "repeat": "same_effect"} if effect in READ_ONLY else {
        "repeat": "same_effect"} if effect == "replace" else {}
    for key, value in fixed.items():
        if action[key] != value:
            yield key, f"must be {value} with the effect {effect}, got {action[key]!r}"
    none = action["result"]["cardinality"] == "none"
    if none == ("concept" in action["result"]):
        yield "result/concept", "is refused when the cardinality is none" if none else "is missing"
    for i, side in enumerate(action["sideEffects"]):
        if side["kind"] == "other_resource_changed" and "concept" not in side:
            yield f"sideEffects/{i}/concept", "is missing; other_resource_changed needs it"


def reference_faults(action: Node, catalog: Node) -> Iterator[tuple[str, str]]:
    """Names that the catalog does not define, or that name the wrong kind."""
    concepts = catalog["concepts"]
    entities = [("target", action["target"]), ("result/concept", action["result"].get("concept"))]
    entities += [(f"erases/{i}", x) for i, x in enumerate(action.get("erases", []))]
    entities += [(f"sideEffects/{i}/concept", x.get("concept")) for i, x in enumerate(action["sideEffects"])]
    for path, name in entities:
        if name is not None and (name not in concepts or kind_of(concepts[name]) != "group"):
            yield path, f"{name} is not an entity of the catalog"
    for role, rule in action["inputs"].items():
        if "concept" in rule and rule["concept"] not in concepts:
            yield f"inputs/{role}/concept", f"{rule['concept']} is not in the catalog"
    for key in ("actors", "permissions"):
        for name in action[key]:
            if name not in catalog.get(key, []):
                yield key, f"{name} is not in the list {key} of the catalog"
    for name in action["errors"]:
        if name in RESERVED or name not in catalog.get("problems", {}):
            yield "errors", f"{name} is {'reserved' if name in RESERVED else 'not in the problems of the catalog'}"
    entity = concepts.get(action["target"], {})
    if action["target"] not in concepts or kind_of(entity) != "group":
        return  # its states mean nothing; the target is reported above
    states = entity.get("states", [])
    for key, names in (("from", action.get("from", [])), ("to", [action["to"]] if "to" in action else [])):
        for name in names:
            if name not in states:
                yield key, f"{name} is not a state of {action['target']}"


def changed_action(new: Node, old: Node) -> list[str]:
    """A26: what differs between a released concept and its next form that needs a new id."""
    if ("action" in new) != ("action" in old):
        return ["action"]
    if "action" not in old:
        return []
    now, before = new["action"], old["action"]
    changed = [key for key in ACTION_IDENTITY if now.get(key) != before.get(key)]
    return changed + [f"inputs.{role}" for role, rule in now["inputs"].items()
                      if role not in before["inputs"] or rule["required"] and not before["inputs"][role]["required"]]
