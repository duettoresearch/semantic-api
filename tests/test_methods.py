"""A5, A6, A7, A11, A13 and A14: the method and the success codes agree with the action."""

from typing import Any

import pytest
from test_bindings import (
    JOB,
    LOAN,
    LOANS,
    RECALL,
    RENEW,
    RETURN,
    Node,
    Plant,
    action,
    assert_only,
    bind,
    copy,
    op,
    planted,
)

OK: Node = {"description": "OK"}


def both(*plants: Plant) -> Plant:
    return lambda c, k: [plant(c, k) for plant in plants]


def respond(path: str, method: str, code: str, response: Any = OK) -> Plant:
    """Set one response, or remove it when it is None."""
    def plant(c: Node, _: Node) -> None:
        responses = op(c, path, method)["responses"]
        responses[code] = response
        if response is None:
            del responses[code]
    return plant


def move(path: str, old: str, new: str) -> Plant:
    return lambda c, _: c["paths"][path].update({new: c["paths"][path].pop(old)})


def change(name: str, **fields: Any) -> Plant:
    """Set fields of one action in the catalog. A field set to None is removed."""
    def plant(_: Node, k: Node) -> None:
        action(k, name).update(fields)
        for key in [key for key, v in fields.items() if v is None]:
            del action(k, name)[key]
    return plant


BODY = {"content": {"application/json": {"schema": {"type": "object", "properties": {"a": {"type": "string"}}}}}}


def add_body(path: str, method: str) -> Plant:
    return lambda c, _: op(c, path, method).update(requestBody=copy(BODY))


@pytest.mark.parametrize(("plant", "message"), [
    (respond(RENEW, "post", "2XX"), f"{RENEW.replace('/', '~1')}/post/responses/2XX: name '2XX' is refused"),
    (respond(RENEW, "post", "206"), "name '206' is refused"),
    (respond(LOAN, "options", "203"), "options/responses/203: name '203' is refused"),
    (lambda c, _: c["paths"][LOAN].update(
        trace=copy(op(c, LOAN, "options")) | {"operationId": "trace"}), "/trace: TRACE is refused"),
])
def test_a5_refused_method_or_code(plant: Plant, message: str) -> None:
    assert_only(plant, 2, "A5 #/paths/", message)


@pytest.mark.parametrize(("plant", "message"), [
    (move(RETURN, "post", "delete"), "library.loan.return has the effect transition; delete allows retire or erase"),
    (move(RETURN, "post", "get"), "has the effect transition; get allows read or compute"),
    (both(move(RETURN, "post", "put"), add_body(RETURN, "put")), "put allows replace"),
    (change("loan.erase", repeat="additional_effect"), "has repeat 'additional_effect'; delete needs 'same_effect'"),
])
def test_a6_method_and_action_disagree(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A6 ", message)


@pytest.mark.parametrize("name", ["loan.correct", "loan.erase"])
def test_a6_put_and_delete_are_for_one_instance(name: str) -> None:
    method = "put" if name == "loan.correct" else "delete"
    plant = both(change(name, scope="set"), bind(LOAN, method, target=None))
    got, faults = planted(plant)
    assert got == 1 and any(f.startswith("A6 ") and "needs 'one'" in f for f in faults), faults


@pytest.mark.parametrize(("plant", "message"), [
    (respond(LOAN, "head", "200", OK | {"content": {"application/json": {"schema": {}}}}), "a HEAD has no content"),
    (respond(LOAN, "head", "404"), "only one of the two declares 404"),
    (respond(LOAN, "head", "403", None), "only one of the two declares 403"),
    (both(bind(JOB, "get"), lambda c, _: c["paths"][JOB].update(head=copy(op(c, LOAN, "head")) | {
        "operationId": "headJob", "parameters": op(c, JOB, "get")["parameters"],
        "x-action": {"id": "library.loan.read", "target": "jobId"}})), "x-action is not the x-action of the GET"),
    (lambda c, _: c["paths"].update({"/copies/{loanId}": {
        "parameters": c["paths"][LOAN]["parameters"],
        "head": copy(op(c, LOAN, "head")) | {"operationId": "headCopy"}}}), "the path has no GET"),
])
def test_a7_head_differs_from_get(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A7 ", message)


@pytest.mark.parametrize(("plant", "message"), [
    (add_body(LOAN, "get"), "get must not have one"),
    (add_body(LOAN, "delete"), "delete must not have one"),
    (add_body(LOAN, "head"), "head must not have one"),
    (add_body(LOAN, "options"), "options must not have one"),
])
def test_a11_body_where_the_method_has_none(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A11 ", message)


def test_a11_put_without_a_body() -> None:
    plant = both(change("loan.correct", inputs={}), bind(LOAN, "put", inputs=None),
                 lambda c, _: op(c, LOAN, "put").pop("requestBody"))
    assert_only(plant, 1, "A11 ", "put needs one")


@pytest.mark.parametrize(("plant", "message"), [
    (respond(RENEW, "post", "202"), "no 202, got ['200', '202']"),
    (respond(RETURN, "post", "200", None), "an immediate action declares one of"),
    (both(respond(RETURN, "post", "200", None), respond(RETURN, "post", "default")), "an immediate action declares"),
    (respond(RECALL, "post", "200"), "a deferred action declares 202 and no other success"),
    (respond(LOAN, "delete", "201"), "delete with the effect erase creates nothing"),
    (respond(JOB, "get", "201"), "get with the effect read creates nothing"),
    (both(change("loan.correct", **{"from": None}), bind(LOAN, "put", ifMatch=None), respond(LOAN, "put", "412", None),
          respond(LOAN, "put", "428", None), respond(LOAN, "put", "409", None), respond(LOAN, "put", "200", None),
          respond(LOAN, "put", "201"), lambda c, _: op(c, LOAN, "put").pop("parameters")),
     "a PUT that declares 201 also declares 200 or 204"),
])
def test_a13_success_codes(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A13 ", message)


NO_CONDITION = both(bind(LOAN, "put", ifMatch=None), respond(LOAN, "put", "412", None),
                    respond(LOAN, "put", "428", None), lambda c, _: op(c, LOAN, "put").pop("parameters"))


def test_a14_put_that_creates_cannot_need_an_instance() -> None:
    created = respond(LOAN, "put", "201")
    assert_only(created, 1, "A14 ", "must exist for from and ifMatch")
    assert_only(both(created, NO_CONDITION), 1, "A14 ", "must exist for from")


def test_put_that_creates_passes_without_from_and_if_match() -> None:
    assert planted(both(respond(LOAN, "put", "201"), NO_CONDITION, respond(LOAN, "put", "409", None),
                        change("loan.correct", **{"from": None}))) == (0, [])


def test_a_default_response_and_other_errors_are_not_checked() -> None:
    assert planted(both(respond(RENEW, "post", "default"), respond(LOANS, "post", "404"))) == (0, [])
