"""Review round 3: field coverage, merge keys, schema values, MetricValue, dotted names (ar-Tkz@1223)."""

import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from test_accept_list import MARKET, WRONG, operation
from test_lint import CATALOG, CONTRACT, Node, example, lint_planted, run, schema, unshared
from test_refusals import GET, at, full_contract

from linter.contract import check_contract

METRIC = "#/components/schemas/MetricValue"


def market(c: Node) -> Node:
    return schema(c, "MarketSummary")["allOf"][1]["properties"]


# --- 1. every measure field must be shown, not only its concept ---

def _in_empty_rows(c: Node) -> None:
    market(c)["rows"] = {"type": "array", "items": {"type": "object", "properties": {"marketRevpar": MARKET}}}
    example(c, "/market/summary")["rows"] = []


def _in_same_object(c: Node) -> None:
    market(c)["otherRevpar"] = MARKET


def _in_left_out_object(c: Node) -> None:
    market(c)["prior"] = {"type": "object", "properties": {"marketRevpar": MARKET}}


def _in_component_used_twice(c: Node) -> None:
    c["components"]["schemas"]["Part"] = {"type": "object", "properties": {"marketRevpar": MARKET}}
    market(c)["prior"] = {"$ref": "#/components/schemas/Part"}


@pytest.mark.parametrize(("plant", "place"), [
    (_in_empty_rows, "$.rows[].marketRevpar"), (_in_same_object, "$.otherRevpar"),
    (_in_left_out_object, "$.prior.marketRevpar"), (_in_component_used_twice, "$.prior.marketRevpar")])
def test_field_that_no_example_shows(tmp_path: Path, plant: Callable[[Node], None], place: str) -> None:
    status, out = lint_planted(tmp_path, lambda c, _: plant(c))
    assert (status, len(out)) == (1, 2), out
    assert out[0] == f"CONTRACT: getMarketSummary 200: no example shows {place} (hotel.market.revpar)", out


# --- 2. merge keys ---

VALUE = "marketRevpar: {state: present, value: 80}"


def lint_text(tmp_path: Path, new: str) -> tuple[int, list[str]]:
    text = CONTRACT.read_text()
    assert text.count(VALUE) == 1
    changed = tmp_path / "contract.yaml"
    changed.write_text(text.replace(VALUE, new))
    return run(changed, CATALOG, "--unreleased")


@pytest.mark.parametrize(("new", "message"), [
    ("<<: {marketRevpar: {state: present, value: 1}, marketRevpar: {state: present, value: 80}}", "duplicate key"),
    ("marketRevpar: {<<: {1: 2, value: 80}, state: present}", "quote it"),
    ("marketRevpar: {<<: [{state: present}, {value: 1, value: 80}]}", "duplicate key"),
    ("marketRevpar: {<<: {<<: {value: 1, value: 80}}, state: present}", "duplicate key"),
    ("marketRevpar: {<<: {value: 80}, <<: {value: 1, state: present}}", "duplicate key"),
], ids=["duplicate", "not text", "in a list", "nested", "two merge keys"])
def test_bad_keys_inside_a_merge_key(tmp_path: Path, new: str, message: str) -> None:
    status, out = lint_text(tmp_path, new)
    assert (status, len(out)) == (2, 1), out
    assert out[0].startswith("INPUT:") and message in out[0], out


def test_a_correct_merge_key_still_works(tmp_path: Path) -> None:
    new = "marketRevpar: &m {<<: &b {state: present, value: 1}, value: 80}"
    assert lint_text(tmp_path, new)[0] == 0


# --- 3. keyword values in every schema ---

PAGE = "content/application~1json/schema"
SCHEMA_PLACES = {
    "response": f"{GET}/responses/200/{PAGE}", "header": f"{GET}/responses/200/headers/X-Page/schema",
    "parameter": f"{GET}/parameters/0/schema", "request body": f"{GET}/requestBody/{PAGE}",
    "webhook": f"#/webhooks/nightly/post/requestBody/{PAGE}",
    "webhook response": f"#/webhooks/nightly/post/responses/200/{PAGE}",
    "callback": f"{GET}/callbacks/done/{{$url}}/post/requestBody/{PAGE}",
    "callback response": f"{GET}/callbacks/done/{{$url}}/post/responses/200/{PAGE}",
    "component schema": "#/components/schemas/Concept/properties/label",
    "component response": f"#/components/responses/Error/{PAGE}",
    "unused component response": f"#/components/responses/Spare/{PAGE}",
    "component parameter": "#/components/parameters/Page/schema",
    "unused component parameter": "#/components/parameters/Spare/schema",
    "component header": "#/components/headers/Page/schema",
    "component request body": f"#/components/requestBodies/Ask/{PAGE}",
}


def contract_with_bodies() -> Node:
    c = full_contract()
    body = {"content": {"application/json": {"schema": {"type": "string"}}}}
    for hook in (c["webhooks"]["nightly"]["post"], operation(c)["callbacks"]["done"]["{$url}"]["post"]):
        hook["requestBody"] = copy.deepcopy(body)
        hook["responses"]["200"] = {"description": "OK"} | copy.deepcopy(body)
    for section, name in (("responses", "Error"), ("parameters", "Page")):
        c["components"][section]["Spare"] = copy.deepcopy(c["components"][section][name])
    return c


@pytest.mark.parametrize("place", SCHEMA_PLACES.values(), ids=SCHEMA_PLACES.keys())
@pytest.mark.parametrize(("keyword", "value"), [("type", "numbr"), ("required", "label"), ("pattern", "[")])
def test_bad_keyword_value_in_every_schema(place: str, keyword: str, value: str) -> None:
    contract = contract_with_bodies()
    assert check_contract(contract, unshared(CATALOG)) == []
    at(contract, place)[keyword] = value
    found = check_contract(contract, unshared(CATALOG))
    assert len(found) == 1 and found[0].startswith(("SCHEMA:", "OPENAPI:")), found
    assert repr(value) in found[0], found


# --- 4. the definition of MetricValue ---

def _state(rule: Node) -> Callable[[Node], object]:
    return lambda m: (m.pop("oneOf"), m["properties"].update(state=rule))


@pytest.mark.parametrize("weaken", [
    lambda m: m.clear(),
    lambda m: (m.pop("oneOf"), m.pop("required"), m["properties"].update(state={"type": "string"}, value={})),
    _state({"type": "string", "enum": ["present", "zero", "unavailable", "not_captured", "not_applicable"]}),
    lambda m: m.pop("oneOf"),
    lambda m: m.pop("required"),
    lambda m: m["oneOf"][1]["properties"].pop("value"),
], ids=["empty", "no enum, no required", "extra state", "no state and value rules", "nothing required",
        "missing state with a value"])
def test_weak_metric_value_definition(tmp_path: Path, weaken: Callable[[Node], object]) -> None:
    status, out = lint_planted(tmp_path, lambda c, _: weaken(schema(c, "MetricValue")))
    assert status == 1, out
    assert any(line.startswith(f"CONTRACT: {METRIC}: this definition is refused") for line in out), out


@pytest.mark.parametrize("change", [
    lambda m: m["properties"]["value"].update(type=["integer", "null"]),
    lambda m: m["properties"]["value"].update(enum=[0, 80, 100, 8000, None]),
    lambda m: m["required"].append("reason"),
    lambda m: m["oneOf"][0]["properties"]["state"].update(const="measured"),
])
def test_definition_that_forbids_a_legal_value(change: Callable[[Node], object]) -> None:
    contract: Any = unshared(CONTRACT)
    change(schema(contract, "MetricValue"))
    found = check_contract(contract, unshared(CATALOG))
    assert any(line.startswith(f"CONTRACT: {METRIC}: this definition is refused") for line in found), found


# --- 5. names with dots ---

def test_dotted_name_cannot_hide_an_undeclared_field(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        fields, sent = market(c), example(c, "/market/summary")
        schema(c, "MarketSummary")["allOf"][1]["required"] = []
        fields["d.marketRevpar"], sent["d.marketRevpar"] = fields.pop("marketRevpar"), sent.pop("marketRevpar")
        sent["d"] = {"marketRevpar": WRONG}
    status, out = lint_planted(tmp_path, plant)
    assert (status, len(out)) == (1, 2), out
    assert "$.d.marketRevpar: a state and a value that no measure field" in out[0], out


def test_dotted_name_cannot_hide_a_schema_fault(tmp_path: Path) -> None:
    """A bad measure in the field `d.x` must not silence the schema fault at `y` in `x` in `d`."""
    def plant(c: Node, _: Node) -> None:
        fields, sent = market(c), example(c, "/market/summary")
        inner = {"type": "object", "properties": {"y": {"type": "string"}}}
        fields["d"], sent["d"] = {"type": "object", "properties": {"x": inner}}, {"x": {"y": 5}}
        fields["d.x"], sent["d.x"] = MARKET, {"state": "zero", "value": 1}
    status, out = lint_planted(tmp_path, plant)
    assert status == 1 and any(line.startswith("SCHEMA: getMarketSummary 200") and "5 is not of type" in line
                               for line in out), out
