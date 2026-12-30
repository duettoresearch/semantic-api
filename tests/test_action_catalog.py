"""A1: the catalog of actions. Each fault is planted in the clean library catalog and must be the only one."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from linter.catalog import check_catalog, check_shape
from linter.inputs import load

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "tests/fixtures/library-catalog.yaml"
Node = dict[str, Any]


def faults(plant: Callable[[Node], object]) -> list[str]:
    """Prove the catalog is clean, then plant and check again."""
    catalog = json.loads(json.dumps(load(LIBRARY)))
    assert check_shape(catalog) + check_catalog(catalog) == []
    plant(catalog)
    return check_shape(catalog) or check_catalog(catalog)


def edit(name: str, **fields: Any) -> Callable[[Node], None]:
    """Set fields of one action. A field set to None is removed."""
    def plant(catalog: Node) -> None:
        action = catalog["concepts"][f"library.{name}"]["action"]
        action.update(fields)
        for key in [k for k, v in fields.items() if v is None]:
            del action[key]
    return plant


def concept(name: str, **fields: Any) -> Callable[[Node], None]:
    return lambda catalog: catalog["concepts"][f"library.{name}"].update(fields)


MEASURE = {"revision": 1, "label": "Loans", "definition": "Loans.", "broader": "library.loan", "source": "x",
           "unit": {"kind": "count", "code": "loan"}, "aggregation": {"kind": "not_defined"}, "qualifiers": {}}


def with_measure(change: Callable[[Node], object]) -> Callable[[Node], None]:
    def plant(catalog: Node) -> None:
        catalog |= {"dimensions": ["day"], "datasets": ["main"]}
        catalog["concepts"]["library.loans"] = json.loads(json.dumps(MEASURE))
        assert check_shape(catalog) + check_catalog(catalog) == []
        change(catalog)
    return plant


@pytest.mark.parametrize(("plant", "message"), [
    # states
    (edit("loan.return", to="archived"), "loan.return/action/to: archived is not a state of library.loan"),
    (edit("loan.renew", **{"from": ["lost"]}), "loan.renew/action/from: lost is not a state"),
    (edit("loan.return", to=None), "action/to: is missing"),
    (edit("loan.return", **{"from": None}), "action/from: is missing"),
    (edit("loan.erase", to="returned"), "action/to: is refused with the effect erase"),
    (edit("loan.read", to="returned"), "action/to: is refused with the effect read"),
    # erases
    (edit("loan.erase", erases=None), "action/erases: is missing with the effect erase"),
    (edit("loan.renew", erases=["library.loan"]), "action/erases: is refused with the effect modify"),
    (edit("loan.erase", erases=["library.loan.read"]), "action/erases/0: library.loan.read is not an entity"),
    (edit("loan.erase", erases=[]), "erases"),
    # fields that the effect fixes
    (edit("loan.read", completion="deferred"), "action/completion: must be immediate"),
    (edit("loan.read", repeat="additional_effect"), "action/repeat: must be same_effect with the effect read"),
    (edit("loan.read", effect="compute", sideEffects=[{"kind": "money_moved"}]), "action/sideEffects: must be []"),
    (edit("loan.correct", repeat="additional_effect"), "action/repeat: must be same_effect with the effect replace"),
    # result and side effects
    (edit("loan.renew", result={"cardinality": "one"}), "action/result/concept: is missing"),
    (edit("loan.erase", result={"cardinality": "none", "concept": "library.loan"}), "result/concept: is refused"),
    (edit("loan.renew", result={"cardinality": "many", "concept": "library.copy"}), "library.copy is not an entity"),
    (edit("loan.recall", sideEffects=[{"kind": "other_resource_changed"}]), "sideEffects/0/concept: is missing"),
    (edit("loan.recall", sideEffects=[{"kind": "money_moved", "concept": "library.x"}]), "library.x is not an entity"),
    (edit("loan.recall", sideEffects=[{"kind": "mail"}]), "'mail' is not one of"),
    # names
    (edit("loan.borrow", target="library.loan.read"), "action/target: library.loan.read is not an entity"),
    (edit("loan.renew", actors=["guest"]), "action/actors: guest is not in the list actors"),
    (edit("loan.renew", actors=[]), "actors"),
    (edit("loan.renew", permissions=["loan.updat"]), "action/permissions: loan.updat is not in the list"),
    (edit("loan.renew", errors=["renewal_limits"]), "action/errors: renewal_limits is not in the problems"),
    (edit("loan.renew", errors=["state_conflict"]), "action/errors: state_conflict is reserved"),
    (edit("loan.renew", inputs={"days": {"required": False, "concept": "library.days"}}), "inputs/days/concept"),
    (edit("loan.renew", inputs={"Days": {"required": False}}), "'Days' does not match"),
    (edit("loan.renew", inputs={"days": {"required": "no"}}), "'no' is not of type 'boolean'"),
    # shape
    (edit("loan.renew", async_=True), "'async_' was unexpected"),
    (edit("loan.renew", effect="update"), "'update' is not one of"),
    (edit("loan.renew", scope="many"), "'many' is not one of"),
    (edit("loan.renew", scope=None), "'scope' is a required property"),
    (edit("loan.renew", on="one"), "'on' was unexpected"),
    (edit("loan.renew", completion="either"), "'either' is not one of"),
    (edit("loan.renew", repeat=None), "'repeat' is a required property"),
    (concept("loan.renew", action=None), "None is not of type 'object'"),
    (concept("loan", states=[]), "states"),
    (concept("loan.renew", states=["a"]), "states is refused on an action"),
    (lambda k: k.update(roles=["a"]), "'roles' was unexpected"),
    # problems
    (lambda k: k["problems"]["state_conflict"].update(status=409), "problems/state_conflict/status: refused"),
    (lambda k: k["problems"]["renewal_limit"].pop("status"), "problems/renewal_limit: status is missing"),
    (lambda k: k["problems"]["renewal_limit"].update(status=200), "200 is less than the minimum"),
    (lambda k: k["problems"]["renewal_limit"].update(type=k["problems"]["key_reused"]["type"]), "is also the type of"),
    (lambda k: k["problems"]["renewal_limit"].update(type="renewal-limit"), "'renewal-limit' does not match"),
    # links between concepts
    (concept("loan.renew", broader="library.loan.read"), "broader must name a group"),
    (concept("loan.renew", replacedBy="library.loan"), "replacedBy must preserve"),
    (concept("loan", replacedBy="library.loan.read"), "replacedBy must preserve"),
    (with_measure(lambda k: k.pop("dimensions")), "'dimensions' is a required property"),
    (with_measure(lambda k: k.pop("datasets")), "'datasets' is a required property"),
    (with_measure(lambda k: k["concepts"]["library.loans"].update(states=["a"])), "states is refused on a measure"),
    (with_measure(lambda k: k["concepts"]["library.loans"].update(broader="library.loan.read")), "must name a group"),
])
def test_a1_catalog_fault(plant: Callable[[Node], object], message: str) -> None:
    found = faults(plant)
    assert len(found) == 1 and message in found[0], found


@pytest.mark.parametrize("key", ["unit", "aggregation", "qualifiers"])
def test_a1_an_action_is_not_a_measure(key: str) -> None:
    found = faults(with_measure(lambda k: k["concepts"]["library.loan.renew"].update({key: MEASURE[key]})))
    assert found and all(f"is a dependency of '{key}'" in line for line in found), found


def test_a1_an_action_with_every_measure_attribute() -> None:
    found = faults(with_measure(lambda k: k["concepts"]["library.loan.renew"].update(
        {x: MEASURE[x] for x in ("unit", "aggregation", "qualifiers", "source")})))
    assert any("library.loan.renew: unit is refused on an action" in line for line in found), found


@pytest.mark.parametrize("change", [
    lambda k: k.update(actors=["member"]), lambda k: k.update(problems={}),
    lambda k: k["concepts"]["hotel.rooms_performance"].update(states=["a"])], ids=["actors", "problems", "states"])
def test_without_an_action_the_new_keys_are_still_refused(change: Callable[[Node], object]) -> None:
    catalog = json.loads(json.dumps(load(ROOT / "catalog/revpar.yaml")))
    change(catalog)
    found = check_shape(catalog)
    assert len(found) == 1 and "was unexpected" in found[0], found
