"""Single conditions of the action rules, one test each. Without the condition, its test must fail."""

import pytest
from test_bindings import JOB, LOAN, RECALL, Node, Plant, assert_only, bind, copy, op, planted
from test_mapping import KEY, add_param, param, patch
from test_methods import both, change, move, respond

PATCH = patch("application/merge-patch+json")  # renews the loan with a PATCH on the loan itself


def assert_reported(plant: Plant, start: str, message: str) -> None:
    """The fault is reported. Other rules may report the same plant too."""
    status, faults = planted(plant)
    assert status == 1 and any(f.startswith(start) and message in f for f in faults), faults


@pytest.mark.parametrize("status", [600, 1000])
def test_a1_status_of_a_problem_has_an_upper_limit(status: int) -> None:
    assert_only(lambda _, k: k["problems"]["renewal_limit"].update(status=status), 1,
                "CATALOG: ", f"renewal_limit.status: {status} is greater than the maximum of 599")


@pytest.mark.parametrize("effect", ["replace", "retire"])
def test_a6_patch_allows_two_effects(effect: str) -> None:
    plant = both(PATCH, change("loan.renew", effect=effect, repeat="same_effect"))
    assert_only(plant, 1, "A6 ", f"has the effect {effect}; patch allows modify or transition")


def test_a6_patch_is_for_one_instance() -> None:
    plant = both(PATCH, change("loan.renew", scope="set"), bind(LOAN, "patch", target=None))
    assert_reported(plant, "A6 ", "has scope 'set'; patch needs 'one'")


def test_a11_patch_without_a_body() -> None:
    plant = both(PATCH, bind(LOAN, "patch", inputs=None), lambda c, _: op(c, LOAN, "patch").pop("requestBody"))
    assert_only(plant, 1, "A11 ", "patch needs one")


def test_a13_patch_creates_nothing() -> None:
    assert_only(both(PATCH, respond(LOAN, "patch", "201")), 1, "A13 ", "patch with the effect modify creates nothing")


@pytest.mark.parametrize("effect", ["erase", "retire"])
def test_a13_post_that_creates_nothing(effect: str) -> None:
    other = {} if effect == "erase" else {"effect": effect, "erases": None}
    plant = both(change("loan.erase", **other), move(LOAN, "delete", "post"), respond(LOAN, "post", "201"))
    assert_only(plant, 1, "A13 ", f"post with the effect {effect} creates nothing")


@pytest.mark.parametrize("header", [KEY, param("If-Match", "header", False)], ids=["key", "If-Match"])
def test_a17_options_has_neither_header(header: Node) -> None:
    assert_only(add_param(LOAN, "options", header), 1, "A17 ", "options: the parameter", "is refused without")


def head_job(c: Node, _: Node) -> None:
    get = op(c, JOB, "get")
    c["paths"][JOB]["head"] = copy({k: get[k] for k in ("x-action", "parameters")}) | {
        "operationId": "headJob", "responses": {code: {"description": "Status"} for code in get["responses"]}}


def test_a20_monitor_is_a_get() -> None:
    assert planted(head_job) == (0, [])
    assert_only(both(head_job, bind(RECALL, monitor="headJob")), 1, "A20 ", "'headJob' is not a GET bound to a read")


def test_a20_monitor_is_a_read() -> None:
    assert_reported(change("job.read", effect="compute"), "A20 ", "'getJob' is not a GET bound to a read")


def test_a23_home_read_is_for_one_instance() -> None:
    plant = both(change("loan.read", scope="set"), bind(LOAN, "get", target=None), bind(LOAN, "head", target=None))
    assert_reported(plant, "A23 ", "but no GET reads one library.loan")


def test_a23_home_read_is_a_read() -> None:
    assert_reported(change("loan.read", effect="compute"), "A23 ", "but no GET reads one library.loan")


def test_the_patch_used_here_is_clean() -> None:
    assert planted(PATCH) == (0, [])
