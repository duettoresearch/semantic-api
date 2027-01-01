"""The core fits any domain: it passes on an example without hotels, and holds no hotel term.

A new hotel term needs a new entry in WORDS or PHRASES. The lists are closed and kept by hand.
"""

import re
from pathlib import Path

import pytest
from test_bindings import CATALOG, CONTRACT
from test_lint import ROOT, run

from linter.inputs import load

WORDS = {"hotel", "revenue", "revpar", "adr", "occupancy", "booking", "reservation", "room", "guest", "night",
         "arrival", "forecast", "rate", "accommodation", "ancillary", "loyalty", "rms"}
# Hotel terms made of words that also have a general meaning, such as a property of a schema:
PHRASES = {("stay", "date"), ("length", "of", "stay"), ("property", "local"), ("lead", "time")}
START, END = "<!-- normative:start -->", "<!-- normative:end -->"


def singular(word: str) -> str:
    return "property" if word == "properties" else word.removesuffix("s")


def hotel_terms(text: str) -> list[str]:
    """Every hotel term in the text. Words are split at camelCase and at anything that is not a letter."""
    split = re.sub(r"([a-z])([A-Z])|([A-Z])([A-Z][a-z])", r"\1\3 \2\4", text)
    words = [singular(w) for w in re.findall(r"[a-z]+", split.lower())]
    listed = {singular(w) for w in WORDS}
    found = [w for w in words if w in listed]
    for phrase in PHRASES:
        size = len(phrase)
        found += [" ".join(phrase) for i in range(len(words)) if tuple(words[i:i + size]) == tuple(map(singular, phrase))]
    return found


def normative_part(text: str) -> str:
    """The lines between the two markers. Each marker must stand on its own line exactly once, in order."""
    lines = [line.strip() for line in text.splitlines()]
    assert lines.count(START) == 1, f"expected one line {START}"
    assert lines.count(END) == 1, f"expected one line {END}"
    part = "\n".join(text.splitlines()[lines.index(START) + 1:lines.index(END)])
    assert part.strip(), "the normative part is empty, or its markers are in the wrong order"
    return part


def test_the_core_passes_without_any_hotel_concept() -> None:
    assert all(cid.startswith("library.") for cid in load(CATALOG)["concepts"])
    for file in (CATALOG, CONTRACT):
        assert hotel_terms(file.read_text()) == [], file
    assert run(CONTRACT, CATALOG, "--unreleased")[0] == 0


def test_the_linter_holds_no_hotel_term() -> None:
    files = [ROOT / "lint.py", *sorted((ROOT / "linter").rglob("*.py"))]
    assert len(files) > 10
    assert {str(f.relative_to(ROOT)): t for f in files if (t := hotel_terms(f.read_text()))} == {}


def test_the_normative_part_of_the_profile_holds_no_hotel_term() -> None:
    assert hotel_terms(normative_part((ROOT / "docs/profile.md").read_text())) == []


@pytest.mark.parametrize("text", [
    "The hotel sells.", "ROOM_NIGHT", "roomNight", "RMSClient", "bookings", "property_local", "stayDates",
    "The length of stay", "sumOver: [property, night]", "rates", "leadTime"])
def test_a_planted_hotel_term_is_found(text: str) -> None:
    clean = (ROOT / "linter/catalog.py").read_text()
    assert hotel_terms(clean) == []
    assert hotel_terms(f"{clean}\n# {text}\n")


@pytest.mark.parametrize("text", [
    'schema["properties"]', "A named property of the object", "The old concept stays. Both must stay readable.",
    "additionalProperties", "separate generated operations", "the property stays local", "overnight"])
def test_general_words_are_not_hotel_terms(text: str) -> None:
    assert hotel_terms(text) == []


@pytest.mark.parametrize("text", [
    "text", f"{START}\ntext", f"text\n{END}", f"{END}\ntext\n{START}", f"{START}\n{END}", f"{START}\n{START}\na\n{END}",
    f"see {START}\ntext\n{END}"],
    ids=["none", "no end", "no start", "wrong order", "empty", "two starts", "not on its own line"])
def test_missing_or_misplaced_markers_fail(text: str) -> None:
    with pytest.raises(AssertionError):
        normative_part(text)


def test_only_the_part_between_the_markers_is_read() -> None:
    part = normative_part(f"hotel\n{START}\nThe loan.\n{END}\nroom\n")
    assert part == "The loan."
