"""Quotes in the console's new surfaces follow the source-licence rule.

A measurement item of the key-event block carries a verbatim quote. Wherever it
leaves Ponder (report, KER page, release export, a public read) it is cut by
``quote_for_release`` according to the licence of its own paper.
"""
import json
from types import SimpleNamespace

from backend.api import visibility as vis
from backend.export.source_licence import EXPORT_QUOTE_MAX_CHARS, release_quotes
from backend.retrieval.licence import Licence
from backend.synthesis.ke_block import _releasable_measurements

LONG = ("A sentence that is long enough to be cut. " * 12).strip()
META = [{"pmcid": "PMC1", "licence": Licence.CC_BY.value},
        {"pmcid": "PMC2", "licence": Licence.CC_BY_NC.value}]


def _item(pmcid):
    return {"assay": "a", "endpoint": "e", "test_system": "t",
            "pmcid": pmcid, "quote": LONG}


def test_block_measurements_are_cut_unless_the_licence_allows_the_full_quote():
    content = SimpleNamespace(measurements=[_item("PMC1"), _item("PMC2"), _item("PMC9")])
    open_, restricted, unknown = _releasable_measurements(content, META)
    assert open_["quote"] == LONG
    assert len(restricted["quote"]) < len(LONG)
    assert len(unknown["quote"]) < len(LONG)
    assert "not established" in unknown["licence"]


def test_release_quotes_cuts_a_measurement_item_by_its_own_paper():
    record = {"ke_content": {"upstream": {"measurements": [_item("PMC2")]}}}
    out = release_quotes(record, META)
    cut = out["ke_content"]["upstream"]["measurements"][0]["quote"]
    assert len(cut) <= EXPORT_QUOTE_MAX_CHARS + 4
    assert record["ke_content"]["upstream"]["measurements"][0]["quote"] == LONG


def test_a_public_read_gets_cut_quotes():
    body = json.dumps({"articles_metadata": META,
                       "ke_content": {"upstream": {"measurements": [_item("PMC2")]}}})
    clean = vis.anonymise_body(body.encode(), "application/json", None)
    quote = json.loads(clean)["ke_content"]["upstream"]["measurements"][0]["quote"]
    assert len(quote) < len(LONG)
