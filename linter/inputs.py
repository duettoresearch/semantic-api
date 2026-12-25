"""Read one YAML or JSON file strictly, or raise InputError."""

from collections.abc import Hashable
from pathlib import Path
from typing import Any

import yaml

Node = dict[str, Any]  # parsed YAML has no narrower static type


class InputError(Exception):
    """An input the linter cannot read or cannot check. Each argument is one message."""


class StrictLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate keys, which PyYAML would drop without a word."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen: set[str] = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=True)
            if not isinstance(key, str):
                raise yaml.constructor.ConstructorError(
                    None, None, f"key {key!r} is not a string; quote it", key_node.start_mark)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load(path: Path) -> Node:
    """Read one YAML or JSON mapping, or raise InputError."""
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=StrictLoader)  # noqa: S506 - SafeLoader subclass
    except (OSError, ValueError, yaml.YAMLError) as e:  # ValueError: bad UTF-8, or a number too long to parse
        raise InputError(f"{path}: cannot read: {' '.join(str(e).split())}") from e
    if not isinstance(data, dict):
        raise InputError(f"{path}: expected a mapping, found {type(data).__name__}")
    return data
