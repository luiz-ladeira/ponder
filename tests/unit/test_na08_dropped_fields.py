"""
NA-08: every field the parser dropped now has a reader.

The second *Done when* — "the pinned fixture has 605 non-empty
measurement-methodology values" — is a census over the full AOP-Wiki snapshot.
That snapshot is 52 MB of gitignored data and is NOT in the repository, so the
census test below is SKIPPED unless ``data/aop-wiki-snapshot.xml`` is present.
It was run once against the owner's own snapshot while this was written, and
measured exactly 605; the number is in the assertion rather than in a comment so
that a run on a host that has the file checks it.

Rule since the structure-only change: AOP-Wiki serves ONLY as structure. The
readers below still read these fields (the census and the re-ingest check need
them), but ``fetch_ke`` / ``fetch_ker`` / ``fetch_aop`` blank them before any
caller sees them; ``test_served_structures_hold_none_of_these_fields`` pins that.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from lxml import etree

from backend.sources.aopwiki.dropped_fields import READERS

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "tests" / "fixtures" / "aopwiki" / "na08_fields.xml"
SNAPSHOT = Path(os.getenv("AOPWIKI_DUMP_PATH",
                          str(REPO / "data" / "aop-wiki-snapshot.xml")))
NS = {"a": "http://www.aopkb.org/aop-xml"}


@pytest.fixture(scope="module")
def doc():
    return etree.parse(str(FIXTURE)).getroot()


def _one(root, tag):
    return root.find(f"a:{tag}", NS)


# ── Done when: every field has a reader ───────────────────────────────────────

def test_every_field_na08_names_has_a_reader():
    """The table is the contract; a field added without a reader fails here."""
    expected = {
        "ke.references", "ke.associated-tests", "ke.measurement-methodology",
        "ke.biological-events",
        "aop.development-strategy", "aop.coaches", "aop.contributors",
        "ao.examples", "ao.regulatory-relevance",
        "ker.references", "ker.evidence-collection-strategy",
    }
    assert set(READERS) == expected
    assert all(callable(r) for r in READERS.values())


def test_the_key_event_readers_return_what_the_xml_holds(doc):
    ke = _one(doc, "key-event")
    assert READERS["ke.measurement-methodology"](ke) == (
        "Guaiac assay in thyroid microsomes.")
    assert READERS["ke.associated-tests"](ke) == (
        "OECD TG 456 steroidogenesis assay.")
    assert READERS["ke.references"](ke) == "Smith et al. 2019; Jones et al. 2021."
    events = READERS["ke.biological-events"](ke)
    assert events == (
        {"action_id": "act-1", "object_id": "obj-1", "process_id": "proc-1"},
        {"action_id": "act-2", "object_id": "", "process_id": "proc-2"},
    )


def test_the_aop_readers_return_what_the_xml_holds(doc):
    aop = _one(doc, "aop")
    assert READERS["aop.development-strategy"](aop) == (
        "Built from the published literature on this axis.")
    assert READERS["aop.coaches"](aop) == ("D. Coach", "E. Coach")
    assert READERS["aop.contributors"](aop) == (
        "point-of-contact: A. Curator",
        "authors: B. Author; C. Author",
        "coach: D. Coach",
        "coach: E. Coach",
    )


def test_the_adverse_outcome_readers_keep_the_outcomes_apart(doc):
    aop = _one(doc, "aop")
    assert READERS["ao.examples"](aop) == (
        "Thyroid follicular cell hypertrophy in the rat.",
        "A second outcome's example.",
    )
    assert READERS["ao.regulatory-relevance"](aop) == (
        "Used in the OECD thyroid screening battery.",)


def test_the_relationship_readers_return_what_the_xml_holds(doc):
    ker = _one(doc, "key-event-relationship")
    assert READERS["ker.evidence-collection-strategy"](ker) == (
        "Systematic search of Europe PMC.")
    assert READERS["ker.references"](ker) == "Thomas et al. 2020."


def test_served_structures_hold_none_of_these_fields():
    from backend.sources.aopwiki import AopWikiSnapshot, fetch_ke
    ke = fetch_ke("ke-guid-1", AopWikiSnapshot(FIXTURE))
    assert ke.title and not ke.measurement_methodology
    assert not ke.associated_tests and not ke.references and not ke.description


def test_an_absent_field_reads_as_absent_not_as_an_error():
    """An optional element the export never populates must not raise."""
    empty = etree.fromstring(
        '<key-event xmlns="http://www.aopkb.org/aop-xml"><title>t</title></key-event>')
    assert READERS["ke.associated-tests"](empty) == ""
    assert READERS["ke.references"](empty) == ""
    assert READERS["ke.biological-events"](empty) == ()


# ── Done when: the pinned snapshot has 605 non-empty measurement-methodology ──

@pytest.mark.skipif(not SNAPSHOT.exists(),
                    reason="the 52 MB AOP-Wiki snapshot is gitignored data and "
                           "is not in the repository")
def test_the_pinned_snapshot_has_605_non_empty_measurement_methodology_values():
    counts = {"measurement-methodology": 0, "references": 0,
              "development-strategy": 0, "examples": 0,
              "evidence-collection-strategy": 0}
    for _event, el in etree.iterparse(str(SNAPSHOT), events=("end",)):
        tag = el.tag.split("}")[-1] if isinstance(el.tag, str) else ""
        if tag in counts and "".join(el.itertext()).strip():
            counts[tag] += 1
        el.clear()
    assert counts["measurement-methodology"] == 605
    assert counts["references"] == 1636
    assert counts["development-strategy"] == 132
    assert counts["examples"] == 331
    assert counts["evidence-collection-strategy"] == 288
