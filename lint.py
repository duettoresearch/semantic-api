"""Lint an OpenAPI contract against a concept catalog (rules: docs/profile.md).

Usage: lint.py CONTRACT CATALOG (--released OLD_CATALOG | --unreleased)
Exit status: 0 clean, 1 a rule is broken, 2 an input cannot be read or checked.
T1 to T9 are the faults listed in README.md, "What the linter proves".
A1 to A26 are the rules for actions. They apply when the catalog or the contract has an action.
"""

import argparse
import sys
from pathlib import Path

from linter.action_rules import rules_apply
from linter.catalog import check_catalog, check_compat, check_shape
from linter.contract import check_contract
from linter.inputs import InputError, Node, load
from linter.states import ratio_states

__all__ = ["lint", "load", "main", "ratio_states"]


def lint(contract: Node, catalog: Node, released: Node | None) -> list[str]:
    """Return every fault found; an empty list means clean."""
    old = [released] if released is not None else []
    if errs := check_shape(catalog) + [f"released {e}" for o in old for e in check_shape(o, released=True)]:
        return errs
    compat = [e for o in old for e in check_compat(catalog, o)]
    if errs := check_catalog(catalog) + [f"released {e}" for o in old for e in check_catalog(o)]:
        return errs + compat
    return check_contract(contract, catalog) + compat


def main() -> int:
    parser = argparse.ArgumentParser(description="Lint an OpenAPI contract against a concept catalog.")
    parser.add_argument("contract", type=Path)
    parser.add_argument("catalog", type=Path)
    baseline = parser.add_mutually_exclusive_group(required=True)
    baseline.add_argument("--released", type=Path, help="last released catalog; runs T7 to T9")
    baseline.add_argument("--unreleased", action="store_true", help="no catalog is released yet; T7 to T9 do not apply")
    args = parser.parse_args()
    try:
        released = load(args.released) if args.released else None
        contract, catalog = load(args.contract), load(args.catalog)
        errs = lint(contract, catalog, released)
    except (InputError, RecursionError) as e:
        print("\n".join(f"INPUT: {message}" for message in e.args))
        return 2
    except Exception as e:  # noqa: BLE001 - an input the linter cannot handle must fail, without a traceback
        print(f"INPUT: cannot check this input: {type(e).__name__}")
        return 2
    if errs:
        print("\n".join(errs))
        print(f"FAILED: {len(errs)} fault(s)")
        return 1
    checked = "T1 to T9" if released else "T1 to T6"
    if rules_apply(contract, catalog):
        checked += " and A1 to A26" if released else " and A1 to A25"
    print(f"OK: contract and catalog are clean; checked {checked}{'' if released else ' (no released catalog)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
