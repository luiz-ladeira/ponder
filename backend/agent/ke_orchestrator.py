"""
NA-10: completing one key-event page from full texts.

The orchestrator does four things, in this order, and refuses rather than
degrades at each:

1. **Read the structure.** Title, short name, level, organ and cell terms come
   from the source through :mod:`backend.ingestion`. They are written with
   ``author_kind="ingested"``, so the save path refuses a model that tries to
   rewrite one.
2. **Retrieve and admit.** One :class:`SubjectExtractor` pass per grounded
   field. A claim with no verbatim span never becomes a statement.
3. **Draft.** The model is asked for sentences, each naming the statement ids
   it rests on. A sentence that names none, or names one the record does not
   hold, is refused by ``write_field`` — the draft fails, and the field keeps
   its previous value.
4. **Assemble the references.** §2K is built from admitted spans only; a
   citation with no admitted span never reaches the list.

Nothing here calls a provider directly: the model call goes through the same
``topic_engine._llm_json`` the rest of the pipeline uses, and every function
takes the client, so a test drives the whole orchestrator with a stub.
"""

from __future__ import annotations

import logging
import uuid

from backend.assessment.ke_topics import (
    FieldPolicy,
    KE_TOPIC_REGISTRY,
    policy_for,
)
from backend.assessment.subject_extractor import ExtractionSubject, SubjectExtractor
from backend.models.ke import (
    Author,
    GroundedSentence,
    KeEvaluationRecord,
    write_field,
)

log = logging.getLogger(__name__)

#: What each grounded field asks the literature for. The query clause is ANDed
#: with the key event's own title, exactly as the KER axes' hints are.
_FIELD_QUERIES: dict[str, str] = {
    "description": '(mechanism OR pathway OR "molecular basis" OR process)',
    "how_it_is_measured": ('(assay OR measurement OR quantif* OR detection OR '
                           '"method*" OR immunoassay OR staining OR imaging)'),
}


def build_ke_record(ke_id: str, *, snapshot=None,
                    evaluation_id: str | None = None) -> KeEvaluationRecord:
    """A record seeded with the structured fields, and nothing else."""
    from backend.sources.aopwiki import fetch_ke

    structure = fetch_ke(str(ke_id), snapshot)
    record = KeEvaluationRecord(
        id=evaluation_id or str(uuid.uuid4()),
        ke_id=str(ke_id),
        structure=structure,
        aop_wiki_snapshot_version=getattr(structure, "aop_wiki_snapshot_version", ""),
    )
    for field, value in (
        ("title", structure.title),
        ("short_name", structure.short_name),
        ("biological_organization_level",
         getattr(structure.biological_organization_level, "value", "") or ""),
    ):
        if value:
            write_field(record, field, value, author_kind=Author.INGESTED,
                        authored_by="AOP-Wiki")
    return record


def extract_for_field(record: KeEvaluationRecord, field: str, *,
                      client=None, store=None, progress_cb=None,
                      cancel_check=None, max_articles: int = 12,
                      max_full_text: int = 6, cache=None) -> list:
    """Run the grounded retrieval pass for one field. Returns new statements."""
    if policy_for(field) is not FieldPolicy.LLM_DRAFT_GROUNDED:
        raise ValueError(f"{field!r} is not a grounded field; nothing to extract.")
    from backend.assessment import prompts as _p  # noqa: F401  (registry side effects)

    subject = ExtractionSubject(id=record.ke_id, title=record.structure.title)
    extractor = SubjectExtractor(
        topic_key=field,
        query=lambda s, f=field: _build_query(s, f),
        prompt=lambda s, passages, f=field: _build_prompt(s, passages, f),
        claim=lambda raw: str(raw.get("claim") or raw.get("verbatim_quote") or "").strip(),
        store=store, client=client, max_articles=max_articles,
        max_full_text=max_full_text, progress_cb=progress_cb,
        cancel_check=cancel_check, cache=cache)
    try:
        extractor([subject], evaluation_id=record.id)
    except Exception as exc:  # noqa: BLE001
        record.topics_failed[field] = str(exc)
        raise
    record.statements.extend(extractor.statements)
    _note_papers(record, extractor)
    record.progress_log.append(
        f"{field}: {len(extractor.statements)} span(s) admitted, "
        f"{len(extractor.rejected)} rejected.")
    return extractor.statements


def _note_papers(record: KeEvaluationRecord, extractor: SubjectExtractor) -> None:
    """Keep the bibliographic rows of the papers met and the reason each was not used."""
    from backend.assessment.reference_use import note_exclusion, note_quote_failures

    held = {m.get("pmcid") for m in record.articles_metadata}
    record.articles_metadata += [m for p, m in extractor.articles.items() if p not in held]
    for pmcid, (reason, detail) in extractor.dropped.items():
        note_exclusion(record, pmcid, reason, detail)
    failures: dict[str, int] = {}
    for rej in extractor.rejected:
        raw = rej.get("raw")
        if isinstance(raw, dict) and raw.get("pmcid"):
            failures[str(raw["pmcid"])] = failures.get(str(raw["pmcid"]), 0) + 1
    note_quote_failures(record, failures)
    for pmcid in extractor.read - {p for s in record.statements for p in s.papers}:
        note_exclusion(record, pmcid, "no_statement_extracted")


def _build_query(subject: ExtractionSubject, field: str) -> str:
    clause = _FIELD_QUERIES.get(field, "")
    title = subject.title.replace('"', "")
    return f'("{title}") AND {clause}' if clause else f'("{title}")'


def _build_prompt(subject: ExtractionSubject, passages: str, field: str) -> str:
    """The extraction contract for one field.

    Written here rather than in the prompt registry because it is the same
    contract for every grounded KE field and differs only in what it asks for;
    an NL- task that moves it into the registry changes nothing about the
    admission rule.
    """
    topic = KE_TOPIC_REGISTRY[field]
    return (
        f"You are completing the '{topic.label}' section (Handbook §"
        f"{topic.handbook_section}) of the AOP-Wiki key event "
        f"'{subject.title}'.\n\n"
        "From the passages below, return JSON {\"rows\": [...]} where each row "
        "has: pmcid, paragraph_index, verbatim_quote (copied CHARACTER FOR "
        "CHARACTER from the passage), and claim (one sentence stating what the "
        "quote establishes about this section).\n"
        "A quote that is not an exact substring of its paragraph is discarded "
        "by the server, and the row with it. Do not paraphrase inside the "
        "quote. Return an empty list rather than an unsupported row.\n\n"
        f"Passages:\n{passages}\n")


def draft_grounded_field(record: KeEvaluationRecord, field: str, rows: list[dict], *,
                         authored_by: str = "") -> object:
    """Write a drafted field from ``[{text, statement_ids}, ...]``.

    The rows come from the model. Nothing is repaired here: a row with no
    statement id raises out of ``write_field``, the field keeps its previous
    value, and the failure is recorded on the record.
    """
    sentences = [
        GroundedSentence(text=str(r.get("text") or "").strip(),
                         statement_ids=[str(i) for i in (r.get("statement_ids") or [])])
        for r in rows if str(r.get("text") or "").strip()
    ]
    try:
        value = write_field(record, field, " ".join(s.text for s in sentences),
                            author_kind=Author.LLM, authored_by=authored_by or "llm",
                            sentences=sentences)
    except Exception as exc:  # noqa: BLE001
        record.topics_failed[field] = str(exc)
        raise
    record.topics_failed.pop(field, None)
    if field not in record.topics_completed:
        record.topics_completed.append(field)
    return value


def assemble_references(record: KeEvaluationRecord) -> object:
    """§2K: the papers this key event rests on, in APA order.

    A paper is listed when a live statement of it is cited by a field sentence,
    or a table row, group or measurement names it. A citation the model produced
    that has no admitted span is not in the record's statements, so it cannot
    reach this list by construction. Papers read but not used are kept apart, with
    a reason, and printed by the page and the log.
    """
    from backend.assessment.reference_lists import listed_references
    from backend.assessment.reference_use import partition_references
    from backend.export.source_licence import for_source_paper

    partition = partition_references("ke", record)
    entries = [f"{ref.text} [{for_source_paper(ref.pmcid, record.articles_metadata).label}]"
               for ref in listed_references(partition, record.articles_metadata)]
    text = "\n".join(f"{i}. {e}" for i, e in enumerate(entries, 1))
    return write_field(record, "references", text, author_kind=Author.SYSTEM,
                       authored_by="Ponder")


def complete_key_event(ke_id: str, *, snapshot=None, client=None, store=None,
                       drafter=None, progress_cb=None,
                       cancel_check=None, cache=None) -> KeEvaluationRecord:
    """The whole pass for one key event.

    ``drafter`` turns a record and a field into the row list
    ``draft_grounded_field`` takes. It is a parameter so a test drives the
    orchestrator end to end with no provider key; in the server it is the model
    call.
    """
    record = build_ke_record(ke_id, snapshot=snapshot)
    for field in ("description", "how_it_is_measured"):
        try:
            extract_for_field(record, field, client=client, store=store,
                              progress_cb=progress_cb, cancel_check=cancel_check,
                              cache=cache)
        except Exception as exc:  # noqa: BLE001
            log.warning("KE %s: retrieval for %s failed (%s)", ke_id, field, exc)
            continue
        if drafter is None:
            record.topics_failed[field] = (
                "no drafter was supplied, so the admitted spans were not written "
                "into a field")
            continue
        try:
            draft_grounded_field(record, field, drafter(record, field))
        except Exception as exc:  # noqa: BLE001
            log.warning("KE %s: drafting %s refused (%s)", ke_id, field, exc)
    if record.statements:
        assemble_references(record)
    return record


__all__ = [
    "assemble_references", "build_ke_record", "complete_key_event",
    "draft_grounded_field", "extract_for_field",
]
