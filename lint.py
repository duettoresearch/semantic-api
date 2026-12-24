"""Lint an OpenAPI contract against a concept catalog (rules: docs/profile.md).

Usage: lint.py CONTRACT CATALOG (--released OLD_CATALOG | --unreleased)
Exit status: 0 clean, 1 a rule is broken, 2 an input cannot be read or checked.
Based on Appendix B of docs/assessment.md. T1 to T9 are its fault numbers.
"""

import argparse
import math
import re
import sys
from collections.abc import Hashable, Iterator
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from jsonschema_path import SchemaPath
from openapi_spec_validator.shortcuts import get_validator_cls
from referencing import Registry

Node = dict[str, Any]  # parsed YAML has no narrower static type

METRIC = "#/components/schemas/MetricValue"
STATES = {"present", "not_captured", "not_applicable", "unavailable"}
NOT_SENT = {"qualifiers", "source"}  # catalog attributes a response leaves out
IDENTITY = ("unit", "aggregation", "qualifiers")  # a change to these needs a new id
TOLERANCE = 0.005 + 1e-9  # a ratio may be rounded to cents
METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
REF_KEYS = ("$ref", "$dynamicRef", "$recursiveRef")
# Keywords whose value maps free names to objects, so a key below them is a name and not a keyword.
NAME_MAPS = {"properties", "patternProperties", "dependentSchemas", "$defs", "definitions", "schemas", "responses", "parameters",
             "requestBodies", "headers", "pathItems", "callbacks", "links", "content", "paths", "webhooks"}
UNFOLLOWED_LISTS = {"oneOf", "anyOf", "prefixItems"}
UNFOLLOWED_MAPS = {"patternProperties", "dependentSchemas"}
UNFOLLOWED = {"additionalProperties", "unevaluatedProperties", "unevaluatedItems",
              "if", "then", "else", "not", "contains"}

MEASURE_KEYS = ["broader", "unit", "aggregation", "qualifiers", "source"]
TEXT = {"type": "string", "pattern": r"\S"}
CATALOG_SCHEMA: Node = {
    "type": "object",
    "required": ["version", "dimensions", "concepts"],
    "additionalProperties": False,
    "properties": {
        "version": {"type": "string", "pattern": r"^\d+\.\d+\.\d+$"},
        "dimensions": {"type": "array", "items": {"$ref": "#/$defs/name"}, "minItems": 1, "uniqueItems": True},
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
            # Capacity is a property-and-night quantity, on every dataset.
            "if": {"required": ["unit"], "properties": {"unit": {"required": ["code"], "properties": {
                "code": {"const": "room_night"}}}}},
            "then": {"properties": {"aggregation": {
                "propertyNames": {"enum": ["kind", "sumOver", "numerator", "denominator"]},
                "properties": {"sumOver": {"items": {"enum": ["property", "night"]}}}}}},
        }
    },
}


class InputError(Exception):
    """An input the linter cannot read or cannot check."""


class StrictLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys, which PyYAML would drop without a word."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen: set[str] = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(
                    None, None, f"key {key!r} is not a string; quote it", key_node.start_mark)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load(path: Path) -> Node:
    """Read one YAML or JSON mapping, or raise InputError."""
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=StrictLoader)  # noqa: S506 - SafeLoader subclass
    except (OSError, ValueError, yaml.YAMLError) as e:  # ValueError: bad UTF-8, or a number too long to parse
        raise InputError(f"{path}: cannot read: {' '.join(str(e).split())}") from e
    if not isinstance(data, dict):
        raise InputError(f"{path}: expected a mapping, found {type(data).__name__}")
    return data


def check_shape(catalog: Node) -> list[str]:
    """Shape of the catalog. The other catalog checks need it to be valid."""
    errs = [f"CATALOG: {e.json_path}: {e.message}" for e in Draft202012Validator(CATALOG_SCHEMA).iter_errors(catalog)]
    if errs:
        return errs
    names = set(catalog["dimensions"])
    return [f"CATALOG: {cid}: aggregation: {fault}" for cid, c in catalog["concepts"].items()
            for fault in sum_limit_faults(c, names)]


def sum_limit_faults(concept: Node, names: set[str]) -> Iterator[str]:
    """Names in the limits of a sum that nothing defines, so the limit would have no effect."""
    agg = concept.get("aggregation", {})
    by_dataset = agg.get("sumOverByDataset", {})
    summable = set(agg.get("sumOver", [])).union(*by_dataset.values())
    for name in sorted(summable - names):
        yield f"{name} is not in the list of dimensions"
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
    for cid, c in concepts.items():
        agg = c.get("aggregation", {})
        for link, target in (("broader", c.get("broader")), ("replacedBy", c.get("replacedBy")),
                             ("numerator", agg.get("numerator")), ("denominator", agg.get("denominator"))):
            if target is not None and (target not in concepts or target == cid):
                errs.append(f"CATALOG: {cid}: {link} names {target}, which is not another concept")
            elif link in ("numerator", "denominator") and target and "unit" not in concepts[target]:
                errs.append(f"CATALOG: {cid}: {link} {target} is a group, not a measure")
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
    return errs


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
        reworded = sorted(k for k in (o.keys() | n.keys()) - {"revision", *IDENTITY} if o.get(k) != n.get(k))
        if n["revision"] < o["revision"] or (reworded and n["revision"] == o["revision"]):
            errs.append(f"T9 changed without a new revision: {cid} {', '.join(reworded) or 'revision went down'}")
    return errs


class ContractLinter:
    """Checks one valid OpenAPI document against one valid catalog.

    Why: T1 to T6 all need the same `$ref` resolution and the same field bindings.
    What: finds measures by schema, then checks the bindings and every example.
    Test: tests/test_lint.py, one test per fault.
    """

    def __init__(self, doc: Node, catalog: Node) -> None:
        self.doc = doc
        self.version: str = catalog["version"]
        self.concepts: Node = catalog["concepts"]
        self.errs: list[str] = []

    def run(self) -> list[str]:
        self.check_bindings()
        measured = 0
        for where, media in self.bodies():
            schema = media.get("schema", {})
            expected = self.reachable(schema, where, named=False, followed=True, seen=frozenset())
            if expected:
                measured += 1
                self.check_response(where, media, schema, expected)
        if not measured:
            self.errs.append("CONTRACT: no response carries a MetricValue, so there is nothing to check")
        return list(dict.fromkeys(self.errs))

    def resolve(self, node: Node) -> Node:
        """Follow local references to the node they name."""
        for _ in range(50):
            if "$ref" not in node:
                return node
            node = self.target(node["$ref"])
        raise InputError("$ref chain is circular")

    def target(self, ref: str) -> Node:
        if not ref.startswith("#/"):
            raise InputError(f"cannot check external $ref {ref}; bundle the contract into one file")
        found: Any = self.doc
        for part in ref[2:].split("/"):
            part = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(found, dict) or part not in found:
                raise InputError(f"$ref {ref} does not resolve")
            found = found[part]
        if not isinstance(found, dict):
            raise InputError(f"$ref {ref} is not an object")
        return found

    def bodies(self) -> Iterator[tuple[str, Node]]:
        """Every body the API sends: responses, and the requests of webhooks and callbacks."""
        yield from self.path_items(without_extensions(self.doc.get("paths", {})), sends_request=False)
        yield from self.path_items(self.doc.get("webhooks", {}), sends_request=True)

    def path_items(self, items: Node, *, sends_request: bool) -> Iterator[tuple[str, Node]]:
        for path, item in items.items():
            for method, op in self.resolve(item).items():
                if method not in METHODS:
                    continue
                name = op.get("operationId", f"{method} {path}")
                sent = dict(without_extensions(op.get("responses", {})))
                if sends_request and "requestBody" in op:
                    sent["request"] = op["requestBody"]
                for status, body in sent.items():
                    for media in self.resolve(body).get("content", {}).values():
                        yield f"{name} {status}", media
                for callback in op.get("callbacks", {}).values():
                    yield from self.path_items(without_extensions(self.resolve(callback)), sends_request=True)

    # --- bindings: T5 and T6 ---

    def check_bindings(self) -> None:
        bound: dict[str, str] = {}

        def walk(node: Any, where: str, names: bool = False) -> None:
            if isinstance(node, list):
                for i, x in enumerate(node):
                    walk(x, f"{where}/{i}")
            if not isinstance(node, dict):
                return
            if not names and (node.get("$ref") == METRIC or "x-concept" in node):
                self.check_binding(node, where)
            props = None if names else node.get("properties")
            for name, p in props.items() if isinstance(props, dict) else ():
                cid = p.get("x-concept") if isinstance(p, dict) else None
                if isinstance(cid, str) and bound.setdefault(name, cid) != cid:
                    self.errs.append(f"T5 one field name, two concepts: {name} means {bound[name]} and {cid}")
            for k, x in node.items():
                if names or k not in ("example", "examples"):
                    walk(x, f"{where}/{k}", names=not names and k in NAME_MAPS)

        walk({k: self.doc.get(k, {}) for k in ("components", "paths", "webhooks")}, "#")

    def check_binding(self, node: Node, where: str) -> None:
        cid = node.get("x-concept")
        is_metric = node.get("$ref") == METRIC
        if cid is None:
            self.errs.append(f"T6 unbound measure: {where} has no x-concept")
        elif not isinstance(cid, str) or cid not in self.concepts:
            self.errs.append(f"T6 unbound measure: {where} names {cid!r}, which is not in the catalog")
        elif is_metric and "unit" not in self.concepts[cid]:
            self.errs.append(f"T6 unbound measure: {where} names {cid}, which is a group, not a measure")
        elif not is_metric and "unit" in self.concepts[cid]:
            self.errs.append(f"CONTRACT: {where} binds the measure {cid} to a field that is not a direct "
                             f"$ref to MetricValue, so its state cannot be checked")

    def reachable(self, schema: Any, where: str, *, named: bool, followed: bool, seen: frozenset[str]) -> set[str]:
        """Concepts of the measures under a schema. Reports measures that `measures` would not find."""
        if not isinstance(schema, dict):
            return set()
        found: set[str] = set()
        ref = schema.get("$ref")
        if ref == METRIC:
            if not (named and followed):
                self.errs.append(f"CONTRACT: {where}: a MetricValue must be a named property reached through "
                                 "properties, items or allOf")
            return {str(schema.get("x-concept"))}
        if ref is not None and ref not in seen:
            if self.target(ref).get("$ref") == METRIC:
                self.errs.append(f"CONTRACT: {where}: {ref} is an alias of MetricValue; a measure must reference "
                                 "MetricValue directly")
            found |= self.reachable(self.target(ref), where, named=named, followed=followed, seen=seen | {ref})
        for key, sub in schema.items():
            if key == "properties":
                subs, name, follow = list(sub.values()), True, followed
            elif key == "items":
                subs, name, follow = [sub], False, followed
            elif key == "allOf":
                subs, name, follow = sub, False, followed
            elif key in UNFOLLOWED_LISTS:
                subs, name, follow = sub, False, False
            elif key in UNFOLLOWED_MAPS:
                subs, name, follow = list(sub.values()), False, False
            elif key in UNFOLLOWED:
                subs, name, follow = [sub], False, False
            else:
                continue
            for s in subs:
                found |= self.reachable(s, where, named=name, followed=follow, seen=seen)
        return found

    # --- examples: T1 to T4 ---

    def check_response(self, where: str, media: Node, schema: Node, expected: set[str]) -> None:
        examples = [media["example"]] if "example" in media else []
        for ex in media.get("examples", {}).values():
            ex = self.resolve(ex)
            if "value" not in ex:
                raise InputError(f"{where}: an example has no inline value")
            examples.append(ex["value"])
        if "None" in expected:
            self.errs.append(f"T6 unbound measure: {where} sends a measure that has no x-concept")
        used: set[str] = set()
        for example in examples:
            used |= self.check_example(where, schema, example)
        missing = expected - used - {"None"}
        if missing:
            self.errs.append(f"CONTRACT: {where}: no example shows {', '.join(sorted(missing))}")

    def check_example(self, where: str, schema: Node, example: Any) -> set[str]:
        rows: dict[str, dict[str, tuple[str, Any]]] = {}
        self.measures(schema, example, "$", rows)
        bad_values: set[str] = set()
        for at, fields in rows.items():
            for name, (_, value) in fields.items():
                if message := state_fault(value):
                    bad_values.add(f"{at}.{name}")
                    self.errs.append(f"T4 state and value disagree: {where} {at}.{name}: {message}")
        validator = Draft202012Validator({"allOf": [schema], "components": self.doc.get("components", {})},
                                         format_checker=FormatChecker(), registry=Registry())
        for e in validator.iter_errors(example):
            if not any(e.json_path == p or e.json_path.startswith(p + ".") for p in bad_values):
                self.errs.append(f"SCHEMA: {where} {e.json_path}: {e.message[:120]}")
        for at, fields in rows.items():
            self.check_ratios(f"{where} {at}", at, fields, bad_values)
        used = {cid for fields in rows.values() for cid, _ in fields.values() if cid in self.concepts}
        envelope = example if isinstance(example, dict) else {}  # a list has no place for them, so it fails
        self.check_semantics(where, envelope.get("semantics"), used)
        self.check_qualifiers(where, envelope.get("qualifiers"), used)
        return used

    def measures(self, schema: Node, value: Any, at: str, out: dict[str, dict[str, tuple[str, Any]]]) -> None:
        """Collect the measures of one example: object path -> field -> (concept, value)."""
        if "$ref" in schema:
            self.measures(self.target(schema["$ref"]), value, at, out)
        for sub in schema.get("allOf", []):
            self.measures(sub, value, at, out)
        if isinstance(value, dict):
            for name, p in schema.get("properties", {}).items():
                if name not in value or not isinstance(p, dict):
                    continue
                if p.get("$ref") == METRIC:
                    out.setdefault(at, {})[name] = (str(p.get("x-concept")), value[name])
                else:
                    self.measures(p, value[name], f"{at}.{name}", out)
        elif isinstance(value, list) and isinstance(schema.get("items"), dict):
            for i, item in enumerate(value):
                self.measures(schema["items"], item, f"{at}[{i}]", out)

    def check_ratios(self, where: str, at: str, fields: dict[str, tuple[str, Any]], bad: set[str]) -> None:
        by_concept: dict[str, str] = {}
        for name, (cid, _) in fields.items():
            if by_concept.setdefault(cid, name) != name and cid in self.concepts:
                self.errs.append(f"CONTRACT: {where}: {by_concept[cid]} and {name} both carry {cid}")
        for name, (cid, ratio) in fields.items():
            agg = self.concepts.get(cid, {}).get("aggregation", {})
            if agg.get("kind") != "ratio":
                continue
            parts = [by_concept.get(agg[k]) for k in ("numerator", "denominator")]
            if None in parts:
                self.errs.append(f"T2 ratio does not recompute: {where}.{name} is sent without both of its parts")
                continue
            if any(f"{at}.{f}" in bad for f in (name, *parts)):
                continue  # already reported as T4
            top, bottom = (fields[str(f)][1] for f in parts)
            allowed = ratio_states(top, bottom)
            if ratio["state"] not in allowed:
                self.errs.append(f"T3 state does not follow the parts: {where}.{name} is {ratio['state']}, "
                                 f"its parts allow {' or '.join(sorted(allowed))}")
            elif ratio["state"] == "present":
                want = top["value"] / bottom["value"]
                if abs(ratio["value"] - want) > TOLERANCE:
                    self.errs.append(f"T2 ratio does not recompute: {where}.{name} is {ratio['value']}, "
                                     f"{parts[0]} / {parts[1]} is {want:.4f}")

    def check_semantics(self, where: str, semantics: Any, used: set[str]) -> None:
        sent = semantics.get("concepts") if isinstance(semantics, dict) else None
        if not isinstance(sent, dict):
            self.errs.append(f"SEMANTICS: {where}: the response has no semantics.concepts")
            return
        if semantics.get("catalogVersion") != self.version:
            self.errs.append(f"SEMANTICS: {where}: catalogVersion is not {self.version}")
        for cid in sorted(used - sent.keys()):
            self.errs.append(f"SEMANTICS: {where}: {cid} is used but not defined")
        for cid in sorted(sent.keys() - used):
            self.errs.append(f"SEMANTICS: {where}: {cid} is defined but not used")
        for cid in sorted(used & sent.keys()):
            want = {k: v for k, v in self.concepts[cid].items() if k not in NOT_SENT}
            got = dict(sent[cid]) if isinstance(sent[cid], dict) else {}
            href = got.pop("href", None)
            differs = sorted(k for k in want.keys() | got.keys() if want.get(k) != got.get(k))
            if differs:
                self.errs.append(f"T1 definition differs from the catalog: {where} {cid}: {', '.join(differs)}")
            if not isinstance(href, str) or not href.endswith(f"/concepts/{cid}"):
                self.errs.append(f"SEMANTICS: {where}: {cid} has no href to its catalog entry")

    def check_qualifiers(self, where: str, sent: Any, used: set[str]) -> None:
        sent = sent if isinstance(sent, dict) else {}
        declared: set[str] = set()
        for cid in sorted(used):
            for name, rule in self.concepts[cid].get("qualifiers", {}).items():
                declared.add(name)
                if name not in sent:
                    self.errs.append(f"QUALIFIER: {where}: {name} is missing; {cid} needs it")
                elif "values" in rule and sent[name] not in rule["values"]:
                    self.errs.append(f"QUALIFIER: {where}: {name} is {sent[name]!r}; {cid} allows {rule['values']}")
                elif "code" in rule and sent[name] is not None and not re.fullmatch("[A-Z]{3}", str(sent[name])):
                    self.errs.append(f"QUALIFIER: {where}: {name} is {sent[name]!r}, not an ISO 4217 code or null")
        for name in sorted(sent.keys() - declared):
            self.errs.append(f"QUALIFIER: {where}: {name} is sent, but no concept in the response declares it")


def without_extensions(node: Node) -> Node:
    """Drop `x-` keys from an object whose other keys are paths, statuses or callback expressions."""
    return {k: v for k, v in node.items() if not k.startswith("x-")}


def refuse_refs(node: Any, where: str = "#") -> None:
    """Raise InputError on an external or dynamic reference. It must run before any library sees the contract."""
    if isinstance(node, dict):
        for key in REF_KEYS:
            ref = node.get(key)
            if isinstance(ref, str) and not ref.startswith("#"):
                raise InputError(f"{where}: external {key} {ref!r} is not followed; bundle the contract into one file")
            if isinstance(ref, str) and key != "$ref":
                raise InputError(f"{where}: {key} is refused; use $ref")
        for key, sub in node.items():
            refuse_refs(sub, f"{where}/{key}")
    elif isinstance(node, list):
        for i, sub in enumerate(node):
            refuse_refs(sub, f"{where}/{i}")


def openapi_fault(contract: Node) -> str | None:
    """Say why the contract is not valid OpenAPI, or None."""
    if isinstance(contract.get("paths"), dict):  # the validator fails on `x-` keys here, which OpenAPI allows
        contract = contract | {"paths": without_extensions(contract["paths"])}
    try:
        # No handlers: the validator cannot fetch a URL or read a file.
        get_validator_cls(contract)(SchemaPath.from_dict(contract, handlers={})).validate()
    except Exception as e:  # noqa: BLE001 - any validator failure means the contract is not usable
        return f"OPENAPI: {type(e).__name__}: {(str(e).splitlines() or ['no message'])[0]}"
    return None


def state_fault(value: Any) -> str | None:
    """Say why a MetricValue is not a legal state and value pair, or None."""
    if not isinstance(value, dict) or "state" not in value or "value" not in value:
        return "state or value is missing"
    state, number = value["state"], value["value"]
    if not isinstance(state, str) or state not in STATES:
        return f"unknown state {state!r}"
    if state != "present":
        return None if number is None else f"{state} with the value {number!r}"
    if isinstance(number, bool) or not isinstance(number, int | float):
        return f"present with the value {number!r}"
    try:
        finite = math.isfinite(number)
    except OverflowError:
        finite = False
    return None if finite else "present with a value that is not a finite number"


def ratio_states(top: Node, bottom: Node) -> set[str]:
    """States a ratio may have, given its two parts. `unavailable` is legal whenever the ratio has no value."""
    states = {top["state"], bottom["state"]}
    if states == {"present"}:
        return {"present"} if bottom["value"] != 0 else {"not_applicable", "unavailable"}
    if "not_captured" in states:
        return {"not_captured", "unavailable"}
    return {"unavailable"} if "unavailable" in states else {"not_applicable", "unavailable"}


def lint(contract: Node, catalog: Node, released: Node | None) -> list[str]:
    """Return every fault found; an empty list means clean."""
    old = [released] if released is not None else []
    if errs := check_shape(catalog) + [f"released {e}" for o in old for e in check_shape(o)]:
        return errs
    compat = [e for o in old for e in check_compat(catalog, o)]
    if errs := check_catalog(catalog) + [f"released {e}" for o in old for e in check_catalog(o)]:
        return errs + compat
    version = contract.get("openapi")
    if not isinstance(version, str) or not re.fullmatch(r"3\.1\.[0-9]+", version):
        raise InputError(f"OpenAPI version {version!r} is refused; the linter accepts 3.1.x only")
    refuse_refs(contract)
    if fault := openapi_fault(contract):
        return [fault]
    return ContractLinter(contract, catalog).run() + compat


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint an OpenAPI contract against a concept catalog.")
    parser.add_argument("contract", type=Path)
    parser.add_argument("catalog", type=Path)
    baseline = parser.add_mutually_exclusive_group(required=True)
    baseline.add_argument("--released", type=Path, help="last released catalog; runs T7 to T9")
    baseline.add_argument("--unreleased", action="store_true", help="no catalog is released yet; T7 to T9 do not apply")
    args = parser.parse_args()
    try:
        released = load(args.released) if args.released else None
        errs = lint(load(args.contract), load(args.catalog), released)
    except (InputError, RecursionError) as e:
        print(f"INPUT: {e}")
        return 2
    except Exception as e:  # noqa: BLE001 - an input the linter cannot handle must fail, without a traceback
        print(f"INPUT: cannot check this input: {type(e).__name__}")
        return 2
    if errs:
        print("\n".join(errs))
        print(f"FAILED: {len(errs)} fault(s)")
        return 1
    print(f"OK: contract and catalog are clean; checked {'T1 to T9' if released else 'T1 to T6 (no released catalog)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
