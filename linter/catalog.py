"""Checks on the catalog alone, and against the last released catalog (T7 to T9)."""

from collections.abc import Iterator
from graphlib import CycleError, TopologicalSorter

from jsonschema import Draft202012Validator

from linter.actions import CONCEPT_KEYS, TOP_KEYS, action_faults, changed_action, concepts_with, kind_of
from linter.inputs import Node
from linter.units import UNITS_SCHEMA, loosened_units, unit_faults, unit_limits

IDENTITY = ("unit", "aggregation", "qualifiers")  # a change to these needs a new id
MEASURE_KEYS = ["broader", "unit", "aggregation", "qualifiers", "source"]
TEXT = {"type": "string", "pattern": r"\S"}
CATALOG_SCHEMA: Node = {
    "type": "object",
    "required": ["version", "dimensions", "concepts"],
    "additionalProperties": False,
    "properties": {
        "version": {"type": "string", "pattern": r"^\d+\.\d+\.\d+$"},
        "dimensions": {"type": "array", "items": {"$ref": "#/$defs/name"}, "minItems": 1, "uniqueItems": True},
        "datasets": {"$ref": "#/$defs/names"},
        "units": UNITS_SCHEMA,
        "concepts": {
            "type": "object",
            "minProperties": 1,
            "propertyNames": {"pattern": r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$"},
            "additionalProperties": {"$ref": "#/$defs/concept"},
        },
    },
    "$defs": {
        "name": {"type": "string", "pattern": r"^[a-z][a-z0-9_]*$"},
        "names": {"type": "array", "items": {"$ref": "#/$defs/name"}, "minItems": 1, "uniqueItems": True},
        "concept": {
            "type": "object",
            "required": ["revision", "label", "definition"],
            "additionalProperties": False,
            "properties": {
                "revision": {"type": "integer", "minimum": 1},
                "label": TEXT,
                "definition": TEXT,
                "broader": TEXT,
                "unit": {"oneOf": [
                    {"type": "object", "required": ["kind", "currencyFrom"], "additionalProperties": False,
                     "properties": {"kind": {"const": "money"}, "per": TEXT,
                                    "currencyFrom": {"const": "qualifiers.currency"}}},
                    {"type": "object", "required": ["kind", "code"], "additionalProperties": False,
                     "properties": {"kind": {"const": "count"}, "code": TEXT}},
                ]},
                "aggregation": {"oneOf": [
                    {"type": "object", "required": ["kind"], "additionalProperties": False,
                     "properties": {"kind": {"const": "sum"},
                                    "sumOver": {"$ref": "#/$defs/names"},
                                    "sumOverByDataset": {"type": "object", "minProperties": 1,
                                                         "propertyNames": {"$ref": "#/$defs/name"},
                                                         "additionalProperties": {"$ref": "#/$defs/names"}},
                                    "onlyIf": {"type": "object", "minProperties": 1, "additionalProperties": {
                                        "type": "object", "minProperties": 1, "additionalProperties": TEXT}},
                                    "neverTogether": {"type": "object", "minProperties": 1, "additionalProperties": {
                                        "type": "array", "minItems": 1, "uniqueItems": True, "items": {
                                            "allOf": [{"$ref": "#/$defs/names"}, {"minItems": 2}]}}}},
                     "not": {"required": ["sumOver", "sumOverByDataset"]},
                     "dependentRequired": {"neverTogether": ["sumOverByDataset"]}},
                    {"type": "object", "required": ["kind"], "additionalProperties": False,
                     "properties": {"kind": {"const": "not_defined"}}},
                    {"type": "object", "required": ["kind", "numerator", "denominator"],
                     "additionalProperties": False,
                     "properties": {"kind": {"const": "ratio"}, "numerator": TEXT, "denominator": TEXT}},
                ]},
                "qualifiers": {"type": "object", "additionalProperties": {"oneOf": [
                    {"type": "object", "required": ["code"], "additionalProperties": False,
                     "properties": {"code": {"const": "iso_4217"}}},
                    {"type": "object", "required": ["values", "default"], "additionalProperties": False,
                     "properties": {"values": {"type": "array", "items": TEXT, "minItems": 1}, "default": TEXT}},
                ]}},
                "source": TEXT,
                "replacedBy": TEXT,
            },
            # A concept with any measure attribute needs all of them; a group has none.
            "dependentRequired": {k: MEASURE_KEYS for k in IDENTITY},
        }
    },
}


def needs_measures(catalog: Node) -> bool:
    """A catalog that has actions and no measure needs no dimensions, no datasets and no MetricValue."""
    return not concepts_with(catalog, "action") or any(concepts_with(catalog, k) for k in IDENTITY)


def catalog_schema(catalog: Node) -> Node:
    """The schema for this catalog: with its limits on units, and with the keys for actions if it has any."""
    schema, concept = CATALOG_SCHEMA, CATALOG_SCHEMA["$defs"]["concept"]
    if limits := unit_limits(catalog):
        concept = concept | {"allOf": limits}
    if concepts_with(catalog, "action"):
        concept = concept | {"properties": concept["properties"] | CONCEPT_KEYS}
        schema = schema | {"properties": schema["properties"] | TOP_KEYS}
    if not needs_measures(catalog):
        schema = schema | {"required": ["version", "concepts"]}
    return schema | {"$defs": schema["$defs"] | {"concept": concept}}


def check_shape(catalog: Node, *, released: bool = False) -> list[str]:
    """Shape of the catalog. The other catalog checks need it to be valid.

    A released catalog may be older than the list of datasets, so only there the list may be absent.
    """
    schema = catalog_schema(catalog)
    errs = [f"CATALOG: {e.json_path}: {e.message}" for e in Draft202012Validator(schema).iter_errors(catalog)]
    if "datasets" not in catalog and not released and needs_measures(catalog):
        errs.append("CATALOG: $: 'datasets' is a required property")
    if errs:
        return errs
    names = set(catalog.get("dimensions", []))
    datasets = set(catalog["datasets"]) if "datasets" in catalog else None
    return [f"CATALOG: {cid}: aggregation: {fault}" for cid, c in catalog["concepts"].items()
            for fault in sum_limit_faults(c, names, datasets)] + [*unit_faults(catalog)]


def sum_limit_faults(concept: Node, names: set[str], datasets: set[str] | None) -> Iterator[str]:
    """Names in the limits of a sum that nothing defines, so the limit would have no effect."""
    agg = concept.get("aggregation", {})
    by_dataset = agg.get("sumOverByDataset", {})
    summable = set(agg.get("sumOver", [])).union(*by_dataset.values())
    for name in sorted(summable - names):
        yield f"{name} is not in the list of dimensions"
    if datasets is not None:
        for dataset in sorted((by_dataset.keys() | agg.get("neverTogether", {}).keys()) - datasets):
            yield f"{dataset} is not in the list of datasets"
    for name, condition in agg.get("onlyIf", {}).items():
        if name not in summable:
            yield f"onlyIf names {name}, which is not summable"
        for qualifier, value in condition.items():
            if value not in concept["qualifiers"].get(qualifier, {}).get("values", []):
                yield f"onlyIf needs {qualifier} {value}, which the concept does not allow"
    for dataset, combinations in agg.get("neverTogether", {}).items():
        for name in sorted(set().union(*combinations) - set(by_dataset.get(dataset, []))):
            yield f"neverTogether names {name}, which is not summable on {dataset}"


def check_catalog(catalog: Node) -> list[str]:
    """Links between concepts, distinct labels, and stated limits, in a catalog of valid shape."""
    errs = []
    concepts = catalog["concepts"]
    labels: dict[str, str] = {}
    # Direction matters within each relationship. Mixing graphs can invent a cycle.
    graphs = {name: TopologicalSorter() for name in ("broader", "replacedBy", "ratio")}
    for cid, c in concepts.items():
        agg = c.get("aggregation", {})
        for link, target in (("broader", c.get("broader")), ("replacedBy", c.get("replacedBy")),
                             ("numerator", agg.get("numerator")), ("denominator", agg.get("denominator"))):
            if target is None:
                continue
            if target not in concepts or target == cid:
                errs.append(f"CATALOG: {cid}: {link} names {target}, which is not another concept")
                continue
            graphs[link if link in graphs else "ratio"].add(cid, target)
            if link == "broader" and kind_of(concepts[target]) != "group":
                errs.append(f"CATALOG: {cid}: broader must name a group, got {target}")
            elif link == "replacedBy" and kind_of(c) != kind_of(concepts[target]):
                errs.append(f"CATALOG: {cid}: replacedBy must preserve group or measure kind, got {target}")
            elif link in ("numerator", "denominator") and target and "unit" not in concepts[target]:
                errs.append(f"CATALOG: {cid}: {link} {target} is a {kind_of(concepts[target])}, not a measure")
            elif link in ("numerator", "denominator") and target and concepts[target]["aggregation"] == {"kind": "sum"}:
                errs.append(f"CATALOG: {cid}: {link} {target} does not state what it adds up across; "
                            f"give it sumOver, sumOverByDataset or the kind not_defined")
        if c.get("unit", {}).get("kind") == "money" and not {"currency", "currencyBasis"} <= c["qualifiers"].keys():
            errs.append(f"CATALOG: {cid}: money needs the qualifiers currency and currencyBasis")
        for name, q in c.get("qualifiers", {}).items():
            if "values" in q and q["default"] not in q["values"]:
                errs.append(f"CATALOG: {cid}: default of qualifier {name} is not one of its values")
        other = labels.setdefault(" ".join(c["label"].casefold().split()), cid)
        if other != cid:
            errs.append(f"CATALOG: {cid} and {other} share the label {c['label']!r}")
    for relation, graph in graphs.items():
        try:
            graph.prepare()
        except CycleError as exc:
            errs.append(f"CATALOG: {relation} cycle: {' -> '.join(exc.args[1])}")
    return errs + [*action_faults(catalog)]


def check_compat(new: Node, old: Node) -> list[str]:
    """T7 to T9: compare with the last released catalog."""
    errs = []
    for cid, o in old["concepts"].items():
        n = new["concepts"].get(cid)
        if n is None:
            errs.append(f"T7 concept removed: {cid} is in the released catalog; ids are permanent")
            continue
        changed = [k for k in IDENTITY if o.get(k) != n.get(k)]
        errs += [f"T8 meaning changed under the same id: {cid} changed {k}; mint a new id" for k in changed]
        acts = changed_action(n, o)
        errs += [f"A26 action changed under the same id: {cid} changed {k}; mint a new id" for k in acts]
        reported = {"revision", *IDENTITY} | ({"action"} if acts else set())
        reworded = sorted(k for k in (o.keys() | n.keys()) - reported if o.get(k) != n.get(k))
        if n["revision"] < o["revision"] or (reworded and n["revision"] == o["revision"]):
            errs.append(f"T9 changed without a new revision: {cid} {', '.join(reworded) or 'revision went down'}")
    return errs + [*loosened_units(new, old)]
