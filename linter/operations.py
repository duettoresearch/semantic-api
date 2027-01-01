"""The operations under `paths`, each with its action, its parameters, its body and its responses."""

from dataclasses import dataclass
from typing import Any

from linter.examples import target
from linter.inputs import Node, escape

METHODS = ("get", "head", "options", "post", "put", "patch", "delete", "trace")


@dataclass(frozen=True)
class Operation:
    """One operation of a contract that the walk accepted, so every shape and reference in it is known."""

    doc: Node
    path: str
    method: str
    node: Node
    action: Node | None  # None: no x-action, the protocol form, or an id that names no action

    @property
    def at(self) -> str:
        return f"#/paths/{escape(self.path)}/{self.method}"

    @property
    def binding(self) -> Node:
        return self.node.get("x-action", {})

    @property
    def params(self) -> dict[tuple[str, str], Node]:
        """(in, name) -> parameter, with those of the path item. Header names have no case."""
        both = [*self.doc["paths"][self.path].get("parameters", []), *self.node.get("parameters", [])]
        found = {}
        for param in (resolve(self.doc, p) for p in both):
            name = param["name"].casefold() if param["in"] == "header" else param["name"]
            found[param["in"], name] = param
        return found

    @property
    def body(self) -> Node | None:
        return resolve(self.doc, self.node["requestBody"]) if "requestBody" in self.node else None

    @property
    def responses(self) -> dict[str, Node]:
        return {code: resolve(self.doc, r) for code, r in self.node.get("responses", {}).items()
                if not code.startswith("x-")}

    @property
    def successes(self) -> set[str]:
        return {code for code in self.responses if code.startswith("2")}


def resolve(doc: Node, node: Any) -> Any:
    """The object itself, or the component it names. The walk refuses a component that is only a reference."""
    return target(doc, node["$ref"]) if "$ref" in node else node


def operations(doc: Node, catalog: Node) -> list[Operation]:
    """Every operation under `paths`, in the order of the document."""
    concepts = catalog["concepts"]
    found = []
    for path, item in doc.get("paths", {}).items():
        if path.startswith("x-"):
            continue
        for method, node in item.items():
            if method in METHODS:
                cid = node.get("x-action", {}).get("id")
                found.append(Operation(doc, path, method, node, concepts.get(cid, {}).get("action")))
    return found


def direct(doc: Node, schema: Node) -> Node | None:
    """The schema itself, or the component it names directly. None for a longer chain, or for keywords beside $ref."""
    ref = schema.get("$ref")
    if ref is None:
        return schema
    if ref.count("/") != 3 or schema.keys() - {"$ref", "title", "description", "deprecated"}:
        return None
    aimed = target(doc, ref)
    return None if "$ref" in aimed else aimed
