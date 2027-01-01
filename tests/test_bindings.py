"""A2 to A4: every operation is bound to one action, in one of two forms. Shared helpers for the action rules."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from lint import lint
from linter.inputs import InputError, load

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CONTRACT, CATALOG = FIXTURES / "library-openapi.yaml", FIXTURES / "library-catalog.yaml"
LOAN, JOB, LOANS = "/loans/{loanId}", "/jobs/{jobId}", "/loans"
RENEW, RETURN, RECALL = f"{LOAN}:renew", f"{LOAN}/return", f"{LOAN}:recall"
Node = dict[str, Any]
Plant = Callable[[Node, Node], object]


def copy(node: Any) -> Any:
    """A deep copy without shared YAML aliases, so a plant changes one place only."""
    return json.loads(json.dumps(node))


def library() -> tuple[Node, Node]:
    return copy(load(CONTRACT)), copy(load(CATALOG))


def op(contract: Node, path: str, method: str = "post") -> Node:
    return contract["paths"][path][method]


def action(catalog: Node, name: str) -> Node:
    return catalog["concepts"][f"library.{name}"]["action"]


def planted(plant: Plant) -> tuple[int, list[str]]:
    """Prove the library is clean, plant, and lint again. Returns the exit status and the faults."""
    contract, catalog = library()
    assert lint(contract, catalog, None) == []
    plant(contract, catalog)
    try:
        faults = lint(contract, catalog, None)
    except InputError as e:
        return 2, list(e.args)
    return (1 if faults else 0), faults


def assert_only(plant: Plant, status: int, *parts: str) -> None:
    """The planted fault is the only one, and names the rule or the place."""
    got, faults = planted(plant)
    assert (got, len(faults)) == (status, 1), faults
    assert all(part in faults[0] for part in parts), faults


def bind(path: str, method: str = "post", **fields: Any) -> Plant:
    """Set fields of one binding. A field set to None is removed."""
    def plant(c: Node, _: Node) -> None:
        binding = op(c, path, method)["x-action"]
        binding.update(fields)
        for key in [k for k, v in fields.items() if v is None]:
            del binding[key]
    return plant


def set_action(value: Any, path: str = RETURN) -> Plant:
    return lambda c, _: op(c, path).update({"x-action": value})


def webhook(c: Node, _: Node) -> None:
    c["webhooks"] = {"done": {"post": {"operationId": "done", "x-action": {"id": "library.loan.renew"},
                                       "responses": {"204": {"description": "OK"}}}}}


def callback(c: Node, k: Node) -> None:
    webhook(c, k)
    op(c, RENEW)["callbacks"] = {"done": {"{$request.body#/url}": c.pop("webhooks")["done"]}}


AT = "#/paths/~1loans~1{loanId}~1return/post/x-action"


@pytest.mark.parametrize(("plant", "message"), [
    (bind(RETURN, async_=True), f"{AT}/async_: keyword 'async_' is refused"),
    (bind(RETURN, id=None), f"{AT}: x-action without an id"),
    (bind(RETURN, id=7), f"{AT}/id: 7 is refused"),
    (bind(RETURN, target=["loanId"]), f"{AT}/target: ['loanId'] is refused"),
    (bind(RETURN, protocol="options"), f"{AT}: x-action {{"),
    (set_action({"protocol": "head"}), f"{AT}: x-action {{'protocol': 'head'}} is refused"),
    (set_action(None), f"{AT}: x-action None is refused"),
    (set_action("library.loan.return"), "expected an object"),
    (bind(RENEW, idempotencyKey="optional"), "x-action/idempotencyKey: 'optional' is refused"),
    (bind(RENEW, idempotencyKey=True), "x-action/idempotencyKey: True is refused"),
    (bind(LOAN, "put", ifMatch=True), "x-action/ifMatch: True is refused"),
    (bind(RECALL, monitor=1), "x-action/monitor: 1 is refused"),
    (bind(RENEW, inputs={}), "x-action/inputs: {} is refused"),
    (bind(RENEW, inputs=["days"]), "x-action/inputs: ['days'] is refused"),
    (bind(RENEW, inputs={"Days": {"in": "body", "name": "days"}}), "x-action/inputs: name 'Days' is refused"),
    (bind(RENEW, inputs={"days": {"in": "header", "name": "days"}}), "x-action/inputs/days/in: 'header' is refused"),
    (bind(RENEW, inputs={"days": {"in": "body", "name": "days", "x": 1}}), "x-action/inputs/days: "),
    (bind(RENEW, inputs={"days": {"in": "body"}}), "x-action/inputs/days: "),
    (bind(RENEW, inputs={"days": {"in": "body", "name": None}}), "x-action/inputs/days/name: None is refused"),
    (webhook, "#/webhooks/done/post/x-action: x-action is refused below a webhook"),
    (callback, "/post/x-action: x-action is refused below a webhook"),
])
def test_a2_other_forms_are_refused(plant: Plant, message: str) -> None:
    assert_only(plant, 2, message)
    assert planted(plant)[1][0].startswith("A2 #/")


@pytest.mark.parametrize(("path", "method"), [(LOAN, "options"), (RENEW, "post")])
def test_a3_operation_without_an_action(path: str, method: str) -> None:
    assert_only(lambda c, _: op(c, path, method).pop("x-action"), 1, "A3 ", f"/{method} has no x-action")


def second_read(c: Node, _: Node) -> None:
    c["paths"][LOAN]["post"] = copy(op(c, LOAN, "get")) | {"operationId": "readAgain"}


def second_erase(c: Node, _: Node) -> None:
    c["paths"][LOAN]["post"] = copy(op(c, LOAN, "delete")) | {"operationId": "eraseAgain"}


@pytest.mark.parametrize(("plant", "message"), [
    (second_read, "is bound to get on the same path already"),
    (second_erase, "is bound to delete on the same path already"),
    (bind(RETURN, id="library.loan.retrun"), "'library.loan.retrun' is not an action"),
    (bind(RETURN, id="library.loan"), "'library.loan' is not an action"),
    (set_action({"protocol": "options"}), "OPTIONS has the form"),
    (lambda c, _: op(c, LOAN, "options").update({"x-action": {"id": "library.loan.read", "target": "loanId"}}),
     "OPTIONS has the form"),
])
def test_a4_wrong_id_or_form(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A4 ", message)


def test_a_webhook_without_an_action_needs_none() -> None:
    def plant(c: Node, k: Node) -> None:
        webhook(c, k)
        del c["webhooks"]["done"]["post"]["x-action"]
    assert planted(plant) == (0, [])


def test_one_action_may_be_bound_on_many_paths() -> None:
    def plant(c: Node, _: Node) -> None:
        for path in [p for p in c["paths"] if p.startswith("/loans")]:
            item = c["paths"][f"/v2{path}"] = copy(c["paths"][path])
            for method in item.keys() - {"parameters"}:
                item[method]["operationId"] += "V2"
    assert planted(plant) == (0, [])


def test_an_action_in_the_contract_needs_one_in_the_catalog() -> None:
    contract = copy(load(FIXTURES / "openapi.yaml"))
    catalog = load(FIXTURES.parent.parent / "catalog/revpar.yaml")
    assert lint(contract, catalog, None) == []
    contract["paths"]["/market/summary"]["get"]["x-action"] = {"id": "hotel.market.read"}
    faults = lint(contract, catalog, None)
    assert [f[:3] for f in faults] == ["A3 "] * 4 + ["A4 "], faults
