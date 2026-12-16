"""NH-07: the licence in an export is the ingested one, and a reserved AOP is disclosed."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from backend.export.attribution import attribution_block
from backend.export.licence import POC_STATUS_KEY, attention_text, for_record
from backend.models.aop import AuthoredOrigin
from backend.sources.source_ref import WikiStatus


def _rec(licence="", poc="", origin=AuthoredOrigin.AOPWIKI, by="", aop_id="12"):
    status = {POC_STATUS_KEY: poc} if poc else {}
    ref = SimpleNamespace(wiki_status=WikiStatus(wiki_license=licence))
    return SimpleNamespace(aop_id=aop_id, status=status, source_ref=ref,
                           origin=origin, authored_by=by)


@pytest.mark.parametrize("value", ["BY-SA", "Open for adoption"])
def test_open_licences_pass_through_and_need_no_notice(value):
    lic = for_record(_rec(value))
    assert lic.xml_value == value
    assert attention_text(_rec(value)) == ""


def test_reserved_notice_names_the_aops_contact_and_page_not_ponder():
    text = attention_text(_rec("All rights reserved", poc="Jane Roe <jane@example.org>"))
    assert "jane@example.org" in text
    assert "https://aopwiki.org/aops/12" in text
    assert "Ponder cannot grant permission" in text


def test_reserved_without_contact_says_none_was_recorded():
    text = attention_text(_rec("All rights reserved"))
    assert "No point-of-contact was recorded" in text
    assert "@" not in text


def test_unrecorded_licence_falls_back_and_says_so():
    lic = for_record(_rec(""))
    assert lic.xml_value == "All rights reserved"
    assert "no licence was recorded" in attention_text(_rec(""))


def test_user_authored_is_reserved_and_names_the_author():
    rec = _rec(origin=AuthoredOrigin.USER, by="A. Author", aop_id="user:ab12")
    assert for_record(rec).all_rights_reserved
    assert "A. Author" in attention_text(rec)
    assert "aopwiki.org" not in attention_text(rec)


def test_attribution_block_carries_the_notice():
    notice = attention_text(_rec("All rights reserved"))
    block = attribution_block(wiki_derived=True, wiki_release="2025-01",
                              reserved_notice=notice)
    assert block["attention"] == notice
    assert "attention" not in attribution_block(wiki_derived=True)


def test_xml_export_uses_the_ingested_licence():
    from backend.synthesis.aop_page import _el  # noqa: F401  (module imports cleanly)
    import backend.synthesis.aop_page as page
    src = open(page.__file__, encoding="utf-8").read()
    assert '_el(status_el, "wiki-license", "All rights reserved")' not in src
    assert 'for_record(record).xml_value' in src
