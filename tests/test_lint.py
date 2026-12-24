"""Each fault T1 to T9 is planted in clean input and must be the only fault reported.

Every test runs the real command, so the exit status is part of what is proven.
"""

import json
import subprocess
import sys
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lint import load, ratio_states  # noqa: E402

CONTRACT = ROOT / "tests/fixtures/openapi.yaml"
CATALOG = ROOT / "catalog/revpar.yaml"
NOT_IN_CONTRACT = "hotel.bookings.revpar_nights_with_bookings"  # so only the compatibility check sees it

Node = dict[str, Any]
Plant = Callable[[Node, Node], object]


def run(*args: object) -> tuple[int, list[str]]:
    done = subprocess.run([sys.executable, str(ROOT / "lint.py"), *map(str, args)],
                          capture_output=True, text=True, timeout=60, check=False)
    assert done.stderr == "", done.stderr  # a crash is not a caught fault
    return done.returncode, done.stdout.splitlines()


def unshared(path: Path) -> Node:
    """Load a file without shared YAML aliases, so a plant changes one place only."""
    return json.loads(json.dumps(load(path)))


def lint_planted(tmp_path: Path, plant: Plant) -> tuple[int, list[str]]:
    """Prove the clean input passes through the same files, then plant and lint again."""
    contract, catalog = unshared(CONTRACT), unshared(CATALOG)
    paths = tmp_path / "openapi.json", tmp_path / "catalog.json"

    def go() -> tuple[int, list[str]]:
        paths[0].write_text(json.dumps(contract))
        paths[1].write_text(json.dumps(catalog))
        return run(*paths, "--released", CATALOG)

    status, out = go()
    assert (status, len(out)) == (0, 1), out
    assert out[0].startswith("OK:")
    plant(contract, catalog)
    return go()


def assert_only(result: tuple[int, list[str]], *parts: str) -> None:
    status, out = result
    assert status == 1, out
    assert len(out) == 2, out  # one fault and the total
    assert out[0].startswith(parts[0]), out
    for part in parts:
        assert part in out[0], out


def example(contract: Node, path: str) -> Node:
    return contract["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]["example"]


def schema(contract: Node, name: str) -> Node:
    return contract["components"]["schemas"][name]


# --- clean input ---

def test_clean_files_pass() -> None:
    assert run(CONTRACT, CATALOG, "--released", CATALOG) == (
        0, ["OK: contract and catalog are clean; checked T1 to T9"])


def test_clean_files_pass_before_the_first_release() -> None:
    status, out = run(CONTRACT, CATALOG, "--unreleased")
    assert (status, out) == (0, ["OK: contract and catalog are clean; checked T1 to T6 (no released catalog)"])


# --- planted faults ---

def test_t1_one_operation_sends_a_different_definition(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        sent = example(c, "/bookings/summary")["semantics"]["concepts"]
        sent["hotel.bookings.revpar"]["definition"] = "Total revenue per room."
    assert_only(lint_planted(tmp_path, plant), "T1 definition differs", "getBookingsSummary", "hotel.bookings.revpar")


def test_t2_summary_reports_the_mean_of_daily_ratios(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        example(c, "/bookings/summary")["bookingsRevpar"]["value"] = 55  # (90 + 20) / 2
    assert_only(lint_planted(tmp_path, plant), "T2 ratio does not recompute", "is 55", "66.6667")


def test_t3_missing_revenue_arrives_as_a_present_zero(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        example(c, "/bookings/daily")["rows"][3]["bookingsRevpar"] = {"state": "present", "value": 0}
    assert_only(lint_planted(tmp_path, plant), "T3 state does not follow", "$.rows[3].bookingsRevpar is present")


def test_t4_present_with_a_null_value(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        example(c, "/bookings/daily")["rows"][0]["bookingsRevpar"]["value"] = None
    assert_only(lint_planted(tmp_path, plant), "T4 state and value disagree", "$.rows[0].bookingsRevpar")


def test_t5_one_field_name_bound_to_two_concepts(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"]["Tile"] = {"type": "object", "properties": {"bookingsRevpar": {
            "$ref": "#/components/schemas/MetricValue", "x-concept": "hotel.market.revpar"}}}
    assert_only(lint_planted(tmp_path, plant), "T5 one field name, two concepts", "bookingsRevpar",
                "hotel.bookings.revpar", "hotel.market.revpar")


@pytest.mark.parametrize("concept", [None, "hotel.revpar_typo", "hotel.rooms_performance"])
def test_t6_measure_with_no_known_concept(tmp_path: Path, concept: str | None) -> None:
    def plant(c: Node, _: Node) -> None:
        field = {"$ref": "#/components/schemas/MetricValue"} | ({"x-concept": concept} if concept else {})
        c["components"]["schemas"]["Tile"] = {"type": "object", "properties": {"tileRevpar": field}}
    assert_only(lint_planted(tmp_path, plant), "T6 unbound measure", "Tile/properties/tileRevpar")


def test_t7_concept_removed(tmp_path: Path) -> None:
    result = lint_planted(tmp_path, lambda _, k: k["concepts"].pop(NOT_IN_CONTRACT))
    assert_only(result, "T7 concept removed", NOT_IN_CONTRACT)


@pytest.mark.parametrize(("attribute", "value"), [
    ("unit", {"kind": "money", "currencyFrom": "qualifiers.currency", "per": "night"}),
    ("aggregation", {"kind": "sum"}),
])
def test_t8_unit_or_aggregation_changes_under_the_same_id(tmp_path: Path, attribute: str, value: Node) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][NOT_IN_CONTRACT][attribute] = value
        k["concepts"][NOT_IN_CONTRACT]["revision"] = 2  # a revision does not excuse it
    assert_only(lint_planted(tmp_path, plant), "T8 meaning changed", NOT_IN_CONTRACT, f"changed {attribute}")


def test_t9_definition_reworded_without_a_new_revision(tmp_path: Path) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][NOT_IN_CONTRACT]["definition"] = "Other words."
    assert_only(lint_planted(tmp_path, plant), "T9 changed without a new revision", NOT_IN_CONTRACT, "definition")


def test_t9_allows_a_wording_fix_with_a_new_revision(tmp_path: Path) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][NOT_IN_CONTRACT].update(definition="Other words.", revision=2)
    assert lint_planted(tmp_path, plant)[0] == 0


# --- other profile rules ---

def _bare_number(c: Node, _: Node) -> None:
    c["components"]["schemas"]["Tile"] = {"type": "object", "properties": {
        "tileRevpar": {"type": "number", "x-concept": "hotel.bookings.revpar"}}}


def _hidden_measure(c: Node, _: Node) -> None:
    schema(c, "MarketSummary")["allOf"][1]["properties"]["alt"] = {"oneOf": [
        {"type": "object", "properties": {"marketRevpar": {
            "$ref": "#/components/schemas/MetricValue", "x-concept": "hotel.market.revpar"}}}]}


@pytest.mark.parametrize(("plant", "message"), [
    (lambda c, _: example(c, "/market/summary")["qualifiers"].pop("currencyBasis"), "currencyBasis is missing"),
    (lambda c, _: example(c, "/market/summary")["qualifiers"].update(currencyBasis="group_default"), "allows"),
    (lambda c, _: example(c, "/market/summary")["qualifiers"].update(revenueBasis="net"), "no concept in the response"),
    (lambda c, _: example(c, "/market/summary")["semantics"]["concepts"].pop("hotel.market.revpar"), "not defined"),
    (lambda c, _: example(c, "/market/summary")["provenance"].update(asOf="yesterday"), "SCHEMA"),
    (lambda c, _: c["paths"]["/market/summary"]["get"]["responses"]["200"]["content"]["application/json"].pop(
        "example"), "no example shows"),
    (lambda c, _: example(c, "/bookings/daily").update(rows=[]), "no example shows"),
    (lambda c, _: example(c, "/market/summary").pop("propertyCapacity"), "without both of its parts"),
    (lambda c, _: c["paths"].clear(), "nothing to check"),
    (_bare_number, "not a direct $ref to MetricValue"),
    (_hidden_measure, "reached through properties, items or allOf"),
    (lambda _, k: k["concepts"]["hotel.market.revpar"].update(label="bookings  REVPAR"), "share the label"),
    (lambda _, k: k["concepts"]["hotel.market.revpar"].pop("unit"), "'unit' is a dependency"),
    (lambda _, k: k["concepts"]["hotel.market.revpar"].update(broader="hotel.nowhere"), "not another concept"),
    (lambda c, _: c.pop("info"), "OPENAPI"),
])
def test_other_broken_rules_fail(tmp_path: Path, plant: Plant, message: str) -> None:
    status, out = lint_planted(tmp_path, plant)
    assert status == 1, out
    assert any(message in line for line in out), out


@pytest.mark.parametrize("state", ["not_captured", "not_applicable", "unavailable"])
def test_t4_missing_state_with_a_zero_value(tmp_path: Path, state: str) -> None:
    def plant(c: Node, _: Node) -> None:
        example(c, "/market/summary")["propertyRevenue"] = {"state": state, "value": 0}
    assert_only(lint_planted(tmp_path, plant), "T4 state and value disagree", f"{state} with the value 0")


@pytest.mark.parametrize(("top", "bottom", "allowed"), [
    (("present", 5), ("present", 2), {"present"}),
    (("present", 5), ("present", 0), {"not_applicable", "unavailable"}),
    (("not_captured", None), ("present", 0), {"not_captured", "unavailable"}),
    (("unavailable", None), ("not_captured", None), {"not_captured", "unavailable"}),
    (("unavailable", None), ("not_applicable", None), {"unavailable"}),
    (("not_applicable", None), ("present", 2), {"not_applicable", "unavailable"}),
])
def test_ratio_state_follows_the_parts(top: tuple[str, Any], bottom: tuple[str, Any], allowed: set[str]) -> None:
    parts = [{"state": s, "value": v} for s, v in (top, bottom)]
    assert ratio_states(*parts) == allowed


# --- unreadable input ---

@pytest.mark.parametrize("position", ["contract", "catalog", "released"])
@pytest.mark.parametrize(("content", "message"), [
    (None, "cannot read"), (b"", "expected a mapping"), (b"a: [", "cannot read"), (b"\xff\xfe\x00", "cannot read"),
    (b"- a\n", "expected a mapping"), (b"a: 1\na: 2\n", "duplicate key"), (b"1: a\n", "quote it"),
])
def test_unreadable_input_fails(tmp_path: Path, position: str, content: bytes | None, message: str) -> None:
    bad = tmp_path / "bad.yaml"
    if content is not None:
        bad.write_bytes(content)
    files = {"contract": CONTRACT, "catalog": CATALOG, "released": CATALOG} | {position: bad}
    status, out = run(files["contract"], files["catalog"], "--released", files["released"])
    assert status == 2, out
    assert len(out) == 1 and out[0].startswith("INPUT:") and message in out[0], out


def test_the_released_catalog_cannot_be_forgotten() -> None:
    done = subprocess.run([sys.executable, str(ROOT / "lint.py"), str(CONTRACT), str(CATALOG)],
                          capture_output=True, text=True, timeout=60, check=False)
    assert done.returncode == 2
    assert "--released --unreleased is required" in done.stderr


# --- review round 1, findings B1 to B8 (ar-Tkz@1223) ---

METRIC_REF = {"$ref": "#/components/schemas/MetricValue"}


def media(contract: Node, path: str) -> Node:
    return contract["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]


def assert_fault(result: tuple[int, list[str]], *parts: str) -> None:
    status, out = result
    assert status == 1, out
    assert any(all(part in line for part in parts) for line in out), out


@pytest.mark.parametrize("name", ["example", "examples"])
def test_b1_unbound_measure_in_a_property_named_like_a_keyword(tmp_path: Path, name: str) -> None:
    def plant(c: Node, _: Node) -> None:
        schema(c, "BookingsValues")["properties"][name] = METRIC_REF
        example(c, "/bookings/summary")[name] = {"state": "present", "value": 12345}
    assert_fault(lint_planted(tmp_path, plant), "T6 unbound measure", f"BookingsValues/properties/{name} ")


def test_b1_unbound_measure_in_a_component_schema_named_examples(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"]["examples"] = {"type": "object", "properties": {"x": METRIC_REF}}
    assert_only(lint_planted(tmp_path, plant), "T6 unbound measure", "schemas/examples/properties/x")


def test_b1_example_data_is_not_read_as_schema(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        schema(c, "Concept")["example"] = {"properties": {"x": METRIC_REF}}
    assert lint_planted(tmp_path, plant)[0] == 0


def test_b2_array_response_has_no_place_for_semantics_and_qualifiers(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        body = media(c, "/bookings/summary")
        body["schema"] = {"type": "array", "items": {"$ref": "#/components/schemas/BookingsValues"}}
        body["example"] = [{k: body["example"][k] for k in schema(c, "BookingsValues")["properties"]}]
    result = lint_planted(tmp_path, plant)
    assert_fault(result, "SEMANTICS", "getBookingsSummary", "no semantics.concepts")
    assert_fault(result, "QUALIFIER", "getBookingsSummary", "currency is missing")


def _webhook(c: Node, body: Node) -> None:
    c["webhooks"] = {"x-nightly": {"post": {"operationId": "hook", "responses": {"200": body}}}}


def _webhook_request(c: Node, body: Node) -> None:
    c["webhooks"] = {"nightly": {"post": {"operationId": "hook", "requestBody": {"content": body["content"]},
                                          "responses": {"204": {"description": "Received"}}}}}


def _callback(c: Node, body: Node) -> None:
    c["paths"]["/market/summary"]["get"]["callbacks"] = {"done": {"{$request.query.url}": {
        "post": {"operationId": "hook", "responses": {"200": body}}}}}


@pytest.mark.parametrize("place", [_webhook, _webhook_request, _callback])
def test_b3_wrong_ratio_outside_paths(tmp_path: Path, place: Callable[[Node, Node], None]) -> None:
    def plant(c: Node, _: Node) -> None:
        body = json.loads(json.dumps(c["paths"]["/market/summary"]["get"]["responses"]["200"]))
        body["content"]["application/json"]["example"]["marketRevpar"]["value"] = 1
        place(c, body)
    assert_only(lint_planted(tmp_path, plant), "T2 ratio does not recompute", "hook", "marketRevpar is 1")


@pytest.fixture
def server() -> Iterator[tuple[str, list[str]]]:
    hits: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"type": "object"}')

        def log_message(self, format: str, *args: object) -> None:
            pass

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{http.server_port}/probe", hits
    http.shutdown()
    http.server_close()


@pytest.mark.parametrize("keyword", ["$ref", "$dynamicRef"])
def test_b4_never_fetches_a_url(tmp_path: Path, server: tuple[str, list[str]], keyword: str) -> None:
    url, hits = server

    def plant(c: Node, _: Node) -> None:
        schema(c, "Concept")["properties"]["label"] = {keyword: url, "default": "x"}
    status, out = lint_planted(tmp_path, plant)
    assert hits == []
    assert status == 2, out
    assert "external" in out[0] and url in out[0], out


@pytest.mark.parametrize("scheme", ["file://", ""])
def test_b4_never_reads_a_referenced_file(tmp_path: Path, scheme: str) -> None:
    secret = tmp_path / "secret.yaml"
    secret.write_text("canary-local-file-content")

    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"]["Ext"] = {"$ref": f"{scheme}{secret}"}
    status, out = lint_planted(tmp_path, plant)
    assert not any("canary" in line for line in out), out
    assert status == 2, out
    assert "external" in out[0] and str(secret) in out[0], out


def test_b5_extension_under_responses_is_legal(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["paths"]["/market/summary"]["get"]["responses"]["x-note"] = "hello"
    assert lint_planted(tmp_path, plant)[0] == 0


@pytest.mark.parametrize("state", [["present"], {"a": 1}, None])
def test_b6_state_that_is_not_text(tmp_path: Path, state: object) -> None:
    def plant(c: Node, _: Node) -> None:
        example(c, "/market/summary")["propertyRevenue"] = {"state": state, "value": 1}
    assert_only(lint_planted(tmp_path, plant), "T4 state and value disagree", "propertyRevenue: unknown state")


def test_b7_number_too_large_to_use(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        example(c, "/market/summary")["propertyRevenue"] = {"state": "present", "value": 10**400}
    assert_only(lint_planted(tmp_path, plant), "T4 state and value disagree", "propertyRevenue: present with")


def test_b7_number_too_long_to_read(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text(f"value: {'9' * 5000}\n")
    status, out = run(bad, CATALOG, "--unreleased")
    assert (status, len(out)) == (2, 1), out
    assert "cannot read" in out[0]


def test_b8_extension_under_paths_is_legal(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["paths"]["x-note"] = "hello"
    assert lint_planted(tmp_path, plant)[0] == 0


def test_b8_measures_beside_an_extension_are_still_checked(tmp_path: Path) -> None:
    def plant(c: Node, _: Node) -> None:
        c["paths"]["x-note"] = "hello"
        c["paths"]["/market/summary"]["get"]["responses"]["x-note"] = "hello"
        example(c, "/market/summary")["marketRevpar"]["value"] = 1
    assert_only(lint_planted(tmp_path, plant), "T2 ratio does not recompute", "marketRevpar is 1")


# --- review round 2, findings F1 to F3: refused constructs (ar-Tkz@1223) ---

@pytest.mark.parametrize("version", ["3.2.0", "3.0.3", "3.10.0", 3.1, None])
def test_f1_only_openapi_3_1_is_accepted(tmp_path: Path, version: object) -> None:
    def plant(c: Node, _: Node) -> None:
        c["openapi"] = version
        if version == "3.2.0":  # a method that 3.1 does not have, with a wrong ratio
            item = c["paths"]["/market/summary"]
            item["query"] = item.pop("get")
            item["query"]["responses"]["200"]["content"]["application/json"]["example"]["marketRevpar"]["value"] = 1
    status, out = lint_planted(tmp_path, plant)
    assert (status, len(out)) == (2, 1), out
    assert out[0] == f"INPUT: OpenAPI version {version!r} is refused; the linter accepts 3.1.x only"


@pytest.mark.parametrize("target", ["#/components/schemas/Alias",
                                    "#/components/schemas/BookingsValues/properties/bookingsRevpar"])
def test_f2_alias_of_a_measure_is_refused(tmp_path: Path, target: str) -> None:
    def plant(c: Node, _: Node) -> None:
        if target.endswith("Alias"):
            c["components"]["schemas"]["Alias"] = METRIC_REF | {"x-concept": "hotel.bookings.revpar"}
        schema(c, "BookingsValues")["properties"]["alt"] = {"$ref": target}
        example(c, "/bookings/summary")["alt"] = {"state": "present", "value": 999999}
    assert_fault(lint_planted(tmp_path, plant), "CONTRACT: getBookingsSummary 200", target, "alias of MetricValue")


@pytest.mark.parametrize("keyword", ["$dynamicRef", "$recursiveRef"])
def test_f3_dynamic_references_are_refused(tmp_path: Path, keyword: str) -> None:
    def plant(c: Node, _: Node) -> None:
        schema(c, "BookingsValues")["properties"]["alt"] = {keyword: METRIC_REF["$ref"]}
        example(c, "/bookings/summary")["alt"] = {"state": "present", "value": 999999}
    status, out = lint_planted(tmp_path, plant)
    assert (status, len(out)) == (2, 1), out
    assert f"BookingsValues/properties/alt: {keyword} is refused" in out[0], out


# --- sumOver: the dimensions a sum adds up across (ar-Tkz@1223) ---

BOOKINGS_CAPACITY = ["hotel.bookings.capacity_all_nights", "hotel.bookings.capacity_nights_with_bookings"]


def test_bookings_capacity_and_revpar_state_how_they_add_up(tmp_path: Path) -> None:
    concepts = load(CATALOG)["concepts"]
    for cid in BOOKINGS_CAPACITY:
        assert concepts[cid]["aggregation"] == {"kind": "sum", "sumOver": ["property", "night"]}
        assert "adds up across properties and nights only" in concepts[cid]["definition"]
    for cid in ("hotel.bookings.revpar", NOT_IN_CONTRACT):
        assert "Do not sum or average values across booking-attribute groups" in concepts[cid]["definition"]
        assert "query again without the grouping" in concepts[cid]["definition"]
    assert lint_planted(tmp_path, lambda _c, _k: None)[0] == 0


@pytest.mark.parametrize("sum_over", [[], "night", ["segment"], ["night", "night"], None])
def test_malformed_sum_over_is_rejected(tmp_path: Path, sum_over: object) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][BOOKINGS_CAPACITY[1]]["aggregation"]["sumOver"] = sum_over
    assert_only(lint_planted(tmp_path, plant), "CATALOG:", BOOKINGS_CAPACITY[1], "aggregation", "sumOver")


@pytest.mark.parametrize("aggregation", [{"kind": "not_defined"}, {"kind": "sum", "sumOver": ["night"]}])
def test_t8_sum_over_changes_under_the_same_id(tmp_path: Path, aggregation: Node) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][BOOKINGS_CAPACITY[1]].update(aggregation=aggregation, revision=2)
    assert_only(lint_planted(tmp_path, plant), "T8 meaning changed", BOOKINGS_CAPACITY[1], "changed aggregation")


ADJUSTED_CAPACITY = "hotel.adjusted.capacity"


def test_market_and_adjusted_capacity_state_how_they_add_up() -> None:
    concepts = load(CATALOG)["concepts"]
    market, adjusted = concepts["hotel.market.property_capacity"], concepts[ADJUSTED_CAPACITY]
    assert market["aggregation"] == {"kind": "sum", "sumOver": ["property", "night"]}
    assert "never across macro segments" in market["definition"]
    assert "across macro-segment groups" in concepts["hotel.market.revpar"]["definition"]
    assert adjusted["aggregation"] == {"kind": "not_defined"}
    for cid in (ADJUSTED_CAPACITY, "hotel.adjusted.revpar"):
        assert "do not re-aggregate" in concepts[cid]["definition"]


def test_not_defined_aggregation_cannot_also_have_sum_over(tmp_path: Path) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][ADJUSTED_CAPACITY]["aggregation"]["sumOver"] = ["night"]
    assert_only(lint_planted(tmp_path, plant), "CATALOG:", ADJUSTED_CAPACITY, "not_defined")


def test_denominator_must_state_what_it_adds_up_across(tmp_path: Path) -> None:
    """The released comparison still runs, so losing the limit is also a T8."""
    def plant(_: Node, k: Node) -> None:
        k["concepts"][BOOKINGS_CAPACITY[1]].update(aggregation={"kind": "sum"}, revision=2)
    status, out = lint_planted(tmp_path, plant)
    assert (status, len(out)) == (1, 3), out
    assert out[0].startswith(f"CATALOG: {NOT_IN_CONTRACT}: denominator {BOOKINGS_CAPACITY[1]} does not state"), out
    assert out[1].startswith("T8 meaning changed") and "changed aggregation" in out[1], out


def test_t8_not_defined_becomes_a_defined_sum_under_the_same_id(tmp_path: Path) -> None:
    defined = {"kind": "sum", "sumOver": ["property", "night"]}

    def plant(c: Node, k: Node) -> None:
        sent = example(c, "/adjusted/summary")["semantics"]["concepts"]  # keep the contract in step, so only T8 fires
        for concept in (k["concepts"][ADJUSTED_CAPACITY], sent[ADJUSTED_CAPACITY]):
            concept.update(aggregation=defined, revision=2)
    assert_only(lint_planted(tmp_path, plant), "T8 meaning changed", ADJUSTED_CAPACITY, "changed aggregation")


# --- revenue: what a sum adds up across, per dataset (ar-Tkz@1223) ---

BOOKINGS_REVENUE = "hotel.bookings.accommodation_revenue"


def test_revenue_states_how_it_adds_up() -> None:
    concepts = load(CATALOG)["concepts"]
    bookings = concepts[BOOKINGS_REVENUE]["aggregation"]
    lists = {k: set(v) for k, v in bookings["sumOverByDataset"].items()}
    assert lists.keys() == {"flagship", "showcase", "matched", "duetto"}
    assert lists["flagship"] - lists["showcase"] == {"event_name", "event_category"}
    assert lists["showcase"] < lists["flagship"]
    assert not lists["matched"] & {"segment", "rate_plan", "company", "channel_type"}
    assert lists["duetto"] == {"property", "night", "macro_segment", "segment", "room_type_name"}
    assert bookings["onlyIf"] == {"property": {"currencyBasis": "group_default"}}
    assert bookings["neverTogether"] == {"duetto": [["room_type_name", "segment"], ["room_type_name", "macro_segment"]]}
    assert "API does not refuse such a query today" in concepts[BOOKINGS_REVENUE]["definition"]
    assert concepts["hotel.market.property_revenue"]["aggregation"]["sumOverByDataset"] == {
        "flagship": ["night", "macro_segment"], "showcase": ["night", "macro_segment"], "matched": ["night"]}
    assert concepts["hotel.booked_revenue"]["aggregation"] == {"kind": "sum", "sumOver": ["night"]}
    assert concepts["hotel.adjusted.revpar"]["aggregation"]["numerator"] == "hotel.booked_revenue"


@pytest.mark.parametrize(("change", "message"), [
    ({"sumOverByDataset": {"flagship": ["nite"]}, "onlyIf": None, "neverTogether": None}, "nite is not in the list"),
    ({"sumOverByDataset": {}}, "sumOverByDataset"),
    ({"sumOverByDataset": {"flagship": []}}, "sumOverByDataset"),
    ({"sumOverByDataset": ["night"]}, "sumOverByDataset"),
    ({"sumOver": ["night"]}, "sumOver"),
    ({"onlyIf": {"nite": {"currencyBasis": "group_default"}}}, "onlyIf names nite"),
    ({"onlyIf": {"property": {"currencyBasis": "grp"}}}, "onlyIf needs currencyBasis grp"),
    ({"onlyIf": {"property": "group_default"}}, "onlyIf"),
    ({"neverTogether": {"duetto": [["segment"]]}}, "neverTogether"),
    ({"neverTogether": {"duetto": [["rate_plan", "segment"]]}}, "neverTogether names rate_plan"),
    ({"neverTogether": {"duett": [["night", "property"]]}}, "not summable on duett"),
])
def test_malformed_sum_limits_are_rejected(tmp_path: Path, change: Node, message: str) -> None:
    def plant(_: Node, k: Node) -> None:
        agg = k["concepts"][BOOKINGS_REVENUE]["aggregation"] | change
        k["concepts"][BOOKINGS_REVENUE]["aggregation"] = {key: v for key, v in agg.items() if v is not None}
    status, out = lint_planted(tmp_path, plant)
    assert status == 1, out
    assert all(line.startswith("CATALOG:") for line in out[:-1]), out
    assert any(BOOKINGS_REVENUE in line and message in line for line in out), out


def test_capacity_has_no_per_dataset_limit(tmp_path: Path) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][BOOKINGS_CAPACITY[1]]["aggregation"] = {"kind": "sum", "sumOverByDataset": {"duetto": ["night"]}}
    assert_only(lint_planted(tmp_path, plant), "CATALOG:", BOOKINGS_CAPACITY[1], "sumOverByDataset")


def test_numerator_must_state_what_it_adds_up_across(tmp_path: Path) -> None:
    def plant(_: Node, k: Node) -> None:
        k["concepts"]["hotel.booked_revenue"].update(aggregation={"kind": "sum"}, revision=2)
    status, out = lint_planted(tmp_path, plant)
    assert (status, len(out)) == (1, 3), out
    assert out[0].startswith("CATALOG: hotel.adjusted.revpar: numerator hotel.booked_revenue does not state"), out
    assert out[1].startswith("T8 meaning changed") and "changed aggregation" in out[1], out


@pytest.mark.parametrize("change", [
    lambda agg: agg["sumOverByDataset"].pop("matched"),
    lambda agg: agg["sumOverByDataset"]["showcase"].append("event_name"),
    lambda agg: agg.pop("onlyIf"),
    lambda agg: agg.pop("neverTogether"),
])
def test_t8_revenue_limit_changes_under_the_same_id(tmp_path: Path, change: Callable[[Node], object]) -> None:
    def plant(c: Node, k: Node) -> None:
        sent = [example(c, p)["semantics"]["concepts"] for p in ("/bookings/daily", "/bookings/summary")]
        for concepts in (k["concepts"], *sent):  # keep the contract in step, so only T8 fires
            concepts[BOOKINGS_REVENUE]["revision"] = 2
            change(concepts[BOOKINGS_REVENUE]["aggregation"])
    assert_only(lint_planted(tmp_path, plant), "T8 meaning changed", BOOKINGS_REVENUE, "changed aggregation")


# --- catalog rulings (ar-Tkz@1223) ---

def test_revpar_over_nights_with_bookings_is_separate_and_says_how_it_differs() -> None:
    concepts = load(CATALOG)["concepts"]
    booked, full = concepts[NOT_IN_CONTRACT], concepts["hotel.bookings.revpar"]
    assert booked["label"] == "RevPAR (nights with bookings only)"
    assert "left out of the capacity, so the value can be higher than RevPAR over all nights " \
        "and can change with the grouping" in booked["definition"]
    assert booked["aggregation"]["numerator"] == full["aggregation"]["numerator"]
    assert booked["aggregation"]["denominator"] == "hotel.bookings.capacity_nights_with_bookings"
    assert full["aggregation"]["denominator"] == "hotel.bookings.capacity_all_nights"
