"""Review round 4: recursive schemas with a measure, and the one form of MetricValue (ar-Tkz@1223)."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from test_accept_list import MARKET, assert_refused
from test_lint import ROOT, Node, example, lint_planted, schema

from linter.states import STATES, state_fault

SCHEMAS = "#/components/schemas"
NODE: Node = {"$ref": f"{SCHEMAS}/Node"}
OTHER: Node = {"$ref": f"{SCHEMAS}/Other"}


# --- A. recursive schemas ---

def fields(**properties: Node) -> Node:
    return {"type": "object", "properties": properties}


def plant_tree(schemas: Node) -> Callable[[Node, Node], None]:
    """Add the schemas, and one level of `Node` to the market response."""
    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"] |= json.loads(json.dumps(schemas))
        schema(c, "MarketSummary")["allOf"][1]["properties"]["tree"] = NODE
        sent = example(c, "/market/summary")
        sent["tree"] = {k: sent[k] for k in ("marketRevpar", "propertyRevenue", "propertyCapacity")}
    return plant


PARTS = {"marketRevpar": MARKET} | {
    name: MARKET | {"x-concept": f"hotel.market.{concept}"}
    for name, concept in (("propertyRevenue", "property_revenue"), ("propertyCapacity", "property_capacity"))}


@pytest.mark.parametrize(("schemas", "closing"), [
    ({"Node": fields(**PARTS, child=NODE)}, {"Node/properties/child": "Node"}),
    ({"Node": fields(**PARTS, kids={"type": "array", "items": NODE})}, {"Node/properties/kids/items": "Node"}),
    ({"Node": fields(**PARTS, other=OTHER), "Other": fields(node=NODE)},
     {"Node/properties/other": "Other", "Other/properties/node": "Node"}),
    ({"Node": {"allOf": [fields(**PARTS), fields(child=NODE)]}}, {"Node/allOf/1/properties/child": "Node"}),
    ({"Node": {"allOf": [fields(**PARTS), NODE]}}, {"Node/allOf/1": "Node"}),
    ({"Node": fields(child=NODE, below=OTHER), "Other": fields(**PARTS)}, {"Node/properties/child": "Node"}),
], ids=["direct", "through items", "indirect", "property in allOf", "allOf itself", "measure below the cycle"])
def test_recursive_schema_with_a_measure_is_refused(tmp_path: Path, schemas: Node, closing: dict[str, str]) -> None:
    assert_refused(lint_planted(tmp_path, plant_tree(schemas)), *(
        f"{SCHEMAS}/{at}: $ref '{SCHEMAS}/{name}' is refused; it makes a schema that refers to itself and holds a "
        "measure" for at, name in closing.items()))


@pytest.mark.parametrize("schemas", [
    {"Node": fields(name={"type": "string"}, child=NODE)},
    {"Node": fields(kids={"type": "array", "items": NODE})},
    {"Node": fields(other=OTHER), "Other": fields(node=NODE)},
], ids=["direct", "through items", "indirect"])
def test_recursive_schema_without_a_measure_is_accepted(tmp_path: Path, schemas: Node) -> None:
    def plant(c: Node, k: Node) -> None:
        plant_tree(schemas)(c, k)
        example(c, "/market/summary")["tree"] = {"child": {"child": {}}}
    assert lint_planted(tmp_path, plant)[0] == 0


# --- B. the one form of MetricValue ---

def _reason_branch(m: Node) -> None:
    withheld = {"state": {"const": "present"}, "value": {"type": "null"}}
    m["oneOf"].append({"required": ["reason"], "properties": withheld})


def _state_if_reason(m: Node) -> None:
    m["properties"]["state"]["enum"].append("zero")
    m["oneOf"].append({"required": ["reason"], "properties": {"state": {"const": "zero"}}})


def _drop(*path: Any) -> Callable[[Node], None]:
    def change(m: Any) -> None:
        for part in path[:-1]:
            m = m[part]
        del m[path[-1]]
    return change


@pytest.mark.parametrize("change", [
    _reason_branch, _state_if_reason,
    lambda m: m["properties"]["state"]["enum"].append("zero"),
    lambda m: m.update(additionalProperties=False),
    lambda m: m.update(deprecated=True),
    _drop("type"), _drop("required"), _drop("oneOf"), _drop("oneOf", 1), _drop("properties", "reason"),
    _drop("properties", "value", "type"), _drop("properties", "state", "enum"),
], ids=["extra branch with a reason", "extra state with a reason", "extra state", "additionalProperties", "deprecated",
        "no type", "no required", "no oneOf", "one branch", "no reason", "no value type", "no state enum"])
def test_other_forms_of_metric_value_are_refused(tmp_path: Path, change: Callable[[Node], None]) -> None:
    status, out = lint_planted(tmp_path, lambda c, _: change(schema(c, "MetricValue")))
    assert status == 1, out  # some of these also make the examples wrong
    assert out[0].startswith(f"CONTRACT: {SCHEMAS}/MetricValue: this definition is refused"), out


def test_titles_and_descriptions_of_metric_value_may_differ(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        metric = schema(c, "MetricValue")
        metric.pop("description")
        for part in (metric, *metric["properties"].values(), *metric["oneOf"]):
            part.update(title="Other title", description="Other words")
    assert lint_planted(tmp_path, plant)[0] == 0


def test_the_accepted_form_agrees_with_the_readme_and_the_states() -> None:
    from linter.accepted import METRIC_FORM  # here, so the other tests also run on an older linter

    text = (ROOT / "README.md").read_text().split("### The accepted MetricValue")[1]
    assert yaml.safe_load(text.split("```yaml")[1].split("```")[0]) == {"MetricValue": METRIC_FORM}
    assert set(METRIC_FORM["properties"]["state"]["enum"]) == STATES
    present, missing = (branch["properties"]["state"] for branch in METRIC_FORM["oneOf"])
    assert state_fault({"state": present["const"], "value": 0}) is None
    assert all(state_fault({"state": s, "value": None}) is None for s in missing["enum"])
