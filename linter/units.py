"""The optional `units` map of a catalog: the closed list of count codes, and where each may add up."""

from collections.abc import Iterator

from jsonschema import Draft202012Validator

from linter.inputs import Node

NAME: Node = {"type": "string", "pattern": r"^[a-z][a-z0-9_]*$"}
UNITS_SCHEMA: Node = {
    "type": "object",
    "propertyNames": {"pattern": r"\S"},
    "additionalProperties": {
        "type": "object",
        "additionalProperties": False,
        "properties": {"sumOverOnly": {"type": "array", "items": NAME, "minItems": 1, "uniqueItems": True}},
    },
}


def unit_limits(catalog: Node) -> list[Node]:
    """One schema rule on a concept for each code with a limit. A map of the wrong shape is a fault already."""
    units = catalog.get("units", {})
    if not Draft202012Validator(UNITS_SCHEMA).is_valid(units):
        return []
    return [{
        "if": {"required": ["unit"], "properties": {"unit": {
            "required": ["code"], "properties": {"code": {"const": code}}}}},
        "then": {"properties": {"aggregation": {
            "propertyNames": {"enum": ["kind", "sumOver", "numerator", "denominator"]},
            "properties": {"sumOver": {"items": {"enum": rule["sumOverOnly"]}}}}}},
    } for code, rule in units.items() if "sumOverOnly" in rule]


def unit_faults(catalog: Node) -> Iterator[str]:
    """Names that the map or a count uses and nothing defines, in a catalog of valid shape."""
    if "units" not in catalog:
        return
    for code, rule in catalog["units"].items():
        for name in sorted(set(rule.get("sumOverOnly", [])) - set(catalog.get("dimensions", []))):
            yield f"CATALOG: units: {code}: {name} is not in the list of dimensions"
    for cid, concept in catalog["concepts"].items():
        code = concept.get("unit", {}).get("code")
        if code is not None and code not in catalog["units"]:
            yield f"CATALOG: {cid}: unit: {code} is not in the map of units"


def loosened_units(new: Node, old: Node) -> Iterator[str]:
    """T8: a released limit that is gone, or that allows a dimension it did not allow."""
    for code, rule in old.get("units", {}).items():
        now = new.get("units", {}).get(code, {}).get("sumOverOnly")
        if "sumOverOnly" in rule and (now is None or not set(now) <= set(rule["sumOverOnly"])):
            yield f"T8 meaning changed under the same id: units {code} loosened sumOverOnly; mint a new code"
