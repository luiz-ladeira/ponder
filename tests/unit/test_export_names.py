"""UX-11: one export naming grammar, and the rules that make it worth having.

The defect this guards is not an error, it is a drift. Ponder named its
downloads six different ways because every route built its own name and nothing
said what a name should look like. So the assertions here are about the
properties that make the grammar a convention rather than a seventh style:

* the same record named twice gives the same string (the stamp is the record's
  content time, never ``now()``);
* a kind outside the closed vocabulary is refused rather than slugified;
* nothing the grammar produces is unsafe on a Windows filesystem.

All offline. No model call, no network, no app.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from backend.synthesis import export_names as en
from backend.synthesis.export_names import (
    EXPORT_KINDS,
    NAME_MAX,
    RESERVED_KINDS,
    SUBJECT_MAX,
    bundle_stem,
    content_disposition,
    export_filename,
    names_for,
    stamp_of,
    subject_of,
)

GRAMMAR = re.compile(
    r"^ponder_[A-Za-z0-9-]+_[a-z-]+_v\d+_(\d{8}T\d{4}Z|undated)\.[a-z0-9]+$")

#: Characters Windows refuses in a file name, plus the two path separators.
FORBIDDEN = ':\\/*?"<>|'

#: A device name followed by a dot is still a device on Windows. Every name the
#: grammar builds starts ``ponder_``, so this can never match — the test exists
#: so that a future change to the prefix is caught rather than shipped.
DEVICE = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])\.", re.IGNORECASE)


class _Stub:
    """The smallest thing the module needs: an id, a version and two times.

    Deliberately not a pydantic model. ``export_names`` is duck-typed on purpose
    (it imports no model, so no model has to import it), and a stub is the only
    way to assert that.
    """

    def __init__(self, *, version=3, recomputed=datetime(2026, 12, 14, 10, 42,
                                                         tzinfo=timezone.utc),
                 created=datetime(2026, 1, 1, tzinfo=timezone.utc), **ids):
        for key, value in ids.items():
            setattr(self, key, value)
        self.version = version
        if recomputed is not None:
            self.last_recomputed_at = recomputed
        self.created_at = created
        self.id = "11111111-2222-4333-8444-555555555555"


@pytest.fixture()
def aop():
    return _Stub(aop_id="37")


# ── the grammar itself ────────────────────────────────────────────────────────

def test_the_name_is_exactly_the_documented_grammar(aop):
    assert export_filename(aop, "report", "md") == \
        "ponder_AOP-37_report_v3_20261214T1042Z.md"


def test_the_same_record_twice_gives_the_same_name(aop):
    assert export_filename(aop, "workspace", "zip") == \
        export_filename(aop, "workspace", "zip")


def test_the_stamp_comes_from_the_record_and_not_from_the_clock():
    """The one assertion that catches the obvious wrong implementation.

    A name stamped with ``now()`` changes on every download, so a reader cannot
    tell "the same export again" from "a new export" by its name.

    This is asserted over the module's own source rather than by freezing a
    clock, for a blunt reason: freezing it means monkeypatching
    ``export_names.datetime``, and because ``_as_utc`` does an ``isinstance``
    check against that name, the patch itself changes the answer. A source
    assertion cannot be fooled that way, and it fails on the exact edit that
    would reintroduce the defect.
    """
    source = Path(en.__file__).read_text(encoding="utf-8")
    code = "\n".join(line for line in source.splitlines()
                     if not line.lstrip().startswith("#"))
    body = code.split('"""', 2)[-1]   # drop the module docstring, which names now()
    for banned in ("now(", "utcnow(", "today("):
        assert banned not in body, f"export_names builds a stamp from {banned}"

    # And the behavioural half: a record stamped at a minute nobody is running
    # tests in still gets that minute, not this one.
    odd = _Stub(aop_id="37",
                recomputed=datetime(2019, 7, 4, 13, 37, tzinfo=timezone.utc))
    assert export_filename(odd, "report", "md") == \
        "ponder_AOP-37_report_v3_20190704T1337Z.md"


def test_recomputing_the_record_does_change_the_name(aop):
    """The deliberate consequence, asserted so it is a decision and not a bug.

    A re-assessed record is a different artefact, so it gets a different name
    and lands beside the old file rather than overwriting it. docs/EXPORTS.md
    says so; this test is what stops someone "fixing" it.
    """
    later = _Stub(aop_id="37",
                  recomputed=aop.last_recomputed_at + timedelta(days=1))
    assert export_filename(later, "report", "md") != export_filename(aop, "report", "md")


def test_the_stamp_falls_back_to_created_at_and_then_says_undated():
    assert stamp_of(_Stub(aop_id="37", recomputed=None)) == "20260101T0000Z"

    class _Bare:
        aop_id = "37"
        version = 1
    assert stamp_of(_Bare()) == "undated"
    assert export_filename(_Bare(), "report", "md").endswith("_undated.md")


# ── the closed vocabulary ─────────────────────────────────────────────────────

def test_an_unknown_kind_is_refused_rather_than_named(aop):
    with pytest.raises(ValueError) as exc:
        export_filename(aop, "not-a-kind", "md")
    assert "EXPORT_KINDS" in str(exc.value)


def test_the_vocabulary_is_closed():
    assert isinstance(EXPORT_KINDS, frozenset)
    # The three the visualisation and PRISMA work owns. They are declared here
    # so that work can name its figures without editing this module, and
    # nothing in Ponder produces them yet.
    assert RESERVED_KINDS <= EXPORT_KINDS
    assert RESERVED_KINDS == {"pathway", "ker-graph", "prisma"}


@pytest.mark.parametrize("kind", sorted(EXPORT_KINDS))
def test_every_kind_produces_a_name_that_matches_the_grammar(aop, kind):
    name = export_filename(aop, kind)
    assert GRAMMAR.match(name), name


# ── filesystem safety ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("kind", sorted(EXPORT_KINDS))
def test_no_name_carries_a_character_windows_forbids(aop, kind):
    name = export_filename(aop, kind)
    assert not set(name) & set(FORBIDDEN), name
    assert not DEVICE.match(name)
    assert len(name) <= NAME_MAX


def test_a_hostile_identifier_is_folded_collapsed_and_capped():
    nasty = _Stub(ker_id='user:ab/cd — é' + 'z' * 200)
    subject = subject_of(nasty)
    assert not set(subject) & set(FORBIDDEN)
    assert subject.isascii()
    assert len(subject) <= SUBJECT_MAX
    name = export_filename(nasty, "report", "md")
    assert GRAMMAR.match(name), name
    assert len(name) <= NAME_MAX


def test_an_extension_cannot_smuggle_a_path_separator(aop):
    assert export_filename(aop, "report", "../../etc/passwd").endswith(".etcpasswd")


# ── the subject ───────────────────────────────────────────────────────────────

def test_a_wiki_accession_keeps_the_prefix_every_page_uses():
    assert subject_of(_Stub(aop_id="37")) == "AOP-37"
    assert subject_of(_Stub(ker_id="31")) == "KER-31"
    assert subject_of(_Stub(ke_id="100")) == "KE-100"
    assert subject_of(_Stub(aop_id="AOP 37")) == "AOP-37"


def test_zero_padding_is_one_constant_and_is_off_by_default(monkeypatch):
    """The owner's open question, implemented as a switch rather than a guess.

    Unpadded is the default because it writes the identifier the way every page
    and AOP-Wiki itself writes it. Padded is the only thing that makes a folder
    of exports sort in numeric order. Both are documented in docs/EXPORTS.md.
    """
    assert en.ZERO_PAD_NUMERIC_IDS is False
    assert subject_of(_Stub(aop_id="9")) == "AOP-9"
    monkeypatch.setattr(en, "ZERO_PAD_NUMERIC_IDS", True)
    assert subject_of(_Stub(aop_id="9")) == "AOP-0009"
    assert subject_of(_Stub(aop_id="37")) == "AOP-0037"
    assert sorted(["AOP-0009", "AOP-0037"]) == ["AOP-0009", "AOP-0037"]
    # And the thing padding buys, stated as the test that fails without it:
    assert sorted(["AOP-9", "AOP-37"]) == ["AOP-37", "AOP-9"]


def test_a_locally_minted_identifier_cannot_be_read_as_a_wiki_accession():
    """``PRU00007`` is Ponder's, ``KER-31`` is the wiki's, and a file name is
    often the only thing a reader keeps."""
    assert subject_of(_Stub(ker_id="PRU00007")) == "KERx-PRU00007"
    assert subject_of(_Stub(ke_id="uke:a1b2c3d4")) == "KEx-uke-a1b2c3d4"
    assert subject_of(_Stub(aop_id="user:a1b2c3d4")) == "AOPx-user-a1b2c3d4"


def test_a_record_with_no_identifier_says_so_rather_than_inventing_one():
    class _Bare:
        id = "deadbeef-0000-4000-8000-000000000000"
        version = 1
    assert subject_of(_Bare()).startswith("record-deadbeef")


# ── the header and the payload ────────────────────────────────────────────────

def test_the_header_is_attachment_unless_the_page_is_meant_to_be_viewed(aop):
    assert content_disposition(aop, "workspace") == {
        "Content-Disposition":
            'attachment; filename="ponder_AOP-37_workspace_v3_20261214T1042Z.zip"'}
    assert content_disposition(aop, "page", inline=True)["Content-Disposition"] \
        .startswith("inline; ")


def test_the_payload_names_only_exports_the_record_can_actually_produce(aop):
    names = names_for(aop)
    assert names["report"] == "ponder_AOP-37_report_v3_20261214T1042Z.md"
    assert "session_log" not in names   # an AOP run has no KER session log
    assert "pathway" not in names       # reserved, produced by nobody yet
    for value in names.values():
        assert GRAMMAR.match(value), value


def test_the_bundle_stem_is_the_name_without_the_kind(aop):
    stem = bundle_stem(aop)
    assert stem == "ponder_AOP-37_v3_20261214T1042Z"
    for kind in ("report", "aopwiki-xml"):
        name = export_filename(aop, kind)
        assert name.startswith("ponder_AOP-37_" + kind)
        assert name.endswith(stem.split("_v", 1)[1] + "." + name.rsplit(".", 1)[1])


def test_export_name_is_still_an_alias_so_no_caller_has_to_change(aop):
    assert en.export_name is export_filename
