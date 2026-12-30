"""Read one YAML or JSON file strictly, or raise InputError."""

from pathlib import Path
from typing import Any

import yaml

Node = dict[str, Any]  # parsed YAML has no narrower static type


class InputError(Exception):
    """An input the linter cannot read or cannot check. Each argument is one message."""


STR, MERGE = "tag:yaml.org,2002:str", "tag:yaml.org,2002:merge"


def check_keys(node: yaml.Node | None, seen: set[int]) -> None:
    """Refuse duplicate and non-text keys in the whole file, before PyYAML merges or drops any of them.

    It reads the parsed nodes, because a merge key (`<<`) hides the keys of the merged mapping later on.
    """
    if node is None or id(node) in seen:
        return
    seen.add(id(node))
    if isinstance(node, yaml.SequenceNode):
        for item in node.value:
            check_keys(item, seen)
    elif isinstance(node, yaml.MappingNode):
        keys: set[str] = set()
        for key, value in node.value:
            if key.tag not in (STR, MERGE):
                raise yaml.constructor.ConstructorError(
                    None, None, f"key {key.value!r} is not a string; quote it", key.start_mark)
            name = f"{key.tag} {key.value}"  # the text "<<" is not a merge key
            if name in keys:
                raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key.value!r}", key.start_mark)
            keys.add(name)
            check_keys(value, seen)


def load(path: Path) -> Node:
    """Read one YAML or JSON mapping, or raise InputError."""
    try:
        text = path.read_text(encoding="utf-8")
        check_keys(yaml.compose(text, Loader=yaml.SafeLoader), set())
        data = yaml.safe_load(text)
    except (OSError, ValueError, yaml.YAMLError) as e:  # ValueError: bad UTF-8, or a number too long to parse
        raise InputError(f"{path}: cannot read: {' '.join(str(e).split())}") from e
    if not isinstance(data, dict):
        raise InputError(f"{path}: expected a mapping, found {type(data).__name__}")
    return data


def escape(name: str) -> str:
    """One name as a part of a JSON pointer."""
    return name.replace("~", "~0").replace("/", "~1")
