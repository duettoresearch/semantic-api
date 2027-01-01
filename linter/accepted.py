"""The accept-list: every OpenAPI keyword and location the linter understands.

`linter/walk.py` refuses whatever is not listed here. To accept a new keyword, add it here, make the
linter check what the keyword can carry, and add a test that a wrong measure behind it is caught.
"""

from typing import Any, NamedTuple

METRIC = "#/components/schemas/MetricValue"
DIALECTS = ("https://json-schema.org/draft/2020-12/schema", "https://spec.openapis.org/oas/3.1/dialect/base")

# Kinds of value that hold no OpenAPI object:
SCALAR = "scalar"  # text, a number, true, false or null
SCALARS = "scalars"  # a scalar or a list of scalars
DATA = "data"  # free example data; it must not hold a measure
BINDING = "binding"  # an `x-action`; linter/binding.py checks its form
BODY_DATA = "body data"  # an example of a body; linter/examples.py checks its measures
LEAVES = {SCALAR, SCALARS, DATA, BODY_DATA}

# The one accepted definition of MetricValue, from section 6 of docs/profile.md.
# Only titles and descriptions may differ.
METRIC_FORM: dict[str, Any] = {
    "type": "object",
    "required": ["state", "value"],
    "properties": {
        "state": {"type": "string", "enum": ["present", "not_captured", "not_applicable", "unavailable"]},
        "value": {"type": ["number", "null"]},
        "reason": {"type": "string"},
    },
    "oneOf": [
        {"properties": {"state": {"const": "present"}, "value": {"type": "number"}}},
        {"properties": {"state": {"enum": ["not_captured", "not_applicable", "unavailable"]},
                        "value": {"type": "null"}}},
    ],
}


class Names(NamedTuple):
    """An object whose keys are free names, limited by `pattern`, that all hold the same kind."""

    holds: str
    pattern: str = r"[\s\S]*"
    extensions: bool = False  # allow `x-` keys, with a scalar value only


def _all(kind: str, *keywords: str) -> dict[str, str]:
    return dict.fromkeys(keywords, kind)


_ANNOTATIONS = _all(SCALAR, "title", "description", "deprecated")
_LIMITS = _all(SCALAR, "format", "pattern", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
               "minLength", "maxLength", "minItems", "maxItems", "uniqueItems", "minProperties", "maxProperties")

# Kind of object -> keyword -> kind of its value.
OBJECTS: dict[str, dict[str, str]] = {
    "document": _all(SCALAR, "openapi", "jsonSchemaDialect") | {
        "info": "info", "servers": "servers", "tags": "tags", "security": "security",
        "paths": "paths", "webhooks": "webhooks", "components": "components"},
    "info": _all(SCALAR, "title", "summary", "description", "termsOfService", "version") | {
        "contact": "contact", "license": "license"},
    "contact": _all(SCALAR, "name", "url", "email"),
    "license": _all(SCALAR, "name", "url", "identifier"),
    "server": _all(SCALAR, "url", "description"),
    "tag": _all(SCALAR, "name", "description"),
    "path item": _all(SCALAR, "summary", "description") | {"parameters": "parameters"} | _all(
        "operation", "get", "put", "post", "delete", "options", "head", "patch", "trace"),
    "operation": _all(SCALAR, "operationId", "summary", "description", "deprecated") | {
        "tags": SCALARS, "security": "security", "parameters": "parameters", "requestBody": "request body",
        "responses": "responses", "callbacks": "callbacks", "x-action": BINDING},
    "components": {
        "schemas": "component schemas", "responses": "component responses", "parameters": "component parameters",
        "requestBodies": "component request bodies", "headers": "component headers",
        "securitySchemes": "component security schemes"},
    "security scheme": _all(SCALAR, "type", "description", "name", "in", "scheme", "bearerFormat"),
    "parameter": _all(SCALAR, "name", "in", "description", "required", "deprecated", "style", "explode") | {
        "schema": "schema", "example": DATA},
    "header": _all(SCALAR, "description", "required", "deprecated", "style", "explode") | {
        "schema": "schema", "example": DATA},
    "request body": _all(SCALAR, "description", "required") | {"content": "content"},
    "response": _all(SCALAR, "description") | {"headers": "headers", "content": "content"},
    "media type": {"schema": "schema", "example": BODY_DATA, "examples": "examples"},
    "example": _all(SCALAR, "summary", "description") | {"value": BODY_DATA},
    "schema": _ANNOTATIONS | _LIMITS | _all(SCALAR, "$ref", "x-concept") | _all(SCALARS, "type", "required") | _all(
        DATA, "enum", "const", "default", "example", "examples") | {
        "properties": "properties", "items": "schema", "additionalProperties": "schema or boolean",
        "allOf": "schemas", "oneOf": "schemas"},
    "$ref to MetricValue": _ANNOTATIONS | _all(SCALAR, "$ref", "x-concept"),
    # The definition of MetricValue. It has no place for a second number.
    "MetricValue": _ANNOTATIONS | _all(SCALARS, "type", "required") | {
        "additionalProperties": SCALAR, "properties": "MetricValue properties", "oneOf": "MetricValue branches"},
    "MetricValue field": _ANNOTATIONS | _all(SCALARS, "type", "enum") | {"const": SCALAR},
}

# Kinds that may be a reference instead -> the component section that the reference must name.
REFERABLE = {"response": "responses", "parameter": "parameters", "request body": "requestBodies", "header": "headers"}
REFERENCE = _all(SCALAR, "$ref", "summary", "description")

NAMES: dict[str, Names] = {
    "paths": Names("path item", r"/[\s\S]*", extensions=True),
    "webhooks": Names("path item"),
    "callbacks": Names("callback"),
    "callback": Names("path item", r"(?!x-)[\s\S]*"),
    "responses": Names("response", r"[1-5]([0-9][0-9]|XX)|default", extensions=True),
    "content": Names("media type"),
    "headers": Names("header"),
    "examples": Names("example"),
    "properties": Names("schema"),
    "component schemas": Names("schema"),
    "component responses": Names("response"),
    "component parameters": Names("parameter"),
    "component request bodies": Names("request body"),
    "component headers": Names("header"),
    "component security schemes": Names("security scheme"),
    "security requirement": Names(SCALARS),
    "MetricValue properties": Names("MetricValue field", "state|value|reason"),
}

LISTS = {"servers": "server", "tags": "tag", "security": "security requirement", "parameters": "parameter",
         "schemas": "schema", "MetricValue branches": "MetricValue"}
