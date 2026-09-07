"""The meta-test: every requirement takes exactly one verification route.

NFR-20 verifies itself here. The routing table in docs/05-verification.md says
how each ID is verified; this reads the tables in 02 and 03, reads that routing
table, and fails if an ID is unrouted or if one routed to an automated test has
no test naming it.

It lives with the tests rather than in CI config because a requirement that
lost its test should fail the same run that dropped it.
"""

import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[2] / "docs"
TESTS = Path(__file__).resolve().parent

ID = re.compile(r"\b(N?FR-\d+)\b")
RANGE = re.compile(r"\b(N?FR)-(\d+)\s+to\s+\1-(\d+)\b")
AUTOMATED = "Automated test naming the ID"


def _rows(text: str) -> list[list[str]]:
    """Every markdown table row, as its cells."""
    return [
        [cell.strip() for cell in line.split("|")[1:-1]]
        for line in text.splitlines()
        if line.startswith("|")
    ]


def _ids(text: str) -> set[str]:
    """The IDs a cell names, expanding 'FR-1 to FR-12' into its members."""
    found = set(ID.findall(text))
    for prefix, low, high in RANGE.findall(text):
        found |= {f"{prefix}-{n}" for n in range(int(low), int(high) + 1)}
    return found


def declared() -> dict[str, str]:
    """Every ID declared in 02 and 03, mapped to its MVP column.

    A declaration is a table row whose first cell is the ID and whose last is
    yes or later, which is what separates a requirement from a mention of one.
    """
    out = {}
    for name in ("02-functional-requirements.md", "03-nonfunctional-requirements.md"):
        for cells in _rows((DOCS / name).read_text(encoding="utf-8")):
            if len(cells) >= 3 and ID.fullmatch(cells[0]) and cells[-1] in ("yes", "later"):
                out[cells[0]] = cells[-1]
    return out


def routes() -> dict[str, set[str]]:
    """The routing table in 05, as route name to the IDs it carries."""
    text = (DOCS / "05-verification.md").read_text(encoding="utf-8")
    table = text.split("## What verifies what")[1].split("## Layer 1")[0]
    return {
        cells[0]: _ids(cells[1])
        for cells in _rows(table)
        if len(cells) >= 3 and ID.search(cells[1])
    }


def named_by_a_test() -> set[str]:
    """Every ID any test file names, in a name, a docstring, or a comment."""
    return _ids("\n".join(p.read_text(encoding="utf-8") for p in TESTS.glob("*.py")))


def test_every_mvp_requirement_takes_a_route():
    """NFR-20: every FR and NFR marked yes is verified by exactly one route in
    the verification routing table."""
    mvp = {name for name, column in declared().items() if column == "yes"}
    routed = routes()

    all_routed = set().union(*routed.values())
    assert sorted(mvp - all_routed) == [], "declared, MVP, and routed nowhere"

    for name in sorted(mvp):
        carrying = [route for route, ids in routed.items() if name in ids]
        assert len(carrying) == 1, f"{name} takes {len(carrying)} routes, not one"


def test_every_automated_route_is_named_by_a_test():
    """NFR-20: behavioural requirements route to an automated test naming
    their ID."""
    automated = {
        name
        for name in routes()[AUTOMATED]
        if declared().get(name) == "yes"
    }

    assert sorted(automated - named_by_a_test()) == [], "routed to a test that names it"


def test_no_deferred_requirement_claims_a_route():
    """NFR-20 in reverse: a later requirement is not verified yet, so routing
    one would report coverage the suite does not have."""
    later = {name for name, column in declared().items() if column == "later"}
    all_routed = set().union(*routes().values())

    assert sorted(later & all_routed) == [], "marked later but routed as verified"
