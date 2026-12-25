"""Everything that is not on the accept-list is refused by name, with its path (ar-Tkz@1223)."""

import copy
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from test_accept_list import MARKET, WRONG, assert_refused, operation
from test_lint import CATALOG, CONTRACT, METRIC_REF, Node, assert_fault, example, lint_planted, run, schema, unshared

from linter.accepted import OBJECTS
from linter.contract import check_contract
from linter.inputs import InputError

GET = "#/paths/~1market~1summary/get"
SCHEMAS = "#/components/schemas"
MEDIA = f"{GET}/responses/200/content/application~1json"

# One place of each kind of object. test_every_kind_has_a_place keeps this complete.
PLACES = {
    "document": "#", "info": "#/info", "contact": "#/info/contact", "license": "#/info/license",
    "server": "#/servers/0", "tag": "#/tags/0", "path item": "#/paths/~1market~1summary", "operation": GET,
    "components": "#/components", "security scheme": "#/components/securitySchemes/key",
    "parameter": f"{GET}/parameters/0", "header": f"{GET}/responses/200/headers/X-Page",
    "request body": f"{GET}/requestBody", "response": f"{GET}/responses/200", "media type": MEDIA,
    "example": f"{MEDIA}/examples/one", "schema": f"{SCHEMAS}/MarketSummary/allOf/1",
    "$ref to MetricValue": f"{SCHEMAS}/BookingsValues/properties/bookingsRevpar", "MetricValue": f"{SCHEMAS}/MetricValue",
    "MetricValue field": f"{SCHEMAS}/MetricValue/properties/value",
}
MORE_PLACES = [
    "#/webhooks/nightly", "#/webhooks/nightly/post", "#/webhooks/nightly/post/responses/204",
    f"{GET}/callbacks/done/{{$url}}", f"{GET}/callbacks/done/{{$url}}/post", f"{GET}/parameters/1",
    "#/components/responses/Error", "#/components/responses/Error/content/application~1json",
    "#/components/parameters/Page", "#/components/headers/Page", "#/components/requestBodies/Ask",
    f"{SCHEMAS}/BookingsDaily/allOf/1/properties/rows/items", f"{SCHEMAS}/MetricValue/oneOf/0",
    f"{SCHEMAS}/Envelope/properties/semantics/properties/concepts/additionalProperties",
]


def full_contract() -> Node:
    """The clean fixture, with every accepted kind of object in it."""
    c = unshared(CONTRACT)
    text: Node = {"schema": {"type": "string"}}
    hook = {"post": {"operationId": "hook", "responses": {"204": {"description": "OK"}}}}
    c["info"] |= {"contact": {"name": "Team"}, "license": {"name": "None"}}
    c |= {"servers": [{"url": "/v1"}], "tags": [{"name": "a"}], "security": [{"key": []}],
          "webhooks": {"nightly": copy.deepcopy(hook)}}
    page = {"name": "page", "in": "query"} | text
    c["components"] |= {
        "securitySchemes": {"key": {"type": "apiKey", "name": "X-Key", "in": "header"}},
        "responses": {"Error": {"description": "Error", "content": {"application/json": copy.deepcopy(text)}}},
        "parameters": {"Page": copy.deepcopy(page)}, "headers": {"Page": copy.deepcopy(text)},
        "requestBodies": {"Ask": {"content": {"application/json": copy.deepcopy(text)}}}}
    get = operation(c)
    get |= {"parameters": [page | {"name": "size"}, {"$ref": "#/components/parameters/Page"}],
            "requestBody": {"content": {"application/json": copy.deepcopy(text)}},
            "callbacks": {"done": {"{$url}": hook}}}
    get["responses"]["200"]["headers"] = {"X-Page": copy.deepcopy(text)}
    get["responses"]["4XX"] = {"$ref": "#/components/responses/Error"}
    body = get["responses"]["200"]["content"]["application/json"]
    body["examples"] = {"one": {"value": body.pop("example")}}
    return c


def at(node: Any, pointer: str) -> Any:
    for part in pointer.split("/")[1:]:
        node = node[int(part)] if isinstance(node, list) else node[part.replace("~1", "/")]
    return node


def refusals(contract: Node) -> list[str]:
    with pytest.raises(InputError) as caught:
        check_contract(contract, unshared(CATALOG))
    return list(caught.value.args)


def test_every_accepted_kind_passes_and_has_a_place() -> None:
    assert check_contract(full_contract(), unshared(CATALOG)) == []
    assert PLACES.keys() == OBJECTS.keys()


@pytest.mark.parametrize("keyword", ["unlisted", "x-unlisted"])
@pytest.mark.parametrize("place", [*PLACES.values(), *MORE_PLACES])
def test_unknown_keyword_is_refused_at_every_level(place: str, keyword: str) -> None:
    contract = full_contract()
    at(contract, place)[keyword] = "text"
    found = refusals(contract)
    assert len(found) == 1, found
    assert found[0].startswith(f"{place}/{keyword}: keyword {keyword!r} is refused"), found


@pytest.mark.parametrize("place", [p for p in [*PLACES.values(), *MORE_PLACES] if p != "#"])  # load refuses "#"
def test_a_list_in_place_of_an_object_is_refused(place: str) -> None:
    contract = full_contract()
    parent, _, last = place.rpartition("/")
    holder = at(contract, parent)
    holder[int(last) if isinstance(holder, list) else last.replace("~1", "/")] = [WRONG]
    assert any(line.startswith(f"{place}: expected an object") for line in refusals(contract))


@pytest.mark.parametrize("keyword", [
    "anyOf", "not", "if", "then", "else", "prefixItems", "contains", "patternProperties", "dependentSchemas",
    "unevaluatedProperties", "unevaluatedItems", "$defs", "$id", "$anchor", "discriminator"])
def test_schema_keywords_that_could_hide_a_measure_are_refused(keyword: str) -> None:
    contract = full_contract()
    at(contract, PLACES["schema"])[keyword] = {"type": "object", "properties": {"hidden": MARKET}}
    assert refusals(contract)[0].startswith(f"{PLACES['schema']}/{keyword}: keyword {keyword!r} is refused")


@pytest.mark.parametrize(("place", "name", "message"), [
    (f"{GET}/responses", "20X", "name '20X' is refused in responses"),
    ("#/paths", "market", "name 'market' is refused in paths"),
    (f"{GET}/callbacks/done", "x-hook", "name 'x-hook' is refused in callback"),
    (f"{SCHEMAS}/MetricValue/properties", "previous", "name 'previous' is refused"),
    ("#/paths", "x-hidden", "an object or a list is refused here"),
    (f"{GET}/responses", "x-hidden", "an object or a list is refused here"),
])
def test_unknown_names_and_filled_extensions_are_refused(place: str, name: str, message: str) -> None:
    contract = full_contract()
    at(contract, place)[name] = {"description": "OK"}
    found = refusals(contract)
    assert len(found) == 1 and found[0].startswith(f"{place}/{name}: {message}"), found


@pytest.mark.parametrize("ref", [
    "#", "#anchor", "#/components/schemas/Nowhere", "#/components/schemas/Metric%56alue",
    "#/components/schemas/MetricValue/properties/value", "#/components/responses/Error",
    "#/components/schemas/Concept/example", 7])
def test_schema_ref_must_name_an_accepted_schema(ref: object) -> None:
    contract = full_contract()
    contract["components"]["schemas"]["Concept"]["example"] = {"type": "object"}
    contract["components"]["schemas"]["Odd"] = {"$ref": ref}
    assert refusals(contract)[0].startswith(f"{SCHEMAS}/Odd: $ref")


@pytest.mark.parametrize("ref", ["#/components/schemas/Concept", f"{GET}/responses/200", "#/components/responses/No"])
def test_response_ref_must_name_a_component_response(ref: str) -> None:
    contract = full_contract()
    operation(contract)["responses"]["4XX"] = {"$ref": ref}
    assert refusals(contract)[0].startswith(f"{GET}/responses/4XX: $ref {ref!r} is refused")


def test_component_that_is_only_a_ref_is_refused() -> None:
    contract = full_contract()
    contract["components"]["responses"]["Again"] = {"$ref": "#/components/responses/Error"}
    assert refusals(contract)[0].startswith("#/components/responses/Again: a component that is only a $ref")


def test_unknown_dialect_and_body_without_schema_are_refused() -> None:
    contract = full_contract()
    contract["jsonSchemaDialect"] = "https://json-schema.org/draft/2019-09/schema"
    at(contract, MEDIA).pop("schema")
    found = refusals(contract)
    assert [f.split(":")[0] for f in found] == [MEDIA, "#/jsonSchemaDialect"], found


def test_all_refusals_are_reported_with_exit_status_2(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["externalDocs"] = {"url": "/docs"}
        schema(c, "Concept")["anyOf"] = []
    assert_refused(lint_planted(tmp_path, plant), f"{SCHEMAS}/Concept/anyOf: keyword", "#/externalDocs: keyword")


# --- values that no declared measure explains ---

def _undeclared_field(c: Node) -> None:
    example(c, "/market/summary")["other"] = WRONG


def _body_without_measures(c: Node) -> None:
    c["paths"]["/concepts/{conceptId}"]["get"]["responses"]["200"]["content"]["application/json"]["example"] = {
        "other": WRONG}


def _parameter_example(c: Node) -> None:
    operation(c)["parameters"] = [{"name": "f", "in": "query", "schema": {"type": "object"}, "example": {"a": WRONG}}]


@pytest.mark.parametrize("plant", [_undeclared_field, _body_without_measures, _parameter_example])
def test_example_value_that_no_measure_declares(tmp_path: Path, plant: Callable[[Node], None]) -> None:
    status, out = lint_planted(tmp_path, lambda c, _: plant(c))
    assert (status, len(out)) == (1, 2), out
    assert "a state and a value that no measure field of the schema declares" in out[0], out


def test_copy_of_the_metric_value_shape(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"]["Tile"] = {"type": "object", "properties": {
            "state": {"type": "string"}, "value": {"type": "number"}}}
    assert_fault(lint_planted(tmp_path, plant), f"{SCHEMAS}/Tile copies the shape of MetricValue")


def test_measure_only_in_a_body_the_api_does_not_send(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        content = operation(c)["responses"]["200"]["content"]
        c["components"]["requestBodies"] = {"Ask": {"content": content}}
        c["paths"] = {"/a": {"post": {"operationId": "a", "responses": {"204": {"description": "OK"}},
                                      "requestBody": {"$ref": "#/components/requestBodies/Ask"}}}}
    assert_fault(lint_planted(tmp_path, plant), "no response carries a MetricValue")


@pytest.mark.parametrize("content", ["{}", "openapi: 3.1.0\n", "a: &a {b: *a}\n", "openapi: 3.1.0\npaths: &p {/a: *p}\n",
                                     "a: 1\n---\na: 2\n", "a: " + "[" * 5000])
def test_input_that_makes_no_sense_never_passes(tmp_path: Path, content: str) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(content)
    for args in ((bad, CATALOG, "--unreleased"), (CONTRACT, bad, "--unreleased"), (CONTRACT, CATALOG, "--released", bad)):
        status, out = run(*args)
        assert status in (1, 2) and out, out


def test_the_alias_of_a_measure_in_an_unused_component(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"]["Alias"] = METRIC_REF | {"x-concept": "hotel.market.revpar"}
    assert_fault(lint_planted(tmp_path, plant), f"{SCHEMAS}/Alias: a MetricValue must be a named property")
