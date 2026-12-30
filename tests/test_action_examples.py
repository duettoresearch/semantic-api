"""The command on the clean examples with actions, and its three exit statuses."""

import json
from pathlib import Path

import pytest
from test_bindings import CATALOG, CONTRACT, LOAN, RETURN, Node, library, op
from test_lint import ROOT, run

from lint import lint
from linter.accepted import METRIC_FORM
from linter.inputs import load
from linter.operations import operations, resolve

RMS, RMS_CATALOG = ROOT / "tests/fixtures/rms-openapi.yaml", ROOT / "catalog/rms.yaml"
EXAMPLES = [(CONTRACT, CATALOG), (RMS, RMS_CATALOG)]


@pytest.mark.parametrize(("contract", "catalog"), EXAMPLES)
def test_the_example_passes(contract: Path, catalog: Path) -> None:
    clean = "OK: contract and catalog are clean; checked T1 to"
    assert run(contract, catalog, "--unreleased") == (0, [f"{clean} T6 and A1 to A25 (no released catalog)"])
    assert run(contract, catalog, "--released", catalog) == (0, [f"{clean} T9 and A1 to A26"])


def test_a_broken_rule_and_a_refused_form_have_their_own_exit_status(tmp_path: Path) -> None:
    contract, _ = library()
    file = tmp_path / "openapi.json"
    del op(contract, LOAN, "options")["x-action"]
    file.write_text(json.dumps(contract))
    status, out = run(file, CATALOG, "--unreleased")
    assert (status, len(out)) == (1, 2) and out[0].startswith("A3 "), out
    op(contract, RETURN)["x-action"]["async"] = True
    file.write_text(json.dumps(contract))
    status, out = run(file, CATALOG, "--unreleased")
    assert (status, len(out)) == (2, 1) and out[0].startswith("INPUT: A2 #/paths/"), out


# --- a home read that also returns a measure ---

def with_measure() -> tuple[Node, Node]:
    """The library, with the number of renewals beside the loan and its available actions."""
    contract, catalog = library()
    measure = {"revision": 1, "label": "Renewals", "definition": "Renewals of one loan.", "broader": "library.loan",
               "unit": {"kind": "count", "code": "renewal"}, "aggregation": {"kind": "sum", "sumOver": ["loan"]}}
    catalog |= {"dimensions": ["loan"], "datasets": ["main"], "units": {"renewal": {"sumOverOnly": ["loan"]}}}
    catalog["concepts"]["library.renewals"] = measure | {"qualifiers": {}, "source": "synthetic"}
    contract["components"]["schemas"] |= {"MetricValue": METRIC_FORM, "Renewals": {"type": "object", "properties": {
        "renewals": {"$ref": "#/components/schemas/MetricValue", "x-concept": "library.renewals"}}}}
    body = op(contract, LOAN, "get")["responses"]["200"]["content"]["application/json"]
    body["schema"]["allOf"].append({"$ref": "#/components/schemas/Renewals"})
    body["example"] |= {"renewals": {"state": "present", "value": 2}, "semantics": {
        "catalogVersion": "0.1.0", "concepts": {
            "library.renewals": measure | {"href": "/concepts/library.renewals"}}}}
    return contract, catalog


def test_measures_and_actions_in_one_response() -> None:
    contract, catalog = with_measure()
    assert lint(contract, catalog, None) == []
    example = op(contract, LOAN, "get")["responses"]["200"]["content"]["application/json"]["example"]
    example["renewals"]["value"] = None
    faults = lint(contract, catalog, None)
    assert len(faults) == 1 and faults[0].startswith("T4 "), faults


def test_actions_do_not_excuse_a_measure_sent_as_a_plain_number() -> None:
    contract, catalog = with_measure()
    contract["components"]["schemas"]["Renewals"]["properties"]["renewals"] = {"type": "integer"}
    body = op(contract, LOAN, "get")["responses"]["200"]["content"]["application/json"]
    body["example"]["renewals"] = 2
    faults = lint(contract, catalog, None)
    assert faults == ["CONTRACT: no response carries a MetricValue, so there is nothing to check"]


# --- what the RMS example must show ---

RATE, FORECAST = "hotel.pricing.rate_recommendation", "hotel.demand.forecast"


def rms(name: str) -> Node:
    return load(RMS_CATALOG)["concepts"][name]["action"]


def test_the_rms_example_has_all_seven_methods_and_every_action() -> None:
    paths = load(RMS)["paths"]
    bound = {method: node for item in paths.values() for method, node in item.items() if method != "parameters"}
    assert bound.keys() == {"get", "post", "put", "patch", "delete", "head", "options"}
    ids = {node["x-action"].get("id") for item in paths.values() for m, node in item.items() if m != "parameters"}
    assert ids - {None} == {cid for cid, c in load(RMS_CATALOG)["concepts"].items() if "action" in c}


def test_simulate_and_publish_take_the_same_inputs_and_differ_in_effect() -> None:
    simulate, publish = rms(f"{RATE}.simulate"), rms(f"{RATE}.publish")
    assert simulate["inputs"] == publish["inputs"]
    assert (simulate["effect"], simulate["sideEffects"], simulate["completion"]) == ("compute", [], "immediate")
    assert (publish["effect"], publish["completion"]) == ("transition", "deferred")
    assert publish["sideEffects"] == [{"kind": "external_system_updated"}]
    paths = load(RMS)["paths"]
    bodies = [paths[f"/rate-recommendations/{{id}}:{x}"]["post"]["requestBody"] for x in ("simulate", "publish")]
    assert bodies[0] == bodies[1]


def test_withdraw_and_erase_are_both_delete_and_differ_in_effect() -> None:
    withdraw, erase = rms(f"{FORECAST}.withdraw"), rms(f"{FORECAST}.erase_history")
    assert (withdraw["effect"], withdraw["to"], "erases" in withdraw) == ("retire", "withdrawn", False)
    assert (erase["effect"], erase["erases"]) == ("erase", ["hotel.demand.forecast_history"])
    assert withdraw["target"] == erase["target"] == FORECAST


def numbers(doc: Node, schema: Node, name: str = "") -> list[str]:
    """Names of the plain number fields in a schema, also in the schemas that it combines or refers to."""
    schema = resolve(doc, schema)
    found = [name] if schema.get("type") in ("number", "integer") else []
    subs = [(k, v) for k, v in schema.get("properties", {}).items()]
    subs += [(name, x) for x in [*schema.get("allOf", []), *([schema["items"]] if "items" in schema else [])]]
    return found + [n for key, sub in subs for n in numbers(doc, sub, key)]


@pytest.mark.parametrize(("contract", "catalog"), EXAMPLES)
def test_the_examples_send_no_measure_as_a_plain_number(contract: Path, catalog: Path) -> None:
    doc = load(contract)
    schemas = [media["schema"] for x in operations(doc, load(catalog)) for r in x.responses.values()
               for media in r.get("content", {}).values()]
    assert schemas and {n for s in schemas for n in numbers(doc, s)} <= {"revision"}
