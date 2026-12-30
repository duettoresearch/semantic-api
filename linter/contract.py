"""Check one OpenAPI contract against one valid catalog: the version, the walk, bindings and bodies."""

import re
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema_path import SchemaPath
from openapi_spec_validator.shortcuts import get_validator_cls

from linter.accepted import DATA, METRIC, METRIC_FORM, OBJECTS
from linter.action_rules import check_actions
from linter.catalog import needs_measures
from linter.examples import ITEM, ExampleChecks, Path, show, stray_values, target
from linter.inputs import InputError, Node, escape
from linter.walk import Walk

REF_KEYS = ("$ref", "$dynamicRef", "$recursiveRef")
DATA_KEYWORDS = [k for k, kind in OBJECTS["schema"].items() if kind == DATA]


def check_contract(doc: Node, catalog: Node) -> list[str]:
    """Return every fault in the contract. Raise InputError when it uses anything that is not accepted."""
    version = doc.get("openapi")
    if not isinstance(version, str) or not re.fullmatch(r"3\.1\.[0-9]+", version):
        raise InputError(f"OpenAPI version {version!r} is refused; the linter accepts 3.1.x only")
    refuse_refs(doc)
    walk = Walk(doc).run()
    if fault := openapi_fault(doc):
        return [fault]
    if faults := schema_faults(walk.schemas):
        return faults
    return ContractLinter(walk, catalog).run() + check_actions(doc, catalog)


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
        contract = contract | {"paths": {k: v for k, v in contract["paths"].items() if not k.startswith("x-")}}
    try:
        # No handlers: the validator cannot fetch a URL or read a file.
        get_validator_cls(contract)(SchemaPath.from_dict(contract, handlers={})).validate()
    except Exception as e:  # noqa: BLE001 - any validator failure means the contract is not usable
        return f"OPENAPI: {type(e).__name__}: {(str(e).splitlines() or ['no message'])[0]}"
    return None


def schema_faults(schemas: dict[str, Node]) -> list[str]:
    """Keywords with a value that JSON Schema does not allow, in every schema that the walk found.

    The OpenAPI validator reads only some of the schemas. The walk finds all of them.
    """
    checker = Draft202012Validator(Draft202012Validator.META_SCHEMA, format_checker=FormatChecker())
    found: dict[str, str] = {}  # a nested schema is found more than once
    for at, schema in schemas.items():
        for e in checker.iter_errors(schema):
            found.setdefault("/".join([at, *(escape(str(p)) for p in e.absolute_path)]), e.message)
    return [f"SCHEMA: {at}: {message[:120]}" for at, message in found.items()]


def without_words(node: Any) -> Any:
    """A definition without its titles and descriptions. The walk refuses a MetricValue property with such a name."""
    if isinstance(node, dict):
        return {k: without_words(x) for k, x in node.items() if k not in ("title", "description")}
    return [without_words(x) for x in node] if isinstance(node, list) else node


class ContractLinter:
    """Checks what the walk collected against the catalog.

    Why: T1 to T6 all need the same list of schemas and bodies, so that no place is left out.
    What: checks the binding of every schema, then the examples of every body; elsewhere a measure is a fault.
    Test: tests/test_lint.py, one test per fault; tests/test_accept_list.py, one test per location.
    """

    def __init__(self, walk: Walk, catalog: Node) -> None:
        self.walk = walk
        self.catalog = catalog
        self.concepts: Node = catalog["concepts"]
        self.errs: list[str] = []
        self.examples = ExampleChecks(walk.doc, catalog, self.errs)

    def run(self) -> list[str]:
        self.check_schemas()
        self.check_other_places()
        sent = False
        for body in self.walk.bodies:
            expected = self.reachable(body.media["schema"], body.label)
            if expected:
                sent = sent or body.sent
                self.examples.check_response(body.label, body.media, body.media["schema"], expected)
            else:
                named = [ex.get("value") for ex in body.media.get("examples", {}).values()]
                self.check_data(body.label, [body.media.get("example"), *named])
        if not sent and needs_measures(self.catalog):
            self.errs.append("CONTRACT: no response carries a MetricValue, so there is nothing to check")
        return list(dict.fromkeys(self.errs))

    def check_schemas(self) -> None:
        """T5 and T6, and the places in a schema where a measure cannot be checked."""
        bound: dict[str, str] = {}
        for at, schema in self.walk.schemas.items():
            if at == METRIC:
                if without_words(schema) != METRIC_FORM:
                    self.errs.append(f"CONTRACT: {at}: this definition is refused; only the form in the README is "
                                     "accepted, and only its titles and descriptions may differ")
                continue
            if schema.get("$ref") == METRIC or "x-concept" in schema:
                self.check_binding(schema, at)
            for name, p in schema.get("properties", {}).items():
                cid = p.get("x-concept")
                if isinstance(cid, str) and bound.setdefault(name, cid) != cid:
                    self.errs.append(f"T5 one field name, two concepts: {name} means {bound[name]} and {cid}")
            if {"state", "value"} <= schema.get("properties", {}).keys():
                self.errs.append(f"CONTRACT: {at} copies the shape of MetricValue; use a direct $ref to it")
            for keyword in DATA_KEYWORDS:
                if keyword in schema and self.reachable(schema, at):
                    self.errs.append(f"CONTRACT: {at}/{keyword}: data in a schema that holds a measure is not "
                                     "checked; put it in the example of a body")
            if at.startswith("#/components/schemas/") and at.count("/") == 3:
                self.reachable(schema, at)

    def check_other_places(self) -> None:
        for at, schema in self.walk.carriers:
            if self.reachable(schema, at):
                self.errs.append(f"CONTRACT: {at}: a parameter or header cannot carry a measure; "
                                 "it has no place for semantics")
        for at, data in self.walk.data:
            self.check_data(at, data)

    def check_data(self, where: str, data: Any) -> None:
        for at in stray_values(data, (), set()):
            self.errs.append(f"CONTRACT: {where} {show(at)}: a state and a value that no measure field of the schema "
                             "declares")

    def check_binding(self, node: Node, where: str) -> None:
        cid = node.get("x-concept")
        is_metric = node.get("$ref") == METRIC
        if cid is None:
            self.errs.append(f"T6 unbound measure: {where} has no x-concept")
        elif not isinstance(cid, str) or cid not in self.concepts:
            self.errs.append(f"T6 unbound measure: {where} names {cid!r}, which is not in the catalog")
        elif is_metric and "unit" not in self.concepts[cid]:
            self.errs.append(f"T6 unbound measure: {where} names {cid}, which is {'an action' if 'action' in self.concepts[cid] else 'a group'}, "
                             "not a measure")
        elif not is_metric and "unit" in self.concepts[cid]:
            self.errs.append(f"CONTRACT: {where} binds the measure {cid} to a field that is not a direct "
                             f"$ref to MetricValue, so its state cannot be checked")

    def reachable(self, schema: Node, where: str, *, named: bool = False, followed: bool = True,
                  seen: frozenset[str] = frozenset(), place: Path = ()) -> set[tuple[Path, str]]:
        """Place and concept of each measure field under a schema. Reports those the example checks would not find."""
        ref = schema.get("$ref")
        if ref == METRIC:
            if not (named and followed):
                self.errs.append(f"CONTRACT: {where}: a MetricValue must be a named property reached through "
                                 "properties, items or allOf")
            return {(place, str(schema.get("x-concept")))}
        found: set[tuple[Path, str]] = set()
        if ref is not None and ref not in seen:
            aimed = target(self.walk.doc, ref)
            if aimed.get("$ref") == METRIC:
                self.errs.append(f"CONTRACT: {where}: {ref} is an alias of MetricValue; a measure must reference "
                                 "MetricValue directly")
            found |= self.reachable(aimed, where, named=named, followed=followed, seen=seen | {ref},
                                    place=place)
        # (schema, its place, is it a named property, do the example checks follow it)
        subs = [(s, (*place, name), True, followed) for name, s in schema.get("properties", {}).items()]
        subs += [(schema.get("items"), (*place, ITEM), False, followed)]
        subs += [(s, place, False, followed) for s in schema.get("allOf", [])]
        subs += [(s, place, False, False) for s in [schema.get("additionalProperties"), *schema.get("oneOf", [])]]
        for sub, below, is_named, follow in subs:
            if isinstance(sub, dict):
                found |= self.reachable(sub, where, named=is_named, followed=follow, seen=seen, place=below)
        return found
