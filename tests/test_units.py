"""The `units` map: a closed list of count codes, with the dimensions each may add up across."""

import json
from pathlib import Path

import pytest
from test_lint import BOOKINGS_CAPACITY, CATALOG, CONTRACT, Node, Plant, assert_only, lint_planted, run, unshared

CAPACITY = BOOKINGS_CAPACITY[1]  # not in the contract, so only the catalog shows it


def aggregation(**change: object) -> Plant:
    def plant(_: Node, k: Node) -> None:
        k["concepts"][CAPACITY]["aggregation"] = {"kind": "sum"} | change
    return plant


@pytest.mark.parametrize(("change", "message"), [
    ({"sumOver": ["segment"]}, "'segment' is not one of ['property', 'night']"),
    ({"sumOver": ["night", "segment"]}, "'segment' is not one of"),
    ({"sumOverByDataset": {"compact": ["night"]}}, "'sumOverByDataset' is not one of"),
    ({"sumOver": ["property"], "onlyIf": {"property": {"a": "b"}}}, "'onlyIf' is not one of"),
])
def test_a_limited_code_has_one_form(tmp_path: Path, change: Node, message: str) -> None:
    assert_only(lint_planted(tmp_path, aggregation(**change)), "CATALOG:", CAPACITY, message)


def test_a_limited_code_cannot_use_never_together(tmp_path: Path) -> None:
    plant = aggregation(sumOver=["night"], neverTogether={"compact": [["night", "property"]]})
    status, out = lint_planted(tmp_path, plant)
    assert status == 1 and any("'neverTogether' is not one of" in line for line in out), out


@pytest.mark.parametrize(("units", "message"), [
    ({}, "room_night is not in the map of units"),
    ({"room": {}}, "room_night is not in the map of units"),
    (None, "$.units: None is not of type 'object'"),
    ({"room_night": None}, "is not of type 'object'"),
    ({"room_night": {"sumOverOnly": []}}, "$.units.room_night.sumOverOnly"),
    ({"room_night": {"sumOverOnly": "night"}}, "$.units.room_night.sumOverOnly"),
    ({"room_night": {"sumOnly": ["night"]}}, "'sumOnly' was unexpected"),
    ({"room_night": {"sumOverOnly": ["property", "night", "nite"]}}, "units: room_night: nite is not in the list"),
])
def test_a_map_that_limits_nothing_is_refused(tmp_path: Path, units: object, message: str) -> None:
    status, out = lint_planted(tmp_path, lambda _, k: k.update(units=units))
    assert status == 1 and message in out[0], out
    assert all(line.startswith("CATALOG:") or "T8" in line for line in out[:-1]), out


@pytest.mark.parametrize("change", [
    lambda k: k.pop("units"),
    lambda k: k.update(units={"room_night": {}}),
    lambda k: k["units"]["room_night"]["sumOverOnly"].append("segment"),
    lambda k: k["units"]["room_night"].update(sumOverOnly=["property", "night", "day_use"]),
], ids=["map removed", "limit removed", "limit widened", "limit replaced"])
def test_t8_released_limit_is_loosened(tmp_path: Path, change: Plant) -> None:
    assert_only(lint_planted(tmp_path, lambda _, k: change(k)), "T8 meaning changed", "units room_night")


def test_order_of_a_limit_and_an_extra_code_change_nothing(tmp_path: Path) -> None:
    def plant(_: Node, k: Node) -> None:
        k["units"] = {"seat": {}, "room_night": {"sumOverOnly": ["night", "property"]}}
    assert lint_planted(tmp_path, plant)[0] == 0


def test_without_the_map_count_codes_are_not_limited(tmp_path: Path) -> None:
    catalog = unshared(CATALOG)
    catalog.pop("units")
    catalog["concepts"][CAPACITY]["aggregation"] = {"kind": "sum", "sumOver": ["segment"]}
    old = tmp_path / "catalog.json"
    old.write_text(json.dumps(catalog))
    assert run(CONTRACT, old, "--unreleased")[0] == 0
