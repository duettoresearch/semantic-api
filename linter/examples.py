"""T1 to T4: check every example of one body against its schema and the catalog."""

import re
from collections.abc import Iterator
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry

from linter.accepted import METRIC
from linter.inputs import InputError, Node
from linter.states import ratio_states, state_fault

TOLERANCE = 0.005 + 1e-9  # a ratio may be rounded to cents
NOT_SENT = {"qualifiers", "source"}  # catalog attributes a response leaves out


def target(doc: Node, ref: str) -> Node:
    """The schema a reference names. The walk has already refused every other reference."""
    found: Any = doc
    for part in ref[2:].split("/"):
        found = found[int(part)] if isinstance(found, list) else found[part.replace("~1", "/").replace("~0", "~")]
    return found


Path = tuple[str | int, ...]  # names and list positions below the example; a name may contain any text
Rows = dict[Path, dict[str, tuple[str, Any]]]  # path of an object -> field -> (concept, value)
ITEM = -1  # stands for every position of a list


def show(path: Path) -> str:
    """A path as text, for messages only."""
    return "$" + "".join("[]" if p == ITEM else f"[{p}]" if isinstance(p, int) else f".{p}" for p in path)


def stray_values(value: Any, at: Path, declared: set[Path]) -> Iterator[Path]:
    """Places in example data that look like a measure and are not one of the declared measures."""
    if isinstance(value, dict):
        if {"state", "value"} <= value.keys() and at not in declared:
            yield at
        for name, x in value.items():
            yield from stray_values(x, (*at, name), declared)
    elif isinstance(value, list):
        for i, x in enumerate(value):
            yield from stray_values(x, (*at, i), declared)


class ExampleChecks:
    """Checks the examples of bodies, and adds each fault to `errs`."""

    def __init__(self, doc: Node, catalog: Node, errs: list[str]) -> None:
        self.doc = doc
        self.version: str = catalog["version"]
        self.concepts: Node = catalog["concepts"]
        self.errs = errs

    def check_response(self, where: str, media: Node, schema: Node, expected: set[tuple[Path, str]]) -> None:
        """`expected` holds the place and the concept of every measure field under the schema."""
        examples = [media["example"]] if "example" in media else []
        for ex in media.get("examples", {}).values():
            if "value" not in ex:
                raise InputError(f"{where}: an example has no inline value")
            examples.append(ex["value"])
        if any(cid == "None" for _, cid in expected):
            self.errs.append(f"T6 unbound measure: {where} sends a measure that has no x-concept")
        shown: set[Path] = set()
        for example in examples:
            shown |= self.check_example(where, schema, example)
        missing = sorted(f"{show(place)} ({cid})" for place, cid in expected if place not in shown and cid != "None")
        if missing:
            self.errs.append(f"CONTRACT: {where}: no example shows {', '.join(missing)}")

    def check_example(self, where: str, schema: Node, example: Any) -> set[Path]:
        """Return the place of every measure field that the example shows."""
        rows: Rows = {}
        self.measures(schema, example, (), rows)
        bad_values: set[Path] = set()
        for at, fields in rows.items():
            for name, (_, value) in fields.items():
                if message := state_fault(value):
                    bad_values.add((*at, name))
                    self.errs.append(f"T4 state and value disagree: {where} {show((*at, name))}: {message}")
        self.errs += [f"CONTRACT: {where} {show(at)}: a state and a value that no measure field of the schema "
                      "declares" for at in stray_values(example, (), {(*at, name) for at in rows for name in rows[at]})]
        validator = Draft202012Validator({"allOf": [schema], "components": self.doc.get("components", {})},
                                         format_checker=FormatChecker(), registry=Registry())
        for e in validator.iter_errors(example):
            if not any(tuple(e.absolute_path)[:len(p)] == p for p in bad_values):
                self.errs.append(f"SCHEMA: {where} {e.json_path}: {e.message[:120]}")
        for at, fields in rows.items():
            self.check_ratios(f"{where} {show(at)}", at, fields, bad_values)
        used = {cid for fields in rows.values() for cid, _ in fields.values() if cid in self.concepts}
        envelope = example if isinstance(example, dict) else {}  # a list has no place for them, so it fails
        self.check_semantics(where, envelope.get("semantics"), used)
        self.check_qualifiers(where, envelope.get("qualifiers"), used)
        return {(*(ITEM if isinstance(p, int) else p for p in at), name) for at in rows for name in rows[at]}

    def measures(self, schema: Node, value: Any, at: Path, out: Rows) -> None:
        """Collect the measures of one example."""
        if "$ref" in schema:
            self.measures(target(self.doc, schema["$ref"]), value, at, out)
        for sub in schema.get("allOf", []):
            self.measures(sub, value, at, out)
        if isinstance(value, dict):
            for name, p in schema.get("properties", {}).items():
                if name not in value or not isinstance(p, dict):
                    continue
                if p.get("$ref") == METRIC:
                    out.setdefault(at, {})[name] = (str(p.get("x-concept")), value[name])
                else:
                    self.measures(p, value[name], (*at, name), out)
        elif isinstance(value, list) and isinstance(schema.get("items"), dict):
            for i, item in enumerate(value):
                self.measures(schema["items"], item, (*at, i), out)

    def check_ratios(self, where: str, at: Path, fields: dict[str, tuple[str, Any]], bad: set[Path]) -> None:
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
            if any((*at, str(f)) in bad for f in (name, *parts)):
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
