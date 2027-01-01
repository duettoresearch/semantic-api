"""A26: a released action keeps the fields that say what it does. T7 and T9 cover the rest."""

from typing import Any

import pytest
from test_bindings import Node, action, library

from lint import lint
from linter.catalog import check_compat


def compare(name: str, revision: int = 2, **fields: Any) -> list[str]:
    """Change one released action, and compare the two catalogs. A field set to None is removed."""
    (_, old), (_, new) = library(), library()
    assert check_compat(new, old) == []
    new["concepts"][f"library.{name}"]["revision"] = revision
    action(new, name).update(fields)
    for key in [k for k, v in fields.items() if v is None]:
        del action(new, name)[key]
    return check_compat(new, old)


@pytest.mark.parametrize("revision", [1, 2])
@pytest.mark.parametrize(("name", "fields", "changed"), [
    ("loan.renew", {"repeat": "same_effect"}, "repeat"),
    ("loan.renew", {"target": "library.job"}, "target"),
    ("loan.renew", {"scope": "set"}, "scope"),
    ("loan.renew", {"effect": "replace"}, "effect"),
    ("loan.renew", {"completion": "deferred"}, "completion"),
    ("loan.renew", {"sideEffects": [{"kind": "message_sent"}]}, "sideEffects"),
    ("loan.renew", {"result": {"cardinality": "none"}}, "result"),
    ("loan.renew", {"to": "on_loan"}, "to"),
    ("loan.return", {"to": "on_loan"}, "to"),
    ("loan.erase", {"erases": ["library.loan", "library.job"]}, "erases"),
    ("loan.renew", {"inputs": {"days": {"required": True}}}, "inputs.days"),
    ("loan.renew", {"inputs": {"days": {"required": False}, "note": {"required": False}}}, "inputs.note"),
])
def test_a26_identity_of_a_released_action(name: str, fields: Node, changed: str, revision: int) -> None:
    assert compare(name, revision, **fields) == [
        f"A26 action changed under the same id: library.{name} changed {changed}; mint a new id"]


@pytest.mark.parametrize("fields", [
    {"permissions": ["loan.update", "loan.read"]}, {"actors": ["staff"]}, {"errors": []}, {"from": None},
    {"inputs": {}},
], ids=["permissions", "actors", "errors", "from", "input removed"])
def test_other_changes_need_only_a_revision(fields: Node) -> None:
    assert compare("loan.renew", 2, **fields) == []
    assert compare("loan.renew", 1, **fields) == ["T9 changed without a new revision: library.loan.renew action"]


def test_a26_an_action_stays_an_action_and_an_entity_an_entity() -> None:
    (_, old), (_, new) = library(), library()
    new["concepts"]["library.loan.renew"].pop("action")
    new["concepts"]["library.loan"]["action"] = action(old, "loan.renew")
    found = check_compat(new, old)
    assert sorted(f.split(";")[0] for f in found if f.startswith("A26 ")) == [
        "A26 action changed under the same id: library.loan changed action",
        "A26 action changed under the same id: library.loan.renew changed action"], found


def test_t7_and_t9_hold_for_actions_and_states() -> None:
    (contract, old), (_, new) = library(), library()
    new["concepts"]["library.job"]["states"].reverse()
    assert lint(contract, new, old) == ["T9 changed without a new revision: library.job states"]
    del new["concepts"]["library.loan.erase"], contract["paths"]["/loans/{loanId}"]["delete"]
    new["concepts"]["library.job"]["revision"] = 2
    assert "T7 concept removed: library.loan.erase is in the released catalog; ids are permanent" in lint(
        contract, new, old)


def test_the_first_actions_beside_a_released_catalog_are_accepted() -> None:
    contract, new = library()
    old = {"version": "0.1.0", "dimensions": ["day"], "concepts": {
        "library.job": {k: v for k, v in new["concepts"]["library.job"].items() if k != "states"}}}
    new["concepts"]["library.job"]["revision"] = 2
    assert lint(contract, new, old) == []
