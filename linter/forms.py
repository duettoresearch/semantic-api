"""Compare a body with a fixed form: the named fields exactly, and any other field beside them."""

from collections.abc import Iterator
from typing import Any

from linter.inputs import Node, escape
from linter.operations import direct, resolve

WORDS = {"title", "description"}


def mismatch(schema: Node, form: Node, at: str = "") -> str | None:
    """Where the schema leaves the form, or None. Only titles, descriptions and more properties may be added.

    When the form has `required`, a field of the form is required exactly when it is listed there.
    """
    for key in sorted(schema.keys() - form.keys() - WORDS - {"required"}):
        return f"{at}/{key} is not part of the form"
    for key, want in form.items():
        if key == "required":
            continue
        got: Any = schema.get(key)
        if key == "properties":
            for name, sub in want.items():
                if not isinstance(got, dict) or name not in got:
                    return f"{at}/properties/{name} is missing"
                if found := mismatch(got[name], sub, f"{at}/properties/{name}"):
                    return found
        elif key == "items":
            if not isinstance(got, dict):
                return f"{at}/items is missing"
            if found := mismatch(got, want, f"{at}/items"):
                return found
        elif sorted(map(repr, got)) != sorted(map(repr, want)) if isinstance(want, list) and isinstance(
                got, list) else got != want:
            return f"{at}/{key} is {got!r}, expected {want!r}"
    for name in form["properties"] if "required" in form else ():
        needed = name in schema.get("required", [])
        if needed != (name in form["required"]):
            return f"{at}/required {'has' if needed else 'does not have'} {name!r}"
    return None


def declares(doc: Node, schema: Any, name: str, seen: frozenset[str] = frozenset()) -> bool:
    """The schema, or a schema that it combines, declares or requires a field of this name at its top."""
    if not isinstance(schema, dict):
        return False
    ref = schema.get("$ref")
    if name in schema.get("properties", {}) or name in schema.get("required", []):
        return True
    if ref is not None and ref not in seen and declares(doc, resolve(doc, {"$ref": ref}), name, seen | {ref}):
        return True
    return any(declares(doc, x, name, seen) for x in [*schema.get("allOf", []), *schema.get("oneOf", [])])


def body_faults(doc: Node, response: Node | None, form: Node) -> Iterator[str]:
    """What is wrong with a response whose body must have the fields of the form at its top. Text to follow its path."""
    content = (response or {}).get("content", {})
    if not content:
        yield " has no body"
    for media, x in content.items():
        at = f"/content/{escape(media)}/schema"
        schema = direct(doc, x["schema"])
        if schema is None or "oneOf" in schema:
            yield f"{at}: the fields must be inline or in a direct component, without oneOf at the top"
            continue
        for name in form["properties"]:
            if any(declares(doc, member, name) for member in schema.get("allOf", [])):
                yield f"{at}/allOf: a member declares {name}, which belongs in the properties at the top"
                break
        else:
            if found := mismatch({k: v for k, v in schema.items() if k not in ("allOf", "additionalProperties")}, form):
                yield f"{at}{found}"
