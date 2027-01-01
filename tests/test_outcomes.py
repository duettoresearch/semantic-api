"""A19 to A24: problems, the accepted answer, its monitor, and the list of available actions."""

from collections.abc import Callable
from typing import Any

import pytest
from test_bindings import (
    CATALOG,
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
from test_methods import OK, both, change, respond

from linter.accepted import METRIC_FORM
from linter.inputs import load

PROBLEM = "application/problem+json"
URI = "https://example.org/problems/"


def schema_of(c: Node, path: str, code: str, method: str = "post") -> Node:
    """The schema of one response, as an inline copy, so a plant changes one operation only."""
    responses = op(c, path, method)["responses"]
    if "$ref" in responses[code]:
        responses[code] = copy(c["components"]["responses"][responses[code]["$ref"].rpartition("/")[2]])
    media = next(iter(responses[code]["content"].values()))
    if "$ref" in media["schema"]:
        media["schema"] = copy(c["components"]["schemas"][media["schema"]["$ref"].rpartition("/")[2]])
    return media["schema"]


def edit(path: str, code: str, method: str, change: Callable[[Node], object]) -> Plant:
    return lambda c, _: change(schema_of(c, path, code, method))


def rename_media(c: Node, _: Node) -> None:
    schema_of(c, RETURN, "409")
    content = op(c, RETURN)["responses"]["409"]["content"]
    content["application/json"] = content.pop(PROBLEM)


# --- A19 ---

@pytest.mark.parametrize(("plant", "message"), [
    (edit(RENEW, "409", "post", lambda s: s["properties"]["type"]["enum"].pop(0)), "409/content"),
    (edit(RENEW, "409", "post", lambda s: s["properties"]["type"]["enum"].append(URI + "other")), "/type/enum is"),
    (edit(RETURN, "409", "post", lambda s: s.pop("required")), "/schema/required does not have 'type'"),
    (edit(RETURN, "409", "post", lambda s: s["properties"].pop("type")), "/properties/type is missing"),
    (edit(RETURN, "409", "post", lambda s: s["properties"]["type"].pop("enum")), "/type/enum is None"),
    (edit(RETURN, "409", "post", lambda s: s.update(oneOf=[{"required": ["title"]}])), "/oneOf is not part"),
    (edit(RETURN, "409", "post", lambda s: s["properties"]["type"].update(pattern="x")), "/pattern is not part"),
    (rename_media, "409 has no body of the type application/problem+json"),
    (respond(RETURN, "post", "409", None), "409 is missing"),
    (both(respond(RETURN, "post", "409", None), respond(RETURN, "post", "4XX")), "409 is missing"),
    (both(respond(RETURN, "post", "409", None), respond(RETURN, "post", "default")), "409 is missing"),
    (respond(LOAN, "put", "428", None), "428 is missing; expected https://example.org/problems/precondition-required"),
    (respond(RENEW, "post", "422", None), "422 is missing"),
    (respond(LOANS, "post", "400", None), "400 is missing"),
    (both(respond(JOB, "get", "403", None)), "403 is missing"),
])
def test_a19_problem_is_not_declared(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A19 ", message)


def test_a19_problem_that_the_catalog_does_not_name() -> None:
    assert_only(lambda _, k: k["problems"].pop("precondition_failed"), 1, "A19 ", "can answer precondition_failed")


def on_set(c: Node, k: Node) -> None:
    """Recall every loan of the library with one call."""
    c["paths"][LOANS + ":recall"] = c["paths"].pop(RECALL)
    op(c, LOANS + ":recall")["parameters"].pop(0)
    bind(LOANS + ":recall", target=None)(c, k)
    change("loan.recall", scope="set", **{"from": None})(c, k)
    get = schema_of(c, LOAN, "200", "get")
    get["properties"]["availableActions"]["items"]["properties"]["action"]["enum"].remove("library.loan.recall")


def test_a19_only_a_deferred_action_on_one_instance_conflicts_with_itself() -> None:
    one = change("loan.recall", **{"from": None})
    assert planted(one) == (0, [])
    conflict = edit(LOANS + ":recall", "409", "post", lambda s: s["properties"]["type"]["enum"].pop(0))
    assert_only(on_set, 1, "A19 ", "loans:recall/post/responses/409")
    assert planted(both(on_set, conflict)) == (0, [])


# --- A20 and A21 ---

@pytest.mark.parametrize(("plant", "message"), [
    (bind(RECALL, monitor="getJobs"), "'getJobs' is not a GET bound to a read"),
    (bind(RECALL, monitor="getLoan"), "'getLoan' is not a GET bound to a read"),
    (bind(RECALL, monitor="recallLoan"), "'recallLoan' is not a GET bound to a read"),
    (bind(RECALL, monitor=None), "monitor is missing; library.loan.recall is deferred"),
    (bind(RENEW, monitor="getJob"), "monitor is refused; library.loan.renew is immediate"),
    (lambda _, k: k["concepts"]["library.job"]["states"].append("paused"), "'getJob' is not a GET bound to a read"),
    (lambda _, k: k["concepts"]["library.job"]["states"].remove("failed"), "'getJob' is not a GET bound to a read"),
])
def test_a20_monitor(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A20 ", message)


@pytest.mark.parametrize(("plant", "message"), [
    (change("job.read", permissions=["job.read", "loan.admin"]), "also needs loan.admin"),
    (change("loan.recall", permissions=["loan.update"]), "also needs job.read"),
    (change("job.read", actors=["staff"]), "does not allow member"),
])
def test_a21_the_caller_can_watch(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A21 ", message)


# --- A22 ---

@pytest.mark.parametrize(("path", "code", "method", "change", "message"), [
    (RECALL, "202", "post", lambda s: s["required"].remove("monitor"), "/required does not have 'monitor'"),
    (RECALL, "202", "post", lambda s: s["properties"]["status"].update(enum=["accepted", "done"]), "/status/enum is"),
    (RECALL, "202", "post", lambda s: s["properties"]["monitor"].pop("format"), "/monitor/format is None"),
    (RECALL, "202", "post", lambda s: s.update(type="array"), "/type is 'array'"),
    (JOB, "200", "get", lambda s: s["properties"]["status"]["enum"].remove("rejected"), "/status/enum is"),
    (JOB, "200", "get", lambda s: s["properties"].pop("effectiveAt"), "/properties/effectiveAt is missing"),
    (JOB, "200", "get", lambda s: s["required"].append("effectiveAt"), "/required has 'effectiveAt'"),
    (JOB, "200", "get", lambda s: s["properties"]["problem"].pop("properties"), "/problem/properties/type is missing"),
    (JOB, "200", "get", lambda s: s.update(oneOf=[{"type": "object"}]), "without oneOf at the top"),
    (JOB, "200", "get", lambda s: s.update(allOf=[{"properties": {"status": {"type": "string"}}}]), "declares status"),
])
def test_a22_other_bodies(path: str, code: str, method: str, change: Callable[[Node], object], message: str) -> None:
    assert_only(edit(path, code, method, change), 1, "A22 ", f"/{method}/responses/{code}/content/", message)


@pytest.mark.parametrize("response", [OK, OK | {"content": {}}])
@pytest.mark.parametrize(("path", "code", "method"), [(RECALL, "202", "post"), (JOB, "200", "get")])
def test_a22_no_body(path: str, code: str, method: str, response: Node) -> None:
    assert_only(respond(path, method, code, response), 1, "A22 ", f"/responses/{code} has no body")


def test_a22_monitor_without_a_200() -> None:
    assert_only(both(respond(JOB, "get", "204"), respond(JOB, "get", "200", None)), 1, "A22 ", "200 has no body")


# --- A23 ---

def cancel(c: Node, k: Node) -> None:
    """An action on the job itself."""
    recall = k["concepts"]["library.loan.return"]
    k["concepts"]["library.job.cancel"] = copy(recall) | {"label": "Cancel a job", "broader": "library.job"}
    action(k, "job.cancel").update({"target": "library.job", "from": ["pending"], "to": "rejected",
                                    "result": {"cardinality": "one", "concept": "library.job"}})
    c["paths"][f"{JOB}:cancel"] = {"post": copy(op(c, RETURN)) | {
        "operationId": "cancelJob", "x-action": {"id": "library.job.cancel", "target": "jobId"},
        "parameters": op(c, JOB, "get")["parameters"]}}


def list_cancel(c: Node, k: Node) -> None:
    cancel(c, k)
    listed = copy(schema_of(c, LOAN, "200", "get")["properties"]["availableActions"])
    listed["items"]["properties"]["action"]["enum"] = ["library.job.cancel"]
    schema_of(c, JOB, "200", "get")["properties"]["availableActions"] = listed


@pytest.mark.parametrize("result", [
    {"cardinality": "many", "concept": "library.job"}, {"cardinality": "one", "concept": "library.loan"}])
def test_a23_entity_without_a_home_read(result: Node) -> None:
    assert_only(both(cancel, change("job.read", result=result)), 1, "A23 ", "library.job has library.job.cancel")


def test_a23_new_entity_with_one_bound_action() -> None:
    def plant(c: Node, k: Node) -> None:
        k["concepts"]["library.copy"] = {"revision": 1, "label": "Copy", "definition": "One copy.", "states": ["here"]}
        k["concepts"]["library.copy.scrap"] = copy(k["concepts"]["library.loan.erase"]) | {
            "label": "Scrap a copy", "broader": "library.copy"}
        action(k, "copy.scrap").update(target="library.copy", erases=["library.copy"])
        c["paths"]["/copies/{copyId}"] = {"delete": copy(op(c, LOAN, "delete")) | {
            "operationId": "scrapCopy", "x-action": {"id": "library.copy.scrap", "target": "copyId"},
            "parameters": [{"name": "copyId", "in": "path", "required": True, "schema": {"type": "string"}}]}}
    assert_only(plant, 1, "A23 ", "library.copy has library.copy.scrap")


def test_a23_an_action_that_the_contract_does_not_bind_needs_no_read() -> None:
    def plant(c: Node, k: Node) -> None:
        cancel(c, k)
        del c["paths"][f"{JOB}:cancel"]
    assert planted(plant) == (0, [])


# --- A24 ---

def listed(change: Callable[[Any], object]) -> Plant:
    return edit(LOAN, "200", "get", lambda s: change(s["properties"]["availableActions"]))


def ids(value: list[str]) -> Callable[[Any], object]:
    return lambda x: x["items"]["properties"]["action"].update(enum=value)


@pytest.mark.parametrize(("plant", "message"), [
    (listed(lambda x: x["items"]["properties"]["action"]["enum"].remove("library.loan.recall")), "/action/enum is"),
    (listed(lambda x: x["items"]["properties"]["action"]["enum"].append("library.loan.borrow")), "/action/enum is"),
    (listed(ids(["library.loan.read"])), "/action/enum is"),
    (listed(lambda x: x["items"]["required"].remove("available")), "/items/required does not have 'available'"),
    (listed(lambda x: x["items"]["required"].append("href")), "/items/required has 'href'"),
    (listed(lambda x: x["items"]["properties"]["reason"].update(enum=["state"])), "/reason/enum is"),
    (listed(lambda x: x.pop("items")), "/availableActions/items is missing"),
    (edit(LOAN, "200", "get", lambda s: (s["properties"].clear(), s.pop("required"))), "availableActions is missing"),
    (edit(LOAN, "200", "get", lambda s: s["allOf"].append({"properties": {"availableActions": {"type": "array"}}})),
     "/allOf: a member declares availableActions"),
    (edit(LOAN, "200", "get", lambda s: s.update(oneOf=[{"type": "object"}])), "without oneOf at the top"),
    (cancel, "~1jobs~1{jobId}/get/responses/200/content"),
    (edit(JOB, "200", "get", lambda s: s["properties"].update(availableActions={"type": "array"})), "belongs only in"),
    (edit(RETURN, "200", "post", lambda s: s["properties"].update(availableActions={"type": "array"})), "belongs only"),
])
def test_a24_list_of_actions(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A24 ", message)


LISTING: Node = OK | {"content": {"application/json": {"schema": {"type": "object", "properties": {
    "availableActions": {"type": "array"}}}}}}


def home_read_answers(code: str) -> Plant:
    """A response of the home read that holds the list. Its HEAD declares the same status."""
    return both(respond(LOAN, "get", code, LISTING), respond(LOAN, "head", code))


@pytest.mark.parametrize(("plant", "place"), [
    (edit(RETURN, "409", "post", lambda s: s["properties"].update(availableActions={"type": "array"})), "409"),
    (home_read_answers("404"), "get/responses/404"),
    (home_read_answers("4XX"), "get/responses/4XX"),
    (respond(RETURN, "post", "default", LISTING), "post/responses/default"),
    (home_read_answers("default"), "get/responses/default"),
    (respond(LOAN, "options", "default", LISTING), "options/responses/default"),
], ids=["problem", "error of the home read", "range", "default", "default of the home read", "OPTIONS"])
def test_a24_no_list_in_an_error_or_a_default_response(plant: Plant, place: str) -> None:
    assert_only(plant, 1, "A24 ", f"{place} declares availableActions; it belongs only in")


@pytest.mark.parametrize("response", [OK, OK | {"content": {}}])
def test_a24_home_read_without_a_body(response: Node) -> None:
    assert_only(respond(LOAN, "get", "200", response), 1, "A24 ", "200 has no body")


def test_a_monitor_may_list_an_action_of_its_own() -> None:
    assert planted(list_cancel) == (0, [])


# --- A25 ---

def test_a25_a_catalog_with_a_measure_needs_one_in_the_contract() -> None:
    def plant(_: Node, k: Node) -> None:
        k |= {"dimensions": ["day"], "datasets": ["main"]}
        k["concepts"]["library.loans"] = {
            "revision": 1, "label": "Number of loans", "definition": "Loans.", "broader": "library.loan", "source": "x",
            "unit": {"kind": "count", "code": "loan"}, "aggregation": {"kind": "sum", "sumOver": ["day"]},
            "qualifiers": {}}
    assert_only(plant, 1, "CONTRACT: no response carries a MetricValue")
    assert "dimensions" not in load(CATALOG)


def test_an_action_is_not_a_measure_in_a_response() -> None:
    def plant(c: Node, _: Node) -> None:
        c["components"]["schemas"] |= {"MetricValue": METRIC_FORM, "Tile": {"type": "object", "properties": {
            "tile": {"$ref": "#/components/schemas/MetricValue", "x-concept": "library.loan.renew"}}}}
    assert_only(plant, 1, "T6 ", "names library.loan.renew, which is an action, not a measure")
