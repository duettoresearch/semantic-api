"""Concept relationships have separate meanings and separate cycle rules."""
from pathlib import Path

import pytest

from linter.catalog import check_catalog, check_shape
from linter.inputs import load


@pytest.fixture
def concepts():
    catalog = load(Path(__file__).parents[1] / "catalog/revpar.yaml")
    assert not check_shape(catalog)
    assert not check_catalog(catalog)
    return catalog["concepts"]


A = "hotel.bookings.revpar"
B = "hotel.market.revpar"
GROUP = "hotel.rooms_performance"


def test_parent_is_group(concepts):
    concepts[A]["broader"] = B
    assert any("broader must name a group" in e for e in check_catalog({"concepts": concepts}))


@pytest.mark.parametrize("relation", ["broader", "replacedBy", "ratio"])
def test_indirect_cycle(concepts, relation):
    if relation == "ratio":
        concepts[A]["aggregation"]["numerator"] = B
        concepts[B]["aggregation"]["denominator"] = A
    elif relation == "broader":
        concepts["hotel.metrics"] = dict(revision=1, label="Metrics", definition="Measures", broader=GROUP)
        concepts[GROUP]["broader"] = "hotel.metrics"
    else:
        concepts[A][relation] = B
        concepts[B][relation] = A
    errors = check_catalog({"concepts": concepts})
    assert any(f"{relation} cycle" in e for e in errors)


def test_group_hierarchy_and_replacement_are_independent(concepts):
    concepts["hotel.metrics"] = dict(revision=1, label="Metrics", definition="Measures")
    concepts[GROUP]["broader"] = "hotel.metrics"
    concepts["hotel.metrics"]["replacedBy"] = GROUP
    assert not check_catalog({"concepts": concepts})


def test_replacement_preserves_kind(concepts):
    concepts[A]["replacedBy"] = GROUP
    assert any("replacedBy must preserve" in e for e in check_catalog({"concepts": concepts}))
