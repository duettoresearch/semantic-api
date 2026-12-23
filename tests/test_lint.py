"""Each fault T1 to T9 is planted in clean input and must be the only fault reported.

Every test runs the real command, so the exit status is part of what is proven.
"""

import json
import subprocess
import sys
from collections.abc import Callable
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
