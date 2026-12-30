"""A8, A9, A10, A12 and A15 to A18: target, inputs, headers and permission."""

from typing import Any

import pytest
from test_bindings import JOB, LOAN, LOANS, RECALL, RENEW, RETURN, Node, Plant, assert_only, bind, op, planted
from test_methods import both, change, respond

JSON = "application/json"
KEY = {"$ref": "#/components/parameters/IdempotencyKey"}


def param(name: str, where: str = "query", required: bool = True) -> Node:
    return {"name": name, "in": where, "required": required, "schema": {"type": "string"}}


def add_param(path: str, method: str, *params: Node) -> Plant:
    return lambda c, _: op(c, path, method).setdefault("parameters", []).extend(params)


def body(path: str, method: str = "post", **fields: Any) -> Plant:
    """Set fields of the schema of a request body. A field set to None is removed."""
    def plant(c: Node, _: Node) -> None:
        schema = next(iter(op(c, path, method)["requestBody"]["content"].values()))["schema"]
        schema.update(fields)
        for key in [k for k, v in fields.items() if v is None]:
            del schema[key]
    return plant


@pytest.mark.parametrize(("plant", "message"), [
    (bind(LOANS, target="loanId"), "x-action/target is refused; library.loan.borrow has the scope set"),
    (bind(RETURN, target=None), "x-action/target is missing; library.loan.return has the scope one"),
    (both(bind(RETURN, target="view"), add_param(RETURN, "post", param("view", required=False))),
     "x-action/target: 'view' is not a path parameter"),
])
def test_a8_target(plant: Plant, message: str) -> None:
    got, faults = planted(plant)
    assert got == 1 and any(f.startswith("A8 ") and message in f for f in faults), faults
    assert all(f.startswith("A8 ") or "'loanId' is required, but no input" in f for f in faults), faults


@pytest.mark.parametrize(("plant", "message"), [
    (bind(RENEW, inputs={"days": {"in": "body", "name": "dayz"}}), "the request body has no property 'dayz'"),
    (bind(RENEW, inputs={"days": {"in": "query", "name": "days"}}), "query has no parameter 'days'"),
    (bind(RENEW, inputs={"day": {"in": "body", "name": "days"}}), "library.loan.renew has no such input"),
    (bind(RETURN, inputs={"note": {"in": "body", "name": "note"}}), "library.loan.return has no such input"),
    (body(LOANS, required=["item"]), "the body property 'member' is not"),
    (both(change("loan.renew", inputs={"days": {"required": True}}), body(RENEW, required=["days"])),
     "requestBody.required is not true"),
    (both(bind(LOANS, inputs={"member": {"in": "body", "name": "member"}}), body(LOANS, required=["member"])),
     "the required input item is not mapped"),
])
def test_a9_inputs(plant: Plant, message: str) -> None:
    got, faults = planted(plant)
    assert got == 1 and any(f.startswith("A9 ") and message in f for f in faults), faults
    assert all(f.startswith("A9 ") for f in faults), faults


def test_a9_required_input_in_an_optional_parameter() -> None:
    plant = both(change("loan.return", inputs={"desk": {"required": True}}),
                 bind(RETURN, inputs={"desk": {"in": "query", "name": "desk"}}),
                 add_param(RETURN, "post", param("desk", required=False)))
    assert_only(plant, 1, "A9 ", "the query parameter 'desk' is not")


def test_a9_checks_every_media_type_of_a_body() -> None:
    def plant(c: Node, _: Node) -> None:
        op(c, RENEW)["requestBody"]["content"]["application/x-www-form-urlencoded"] = {
            "schema": {"type": "object", "properties": {"other": {"type": "string"}}}}
    assert_only(plant, 1, "A9 ", "the request body has no property 'days'")


def two_inputs(**places: Node) -> Plant:
    """Renew the loan with these inputs. All are optional, so only their places can be wrong."""
    return both(change("loan.renew", inputs={role: {"required": False} for role in places}),
                bind(RENEW, inputs=places))


BODY_DAYS, QUERY_DAYS = {"in": "body", "name": "days"}, {"in": "query", "name": "days"}
TARGET = {"in": "path", "name": "loanId"}


def test_a9_two_inputs_with_one_field() -> None:
    assert_only(two_inputs(days=BODY_DAYS, limit=BODY_DAYS), 1, "A9 ",
                "/inputs/limit: the body field 'days' is mapped to the input days already; the input limit needs")
    query = add_param(RENEW, "post", param("days", required=False))
    assert_only(both(query, two_inputs(days=QUERY_DAYS, limit=QUERY_DAYS)), 1, "A9 ",
                "the query field 'days' is mapped")


def test_a9_two_required_inputs_with_one_field() -> None:
    plant = both(bind(LOANS, inputs=dict.fromkeys(("item", "member"), {"in": "body", "name": "item"})),
                 body(LOANS, required=["item"]))
    assert_only(plant, 1, "A9 ", "/inputs/member: the body field 'item' is mapped to the input item already")


def test_a9_input_in_the_parameter_of_the_target() -> None:
    assert_only(two_inputs(days=TARGET), 1, "A9 ", "/inputs/days: the path parameter 'loanId' is the target already; "
                "the input days needs a field of its own")
    required = both(change("loan.renew", inputs={"days": {"required": True}}), bind(RENEW, inputs={"days": TARGET}))
    assert_only(required, 1, "A9 ", "/inputs/days: the path parameter 'loanId' is the target already")


def test_a9_one_name_in_two_places_is_two_fields() -> None:
    query = add_param(RENEW, "post", param("days", required=False), param("loanId", required=False))
    assert planted(both(query, two_inputs(days=BODY_DAYS, limit=QUERY_DAYS))) == (0, [])
    assert planted(both(query, two_inputs(days=BODY_DAYS, limit=TARGET | {"in": "query"}))) == (0, [])


def test_a9_a_field_shared_on_get_and_its_head_is_one_fault() -> None:
    view = {"in": "query", "name": "view"}
    fields = {"view": view, "language": view}
    plant = both(change("loan.read", inputs={role: {"required": False} for role in fields}),
                 bind(LOAN, "get", inputs=fields), bind(LOAN, "head", inputs=fields),
                 lambda c, _: c["paths"][LOAN]["parameters"].append(param("view", required=False)))
    assert_only(plant, 1, "A9 ", "/get/x-action/inputs/language: the query field 'view'")


def test_a9_names_of_fields_have_case() -> None:
    assert_only(two_inputs(days=BODY_DAYS, limit={"in": "body", "name": "Days"}), 1, "A9 ", "no property 'Days'")


@pytest.mark.parametrize("place", [
    {"in": "header", "name": "Idempotency-Key"}, {"in": "header", "name": "if-match"}, {"in": "Body", "name": "days"},
    {"in": "PATH", "name": "loanId"}])
def test_an_input_cannot_reach_a_header_or_a_place_in_another_case(place: Node) -> None:
    assert_only(two_inputs(days=place), 2, "A2 #/paths/", f"/inputs/days/in: {place['in']!r} is refused")


@pytest.mark.parametrize(("plant", "message"), [
    (add_param(RENEW, "post", param("dryRun")), "the query field 'dryRun'"),
    (add_param(RENEW, "post", param("X-Branch", "header")), "the header field 'x-branch'"),
    (add_param(RENEW, "post", param("session", "cookie")), "the cookie field 'session'"),
    (body(RENEW, required=["reason"]), "the body field 'reason'"),
    (lambda c, _: c["paths"][RETURN].update(parameters=[param("dryRun")]), "the query field 'dryRun'"),
])
def test_a10_required_field_without_a_meaning(plant: Plant, message: str) -> None:
    assert_only(plant, 1, "A10 ", message)


def test_a10_optional_fields_and_options_are_free() -> None:
    assert planted(add_param(RENEW, "post", param("verbose", required=False))) == (0, [])


@pytest.mark.parametrize(("plant", "message"), [
    (body(RENEW, oneOf=[{"required": ["days"]}]), "/schema: this form is refused"),
    (body(RENEW, allOf=[{"type": "object"}]), "/schema: this form is refused"),
    (body(RENEW, type=None), "/schema: this form is refused"),
    (body(RENEW, properties=None), "/schema: this form is refused"),
    (body(LOAN, "put", description="Ok", required=["dueDate"]), "/schema: this form is refused"),
    (both(body(LOAN, "put", **{"$ref": "#/components/schemas/Alias"}), lambda c, _: c["components"]["schemas"].update(
        Alias={"$ref": "#/components/schemas/LoanCorrection"})), "/schema: this form is refused"),
    (lambda c, _: op(c, RENEW)["requestBody"].update(content={}), "a body without a media type is refused"),
])
def test_a12_body_in_another_form(plant: Plant, message: str) -> None:
    assert_only(plant, 2, "A12 #/paths/", "/requestBody", message)


def patch(media: str) -> Plant:
    """Renew the loan with a PATCH on the loan itself, with this media type."""
    def plant(c: Node, _: Node) -> None:
        node = c["paths"].pop(RENEW)["post"]
        node["parameters"].pop(0)
        node["requestBody"]["content"] = {media: node["requestBody"]["content"].pop(JSON)}
        c["paths"][LOAN]["patch"] = node
    return plant


def test_a12_patch_media_type() -> None:
    assert planted(patch("application/merge-patch+json")) == (0, [])
    assert_only(patch("application/json-patch+json"), 2, "A12 ", "'application/json-patch+json' is not yet supported")
    assert_only(patch(JSON), 2, "A12 ", "patch/requestBody/content/application~1json: media type")


def without_key(path: str) -> Plant:
    """Remove the key, its header and its problems."""
    def plant(c: Node, k: Node) -> None:
        bind(path, idempotencyKey=None)(c, k)
        op(c, path)["parameters"].remove(KEY)
        for code in ("400", "422"):
            respond(path, "post", code, None)(c, k)
        schema = op(c, path)["responses"]["409"]["content"]["application/problem+json"]["schema"]
        schema["properties"]["type"]["enum"].remove("https://example.org/problems/key-in-progress")
    return plant


def test_a15_key() -> None:
    assert planted(without_key(RENEW)) == (0, [])
    assert_only(without_key(RECALL), 1, "A15 ", "a deferred action needs idempotencyKey")
    for method, path in (("delete", LOAN), ("get", JOB), ("put", LOAN)):
        got, faults = planted(both(bind(path, method, idempotencyKey="required"), add_param(path, method, KEY)))
        assert got == 1 and any(f.startswith("A15 ") and "is refused" in f for f in faults), faults


def test_a16_if_match_needs_a_read_on_the_path() -> None:
    match = param("If-Match", "header")
    got, faults = planted(both(bind(RENEW, ifMatch="required"), add_param(RENEW, "post", match)))
    assert got == 1 and [f for f in faults if f.startswith("A16 ")], faults
    got, faults = planted(both(bind(LOAN, "get", ifMatch="required"), add_param(LOAN, "get", match)))
    assert got == 1 and [f for f in faults if f.startswith("A16 ")], faults


def test_a16_a_get_that_computes_is_not_a_read() -> None:
    got, faults = planted(change("loan.read", effect="compute"))
    assert got == 1 and [f for f in faults if f.startswith("A16 ") and "/put/" in f], faults


@pytest.mark.parametrize(("plant", "message"), [
    (lambda c, _: op(c, LOAN, "put")["parameters"][0].update(required=False), "If-Match must be a required header"),
    (lambda c, _: op(c, LOAN, "put").pop("parameters"), "If-Match must be a required header"),
    (lambda c, _: op(c, RENEW)["parameters"].remove(KEY), "Idempotency-Key must be a required header"),
    (add_param(RENEW, "post", param("if-match", "header")), "the parameter If-Match is refused without ifMatch"),
    (add_param(RENEW, "post", param("If-Match", "header", False)), "the parameter If-Match is refused"),
    (add_param(RETURN, "post", param("idempotency-key", "header", False)), "the parameter Idempotency-Key is refused"),
    (lambda c, _: op(c, LOAN, "put")["parameters"][0].update({"in": "query"}), "If-Match must be a required header"),
])
def test_a17_header_and_binding_go_together(plant: Plant, message: str) -> None:
    got, faults = planted(plant)
    assert got == 1 and any(f.startswith("A17 ") and message in f for f in faults), faults
    assert all(f.startswith("A17 ") or "the query field 'If-Match'" in f for f in faults), faults


@pytest.mark.parametrize("security", [[{}], [], [{"bearer": []}, {}]])
def test_a18_anonymous_call(security: list[Node]) -> None:
    assert_only(lambda c, _: op(c, RENEW).update(security=security), 1, "A18 ", "renew/post: library.loan.renew")


def test_a18_no_security_in_the_document() -> None:
    got, faults = planted(lambda c, _: c.pop("security"))
    assert got == 1 and len(faults) == 9 and all(f.startswith("A18 ") for f in faults), faults



def deferred_erase(c: Node, k: Node) -> None:
    """The DELETE of a loan answers 202, with a key and a monitor."""
    change("loan.erase", completion="deferred", permissions=["loan.admin", "job.read"])(c, k)
    recall = op(c, RECALL)
    bind(LOAN, "delete", idempotencyKey="required", monitor="getJob")(c, k)
    op(c, LOAN, "delete").update(parameters=[KEY], responses=recall["responses"])


def test_a_deferred_delete_is_allowed_and_needs_the_key() -> None:
    assert planted(deferred_erase) == (0, [])
    got, faults = planted(both(deferred_erase, bind(LOAN, "delete", idempotencyKey=None)))
    assert got == 1 and any(f.startswith("A15 ") and "a deferred action needs" in f for f in faults), faults
    assert {f[:4] for f in faults} == {"A15 ", "A17 ", "A19 "}, faults  # its header and its problems go with it


def test_a_deferred_put_is_allowed() -> None:
    def plant(c: Node, k: Node) -> None:
        change("loan.correct", completion="deferred", permissions=["loan.update", "job.read"])(c, k)
        bind(LOAN, "put", idempotencyKey="required", monitor="getJob")(c, k)
        put = op(c, LOAN, "put")
        put["parameters"].append(KEY)
        put["responses"] = {k: v for k, v in put["responses"].items() if k != "200"} | op(c, RECALL)["responses"]
    assert planted(plant) == (0, [])
