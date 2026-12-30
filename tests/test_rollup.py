"""Cross-operation conformance vector R1. Only the two specified dates form this partition."""
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import pytest

from lint import lint, load

ROOT = Path(__file__).resolve().parents[1]
DATES = {"2030-03-01", "2030-03-02"}


def example(doc, path):
    return doc["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]["example"]


@pytest.fixture
def pair():
    doc = load(ROOT / "tests/fixtures/openapi.yaml")
    return example(doc, "/bookings/daily"), example(doc, "/bookings/summary")


def reconcile(daily, summary):
    """Compare two already validated results for the same synthetic population."""
    for key in ("qualifiers", "provenance", "semantics"):
        if daily[key] != summary[key]:
            return f"incomparable {key}"
    if summary["qualifiers"]["currency"] is None:
        return "unknown currency"
    rows = [row for row in daily["rows"] if row["stayDate"] in DATES]
    if len(rows) != len(DATES) or {row["stayDate"] for row in rows} != DATES:
        return "incomplete or overlapping partition"
    sums = {}
    for part in ("accommodationRevenue", "physicalCapacity"):
        values = [row[part] for row in rows]
        if any(v["state"] != "present" for v in values + [summary[part]]):
            return "missing component"
        sums[part] = sum(Decimal(str(v["value"])) for v in values)
        if sums[part] != Decimal(str(summary[part]["value"])):
            return f"disagreement on {part}"
    if not sums["physicalCapacity"] or summary["bookingsRevpar"]["state"] != "present":
        return "no comparable ratio"
    expected = sums["accommodationRevenue"] / sums["physicalCapacity"]
    if abs(Decimal(str(summary["bookingsRevpar"]["value"])) - expected) > Decimal("0.005"):
        return "wrong ratio"
    return "consistent"


def test_two_nights(pair):
    assert reconcile(*pair) == "consistent"


def test_internally_consistent_summary_can_still_be_wrong():
    doc = load(ROOT / "tests/fixtures/openapi.yaml")
    summary = example(doc, "/bookings/summary")
    summary["accommodationRevenue"]["value"] = 12000
    summary["bookingsRevpar"]["value"] = 80
    assert not lint(doc, load(ROOT / "catalog/revpar.yaml"), None)
    assert reconcile(example(doc, "/bookings/daily"), summary) == "disagreement on accommodationRevenue"


@pytest.mark.parametrize("key,field,value", [
    ("provenance", "snapshotId", "different"),
    ("qualifiers", "currency", "EUR"),
    ("semantics", "catalogVersion", "2.0.0"),
])
def test_incomparable(pair, key, field, value):
    daily, summary = pair
    changed = deepcopy(summary)
    changed[key][field] = value
    assert reconcile(daily, changed) == f"incomparable {key}"


def test_duplicate_night(pair):
    daily, summary = pair
    daily["rows"].append(daily["rows"][0])
    assert reconcile(daily, summary) == "incomplete or overlapping partition"


def test_missing_night(pair):
    daily, summary = pair
    daily["rows"][0]["physicalCapacity"] = {"state": "not_captured", "value": None}
    assert reconcile(daily, summary) == "missing component"


def test_average_of_ratios(pair):
    daily, summary = pair
    summary["bookingsRevpar"]["value"] = 55
    assert reconcile(daily, summary) == "wrong ratio"
