"""Walk the whole contract along the accept-list, and refuse every place that is not on it."""

import re
from dataclasses import dataclass, field, replace
from typing import Any

from linter.accepted import (
    BINDING,
    BODY_DATA,
    DATA,
    DIALECTS,
    LEAVES,
    LISTS,
    METRIC,
    NAMES,
    OBJECTS,
    REFERABLE,
    REFERENCE,
    SCALAR,
)
from linter.binding import binding_refusals
from linter.inputs import InputError, Node, escape


@dataclass(frozen=True)
class Body:
    """One media type object, and whether the API itself sends it."""

    label: str
    media: Node
    sent: bool


@dataclass(frozen=True)
class Place:
    """Where the walk is, in words for a message: the operation and the body in it."""

    label: str = ""
    outbound: bool = False  # below a webhook or callback, where the API sends the request
    sent: bool = False
    component: bool = False

    def below(self, kind: str, key: str) -> "Place":
        if kind in ("paths", "webhooks", "callback"):
            return replace(self, label=key, outbound=kind != "paths")
        if kind == "path item":
            return replace(self, label=f"{key} {self.label}")
        if kind == "responses":
            return replace(self, label=f"{self.label} {key}", sent=True)
        if (kind, key) == ("operation", "requestBody"):
            return replace(self, label=f"{self.label} request", sent=self.outbound)
        return self


@dataclass
class Walk:
    """Everything the rules need, collected from the accepted places. Keys and `at` are JSON pointers.

    Why: a rule that looked for its own places could miss one without a word.
    What: visits every object once by its kind; a keyword, name or `$ref` that is not accepted is refused.
    Test: tests/test_accept_list.py
    """

    doc: Node
    schemas: dict[str, Node] = field(default_factory=dict)
    bodies: list[Body] = field(default_factory=list)
    carriers: list[tuple[str, Node]] = field(default_factory=list)  # schemas of parameters and headers
    data: list[tuple[str, Any]] = field(default_factory=list)  # example data outside bodies
    refused: list[str] = field(default_factory=list)
    refs: list[tuple[str, str]] = field(default_factory=list)  # schema references
    used: set[str] = field(default_factory=set)  # components that an operation uses

    def run(self) -> "Walk":
        self.visit("document", self.doc, "#", Place())
        dialect = self.doc.get("jsonSchemaDialect", DIALECTS[0])
        if dialect not in DIALECTS:
            self.refused.append(f"#/jsonSchemaDialect: {dialect!r} is refused; use {DIALECTS[0]}")
        for at, ref in self.refs:
            if ref not in self.schemas:
                self.refused.append(f"{at}: $ref {ref!r} is refused; it does not name an accepted schema")
        self.refuse_cycles()
        if self.refused:
            raise InputError(*dict.fromkeys(self.refused))
        self.bodies = [b for b in self.bodies if b.label not in self.used]
        return self

    def refuse_cycles(self) -> None:
        """Refuse a schema that refers to itself and holds a measure: no example can show every level of it."""
        below: dict[str, list[str]] = {}  # schema -> the schemas inside it, and the one it refers to
        for at in self.schemas:
            parent = at.rpartition("/")[0]
            while parent and parent not in self.schemas:
                parent = parent.rpartition("/")[0]
            below.setdefault(parent, []).append(at)
        for at, ref in self.refs:
            below.setdefault(at, []).append(ref)
        for at, ref in self.refs:
            reached, waiting = {ref}, [ref]
            while waiting:
                new = set(below.get(waiting.pop(), [])) - reached
                reached |= new
                waiting += new
            if at in reached and METRIC in reached:
                self.refused.append(f"{at}: $ref {ref!r} is refused; it makes a schema that refers to itself and "
                                    "holds a measure")

    def visit(self, kind: str, node: Any, at: str, place: Place) -> None:
        if kind in LEAVES:
            self.leaf(kind, node, at)
        elif kind == BINDING:
            self.refused += [f"A2 {line}" for line in binding_refusals(node, at, place.outbound)]
        elif kind == "schema or boolean":
            if not isinstance(node, bool):
                self.visit("schema", node, at, place)
        elif kind in LISTS:
            if not isinstance(node, list):
                self.refused.append(f"{at}: expected a list, found {type(node).__name__}")
                return
            for i, x in enumerate(node):
                self.visit(LISTS[kind], x, f"{at}/{i}", place)
        elif not isinstance(node, dict):
            self.refused.append(f"{at}: expected an object ({kind}), found {type(node).__name__}")
        elif kind in NAMES:
            self.names(kind, node, at, place)
        elif kind in REFERABLE and "$ref" in node:
            self.reference(kind, node, at, place)
        else:
            self.object(kind, node, at, place)

    def leaf(self, kind: str, node: Any, at: str) -> None:
        if kind == DATA:
            self.data.append((at, node))
        elif kind != BODY_DATA:
            many = kind != SCALAR and isinstance(node, list)
            if any(isinstance(x, dict | list) for x in (node if many else [node])):
                self.refused.append(f"{at}: an object or a list is refused here; the linter does not read it")

    def names(self, kind: str, node: Node, at: str, place: Place) -> None:
        rule = NAMES[kind]
        for name, x in node.items():
            here = f"{at}/{escape(name)}"
            if rule.extensions and name.startswith("x-"):
                self.leaf(SCALAR, x, here)
            elif not re.fullmatch(rule.pattern, name):
                self.refused.append(f"{here}: name {name!r} is refused in {kind}")
            elif kind.startswith("component "):
                if here == METRIC and isinstance(x, dict):
                    self.schemas[here] = x
                self.visit("MetricValue" if here == METRIC else rule.holds, x, here, Place(label=here, component=True))
            else:
                self.visit(rule.holds, x, here, place.below(kind, name))

    def object(self, kind: str, node: Node, at: str, place: Place) -> None:
        if kind == "schema":
            self.schemas[at] = node
            if node.get("$ref") == METRIC:
                kind = "$ref to MetricValue"
            if "$ref" in node:
                self.refs.append((at, node["$ref"] if isinstance(node["$ref"], str) else repr(node["$ref"])))
        elif kind == "operation" and isinstance(node.get("operationId"), str):
            place = replace(place, label=node["operationId"])
        elif kind == "media type":
            if "schema" not in node:
                self.refused.append(f"{at}: a body without a schema is refused; its measures cannot be found")
            self.bodies.append(Body(place.label, node, place.sent))
        elif kind in ("parameter", "header") and isinstance(node.get("schema"), dict):
            self.carriers.append((at, node["schema"]))
        for keyword, x in node.items():
            here = f"{at}/{escape(keyword)}"
            if keyword in OBJECTS[kind]:
                self.visit(OBJECTS[kind][keyword], x, here, place.below(kind, keyword))
            else:
                self.refused.append(f"{here}: keyword {keyword!r} is refused; it is not on the accept-list of {kind}")

    def reference(self, kind: str, node: Node, at: str, place: Place) -> None:
        """Accept a reference to a component of the same kind, and read a body under the operation's name."""
        for keyword in node.keys() - REFERENCE.keys():
            self.refused.append(f"{at}/{escape(keyword)}: keyword {keyword!r} is refused beside $ref")
        for keyword in node.keys() & REFERENCE.keys():
            self.leaf(SCALAR, node[keyword], f"{at}/{escape(keyword)}")
        ref, section = node["$ref"], self.doc.get("components", {})
        section = section.get(REFERABLE[kind]) if isinstance(section, dict) else None
        targets = {f"#/components/{REFERABLE[kind]}/{escape(k)}": x for k, x in section.items()} if isinstance(
            section, dict) else {}
        target = targets.get(ref) if isinstance(ref, str) else None
        if place.component and at.count("/") == 3:
            self.refused.append(f"{at}: a component that is only a $ref is refused; name the target directly")
        elif not isinstance(target, dict):
            self.refused.append(f"{at}: $ref {ref!r} is refused; it does not name an entry of "
                                f"components/{REFERABLE[kind]}")
        elif isinstance(target.get("content"), dict):
            self.used.add(ref)
            self.bodies += [Body(place.label, m, place.sent) for m in target["content"].values() if isinstance(m, dict)]
