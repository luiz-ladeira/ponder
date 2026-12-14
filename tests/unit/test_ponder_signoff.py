"""NA-23: the Ponder sign-off record for AI-drafted fields.

Two assertions: an unsigned field shows "AI-drafted, not expert reviewed", and
editing after sign-off resets the status. A sign-off is local quality control
and is never rendered as review, endorsement, validation or approval without
"in Ponder" beside it (plan §3.4).
"""

from __future__ import annotations

from backend.models.evaluation import TopicResult
from backend.sources.source_ref import UNSIGNED_FIELD_NOTE, PonderStatus
from backend.synthesis.policy_text import unqualified_authority_words
from backend.synthesis.source_labels import label_text

DRAFT = "A narrative drafted from the retrieved literature."


def test_an_unsigned_field_says_it_was_not_expert_reviewed():
    status = PonderStatus.drafted(DRAFT)
    assert status.drafted_by == "llm" and not status.is_signed()
    assert UNSIGNED_FIELD_NOTE in status.label()
    assert status.label().startswith("Ponder status: machine-drafted")


def test_a_field_with_no_status_at_all_reads_the_same_way():
    assert UNSIGNED_FIELD_NOTE in PonderStatus().label()


def test_a_sign_off_names_the_person_and_stays_inside_ponder():
    status = PonderStatus.drafted(DRAFT).sign_off("L. Ladeira", DRAFT)
    assert status.is_signed()
    assert "checked in Ponder by L. Ladeira" in status.label()
    assert UNSIGNED_FIELD_NOTE not in status.label()
    assert not unqualified_authority_words(status.label()), \
        "a sign-off must not read as review, approval or validation"


def test_editing_after_sign_off_resets_the_status():
    status = PonderStatus.drafted(DRAFT).sign_off("L. Ladeira", DRAFT)
    signed_hash = status.draft_hash

    status.after_edit(DRAFT + " One more sentence.")
    assert not status.is_signed(), "the sign-off did not survive the edit"
    assert status.approved_in_ponder_by == ""
    assert status.draft_hash != signed_hash
    assert status.drafted_by == "user"
    assert UNSIGNED_FIELD_NOTE in status.label()


def test_re_saving_the_same_text_is_not_an_edit():
    status = PonderStatus.drafted(DRAFT).sign_off("L. Ladeira", DRAFT)
    status.after_edit(DRAFT)
    assert status.is_signed(), "an unchanged text must not drop the sign-off"


def test_the_status_of_one_field_travels_into_the_rendered_label():
    topic = TopicResult(topic_key="biological_plausibility", kind="rated",
                        narrative=DRAFT,
                        ponder_status=PonderStatus.drafted(DRAFT))
    from backend.sources.source_ref import SourceKind, SourceRef

    ref = SourceRef(source=SourceKind.PONDER_AUTHORED,
                    ponder_status=topic.ponder_status)
    assert UNSIGNED_FIELD_NOTE in label_text(ref)

    topic.ponder_status.sign_off("L. Ladeira", DRAFT)
    ref.ponder_status = topic.ponder_status
    assert "checked in Ponder by L. Ladeira" in label_text(ref)


def test_an_unsigned_topic_renders_the_note_on_the_html_page(wiki_ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    html = build_aopwiki_page_html(wiki_ker_record)
    section = html[html.index('id="bio_plausibility"'):]
    section = section[:section.index("</section>")]
    assert UNSIGNED_FIELD_NOTE in section


def test_a_signed_topic_renders_the_signature_on_the_html_page(wiki_ker_record):
    from backend.synthesis.aopwiki_page import build_aopwiki_page_html

    topic = wiki_ker_record.topic_results["biological_plausibility"]
    topic.ponder_status = PonderStatus.drafted(topic.narrative).sign_off(
        "L. Ladeira", topic.narrative)
    html = build_aopwiki_page_html(wiki_ker_record)
    section = html[html.index('id="bio_plausibility"'):]
    section = section[:section.index("</section>")]
    assert "checked in Ponder by L. Ladeira" in section
