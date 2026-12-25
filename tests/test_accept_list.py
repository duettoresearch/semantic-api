"""The accept-list: B1 to B4, one test per location of a measure, and refusal at every level (ar-Tkz@1223).

Every test lints clean input through the same files first, then plants the fault.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from test_lint import (
    BOOKINGS_REVENUE,
    CATALOG,
    CONTRACT,
    METRIC_REF,
    Node,
    Plant,
    assert_fault,
    example,
    lint_planted,
    media,
    run,
    schema,
    unshared,
)

WRONG = {"state": "present", "value": 1}
MARKET = METRIC_REF | {"x-concept": "hotel.market.revpar"}
RATIO = "T2 ratio does not recompute"


def assert_refused(result: tuple[int, list[str]], *starts: str) -> None:
    """Exit status 2, one line per refusal, and nothing else."""
    status, out = result
    assert status == 2, out
    assert len(out) == len(starts), out
    for line, start in zip(out, starts, strict=True):
        assert line.startswith(f"INPUT: {start}"), out


def operation(c: Node, path: str = "/market/summary") -> Node:
    return c["paths"][path]["get"]


def wrong_response(c: Node) -> Node:
    """A copy of the market response with a RevPAR that does not recompute."""
    body = json.loads(json.dumps(operation(c)["responses"]["200"]))
    body["content"]["application/json"]["example"]["marketRevpar"] = WRONG
    return body


# --- the four known gaps ---

def test_b1_wrong_measure_behind_a_discriminator_subtype(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        ref = "#/components/schemas/Sub"
        schema(c, "MarketSummary")["discriminator"] = {"propertyName": "kind", "mapping": {"sub": ref}}
        c["components"]["schemas"]["Sub"] = {"allOf": [
            {"$ref": "#/components/schemas/MarketSummary"}, {"type": "object", "properties": {"subRevpar": MARKET}}]}
        example(c, "/market/summary").update(kind="sub", subRevpar=WRONG)
    assert_refused(lint_planted(tmp_path, plant),
                   "#/components/schemas/MarketSummary/discriminator: keyword 'discriminator' is refused")


def test_b2_wrong_measure_in_a_response_header(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        operation(c)["responses"]["200"]["headers"] = {"X-Total": {
            "schema": {"type": "object", "properties": {"marketRevpar": MARKET}}, "example": {"marketRevpar": 1}}}
    status, out = lint_planted(tmp_path, plant)
    assert (status, len(out)) == (1, 2), out
    assert "200/headers/X-Total: a parameter or header cannot carry a measure" in out[0], out


def test_b3_wrong_measure_in_the_content_of_a_parameter(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        operation(c)["parameters"] = [{"name": "f", "in": "query", "content": wrong_response(c)["content"]}]
    assert_refused(lint_planted(tmp_path, plant),
                   "#/paths/~1market~1summary/get/parameters/0/content: keyword 'content' is refused")


def misspell(c: Node, k: Node) -> None:
    """Misspell one dataset, in the contract too, so that only the catalog can show it."""
    sent = [example(c, p)["semantics"]["concepts"] for p in ("/bookings/daily", "/bookings/summary")]
    for concepts in (k["concepts"], *sent):
        by_dataset = concepts[BOOKINGS_REVENUE]["aggregation"]["sumOverByDataset"]
        by_dataset["flagshp"] = by_dataset.pop("flagship")


def lint_dataset_plant(tmp_path: Path, plant: Plant, *baseline: object) -> tuple[int, list[str]]:
    contract, catalog = unshared(CONTRACT), unshared(CATALOG)
    paths = tmp_path / "openapi.json", tmp_path / "catalog.json"
    for step in (lambda _c, _k: None, plant):
        step(contract, catalog)
        paths[0].write_text(json.dumps(contract))
        paths[1].write_text(json.dumps(catalog))
        result = run(*paths, *baseline)
        if step is not plant:
            assert result[0] == 0, result
    return result


def test_b4_misspelled_dataset_name_before_the_first_release(tmp_path: Path) -> None:
    status, out = lint_dataset_plant(tmp_path, misspell, "--unreleased")
    assert (status, len(out)) == (1, 2), out
    assert out[0] == f"CATALOG: {BOOKINGS_REVENUE}: aggregation: flagshp is not in the list of datasets"


# --- one closed list of dataset names ---

def test_misspelled_dataset_name_with_a_released_catalog(tmp_path: Path) -> None:
    status, out = lint_dataset_plant(tmp_path, misspell, "--released", CATALOG)
    assert status == 1, out
    assert out[0].endswith("flagshp is not in the list of datasets"), out


@pytest.mark.parametrize("baseline", [["--unreleased"], ["--released", CATALOG]])
def test_misspelled_dataset_name_in_never_together(tmp_path: Path, baseline: list[object]) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][BOOKINGS_REVENUE]["aggregation"]["neverTogether"] = {"duett": [["night", "property"]]}
    assert_fault(lint_dataset_plant(tmp_path, plant, *baseline), "duett is not in the list of datasets")


@pytest.mark.parametrize("baseline", [["--unreleased"], ["--released", CATALOG]])
@pytest.mark.parametrize(("datasets", "message"), [
    (None, "'datasets' is a required property"), ([], "$.datasets"), (["duetto", "duetto"], "$.datasets")])
def test_the_dataset_list_is_required(tmp_path: Path, baseline: list[object], datasets: Any, message: str) -> None:
    def plant(_: Node, k: Node) -> None:
        k.pop("datasets")
        if datasets is not None:
            k["datasets"] = datasets
    assert_fault(lint_dataset_plant(tmp_path, plant, *baseline), "CATALOG:", message)


def test_a_released_catalog_may_be_older_than_the_dataset_list(tmp_path: Path) -> None:
    released = unshared(CATALOG)
    released.pop("datasets")
    old = tmp_path / "released.json"
    old.write_text(json.dumps(released))
    assert run(CONTRACT, CATALOG, "--released", old)[0] == 0


# --- a wrong measure in each location ---

def _in_response(c: Node) -> None:
    operation(c)["responses"]["200"] = wrong_response(c)


def _in_error_response(c: Node) -> None:
    operation(c)["responses"]["4XX"] = wrong_response(c)


def _in_named_example(c: Node) -> None:
    body = media(c, "/market/summary")
    good = body.pop("example")
    body["examples"] = {"good": {"value": good}, "bad": {"value": good | {"marketRevpar": WRONG}}}


def _in_request(c: Node) -> None:
    operation(c)["requestBody"] = {"content": wrong_response(c)["content"]}


def _webhook(c: Node, place: Node) -> None:
    c["webhooks"] = {"nightly": {"post": {"operationId": "hook", "responses": {"204": {"description": "OK"}}} | place}}


def _callback(c: Node, place: Node) -> None:
    operation(c)["callbacks"] = {"done": {"{$request.query.url}": {
        "post": {"operationId": "hook", "responses": {"204": {"description": "OK"}}} | place}}}


def _component(c: Node, section: str, value: Node) -> None:
    c["components"][section] = {"Bad": value}


def _component_response_in_use(c: Node) -> None:
    _component(c, "responses", wrong_response(c))
    operation(c)["responses"]["200"] = {"$ref": "#/components/responses/Bad"}


@pytest.mark.parametrize(("plant", "where"), [
    (_in_response, "getMarketSummary 200"),
    (_in_error_response, "getMarketSummary 4XX"),
    (_in_named_example, "getMarketSummary 200"),
    (_in_request, "getMarketSummary request"),
    (lambda c: _webhook(c, {"requestBody": {"content": wrong_response(c)["content"]}}), "hook request"),
    (lambda c: _webhook(c, {"responses": {"200": wrong_response(c)}}), "hook 200"),
    (lambda c: _callback(c, {"requestBody": {"content": wrong_response(c)["content"]}}), "hook request"),
    (lambda c: _callback(c, {"responses": {"200": wrong_response(c)}}), "hook 200"),
    (lambda c: _component(c, "responses", wrong_response(c)), "#/components/responses/Bad"),
    (_component_response_in_use, "getMarketSummary 200"),
    (lambda c: _component(c, "requestBodies", {"content": wrong_response(c)["content"]}),
     "#/components/requestBodies/Bad"),
], ids=["response", "error response", "named example", "request body", "webhook request", "webhook response",
        "callback request", "callback response", "component response", "component response in use",
        "component request body"])
def test_wrong_ratio_in_a_body_is_checked(tmp_path: Path, plant: Callable[[Node], None], where: str) -> None:
    status, out = lint_planted(tmp_path, lambda c, _: plant(c))
    assert (status, len(out)) == (1, 2), out
    assert out[0].startswith(f"{RATIO}: {where} $.marketRevpar is 1"), out


HOLDER = {"schema": {"type": "object", "properties": {"marketRevpar": MARKET}}}
PARAMETER = {"name": "f", "in": "query"} | HOLDER


@pytest.mark.parametrize(("plant", "where"), [
    (lambda c: operation(c)["responses"]["200"].update(headers={"X-A": HOLDER}), "get/responses/200/headers/X-A"),
    (lambda c: operation(c).update(parameters=[PARAMETER]), "get/parameters/0"),
    (lambda c: c["paths"]["/market/summary"].update(parameters=[PARAMETER]), "~1market~1summary/parameters/0"),
    (lambda c: _webhook(c, {"parameters": [PARAMETER]}), "#/webhooks/nightly/post/parameters/0"),
    (lambda c: _callback(c, {"parameters": [PARAMETER]}), "post/parameters/0"),
    (lambda c: _component(c, "headers", HOLDER), "#/components/headers/Bad"),
    (lambda c: _component(c, "parameters", PARAMETER), "#/components/parameters/Bad"),
], ids=["header", "parameter", "path parameter", "webhook parameter", "callback parameter", "component header",
        "component parameter"])
def test_measure_in_a_parameter_or_header_is_refused(tmp_path: Path, plant: Callable[[Node], None],
                                                     where: str) -> None:
    status, out = lint_planted(tmp_path, lambda c, _: plant(c))
    assert (status, len(out)) == (1, 2), out
    assert f"{where}: a parameter or header cannot carry a measure" in out[0], out


@pytest.mark.parametrize("keyword", ["example", "examples", "default", "const", "enum"])
def test_measure_in_the_data_of_a_component_schema_is_refused(tmp_path: Path, keyword: str) -> None:
    def plant(c: Node, _: Node) -> None:
        sent = example(c, "/market/summary")
        data = {k: sent[k] for k in ("propertyRevenue", "propertyCapacity")} | {"marketRevpar": WRONG}
        schema(c, "MarketSummary")["allOf"][1][keyword] = [data] if keyword in ("examples", "enum") else data
    assert_fault(lint_planted(tmp_path, plant), f"MarketSummary/allOf/1/{keyword}: data in a schema that holds")
