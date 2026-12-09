"""
Per-species StudyEvidenceRecord extraction for empirical_support (design §3, §5.2).

Empirical support is about CONCORDANCE between the two KEs, which is relational and
cannot be expressed by a single GroundedStatement. Gemini extracts per-species
study records in which the upstream and downstream measurements (dose / time /
incidence) sit side by side. Each numeric field is grounded by its OWN verbatim
span verified against the passage store — a field whose span cannot be verified is
dropped (the same no-quote-without-span invariant). Table/figure-caption units
(emitted by the JATS chunker) carry most of the BMD/dose/incidence numbers.

This module performs extraction + grounding only; the concordance reasoning is the
Gemini verdict step (prompts.build_empirical_support_prompt, §5.2).
"""

from __future__ import annotations

import json
import logging
from backend.llm_concurrency import gated_generate
from backend.assessment import failure_ledger as _ledger
from backend.assessment import json_salvage as _salvage
from backend.assessment import span_canonical as _canon
import uuid
from typing import Any

from backend.models import PassageSpan, StudyEvidenceRecord

log = logging.getLogger(__name__)

_MODEL_DEFAULT = "gemini-2.5-flash"

# Concordance-focused retrieval queries to surface the dose/time/incidence material.
_RETRIEVAL_QUERIES = [
    "dose response BMD benchmark dose incidence percent affected",
    "time point days hours onset earlier later temporal",
    "species rat mouse fish exposure concentration effect",
]

# (value_field, span_field) pairs that must be verbatim-grounded.
_GROUNDED_FIELDS = [
    ("up_dose", "up_dose_span"),
    ("up_time", "up_time_span"),
    ("up_incidence", "up_incidence_span"),
    ("dn_dose", "dn_dose_span"),
    ("dn_time", "dn_time_span"),
    ("dn_incidence", "dn_incidence_span"),
]


def extract_study_records(
    record,
    passage_store,
    client: Any | None,
    progress_cb=None,
    model: str | None = None,
) -> list[StudyEvidenceRecord]:
    """Extract grounded per-species study records. Returns [] when no client or on
    failure (empirical support then degrades to grounded-statement reasoning)."""
    if client is None or passage_store is None or not getattr(passage_store, "_paragraphs", None):
        return []

    from backend.api.settings_mgr import get_flag
    if get_flag("ENABLE_FULL_PAPER_EXTRACTION"):
        # Section-complete mode reads each paper in full ONCE and compiles a dossier
        # (assessor._full_paper_extraction, register 3), so the study records are
        # already on the record by the time anything would call this. A second
        # per-paper pass asked the same questions of the same text for another 60
        # calls a run; it has been removed rather than left behind a flag, because
        # two code paths producing study records is two definitions of a study
        # record. Returning [] here lets the caller keep what the dossier found.
        return []

    passages = _gather_passages(passage_store)
    if not passages:
        return []

    prompt = _build_extraction_prompt(record, passages)
    raw = _call_llm(client, prompt, model)
    if not raw:
        return []

    records: list[StudyEvidenceRecord] = []
    n_dropped = 0
    for item in raw.get("records", []) or []:
        rec, dropped = _build_grounded_record(item, record, passage_store)
        n_dropped += dropped
        if rec is not None:
            records.append(rec)
    if progress_cb:
        progress_cb(
            f"  Extracted {len(records)} study record(s); "
            f"dropped {n_dropped} ungrounded numeric field(s)."
        )
    return records


def _pin_pmcid(item: dict, pmcid: str) -> None:
    item["pmcid"] = pmcid
    for value_field, _span_field in _GROUNDED_FIELDS:
        field = item.get(value_field)
        if isinstance(field, dict):
            field["pmcid"] = pmcid


def _gather_passages(passage_store) -> list[dict]:
    """Retrieve concordance-relevant passages + always include table/figure units."""
    seen: set[tuple[str, int]] = set()
    out: list[dict] = []

    def _add(p) -> None:
        key = (p.pmcid, p.paragraph_index)
        if key in seen:
            return
        seen.add(key)
        out.append({
            "pmcid": p.pmcid,
            "paragraph_index": p.paragraph_index,
            "section_xpath": p.section_xpath,
            "unit_kind": getattr(p, "unit_kind", "paragraph"),
            "text": p.text,
        })

    # Table/figure units carry the dose/incidence numbers — always include them.
    for p in passage_store._paragraphs:
        if getattr(p, "unit_kind", "paragraph") in ("table", "figure"):
            _add(p)
    # Plus top retrieval hits for the concordance axes.
    for q in _RETRIEVAL_QUERIES:
        for rp in passage_store.retrieve(q, top_k=6):
            _add(rp.paragraph)
    return out[:60]  # bound the context


def _build_extraction_prompt(record, passages: list[dict]) -> str:
    up = record.upstream_ke.title
    dn = record.downstream_ke.title
    lines = [
        "Extract per-species STUDY RECORDS for the empirical support of ONE KER:",
        f"  upstream KE (cause): {up}",
        f"  downstream KE (effect): {dn}",
        "",
        "A study record captures, for one species/sex/life-stage/stressor, the "
        "measured dose, time, and incidence of BOTH the upstream and downstream KE so "
        "concordance can be judged. ONLY extract a numeric value when you can quote it "
        "VERBATIM from a passage below; for each numeric value give the pmcid, the "
        "paragraph_index, and the EXACT verbatim_quote substring. If a value is not "
        "present, leave it null. Never invent numbers. Table and figure-caption units "
        "(unit_kind=table/figure) carry most dose/BMD/incidence values.",
        "",
        "EXPERIMENTAL ARM \u2014 REQUIRED FOR CONCORDANCE: give up_arm and dn_arm, the "
        "experimental group each measurement was taken in, exactly as the source names "
        "it (e.g. \"10 mg/kg, 28 d, males\", \"Experiment 2, high dose\"). Two "
        "measurements count as concordant only when they come from the SAME animals or "
        "treatment group. If the source does not say, leave that arm null \u2014 do not "
        "guess. Give n_subjects (group size) when reported.",
        "",
        "PASSAGES:",
    ]
    for p in passages:
        lines.append(
            f"[pmcid={p['pmcid']} para={p['paragraph_index']} kind={p['unit_kind']}] "
            f"{p['text'][:400]}"
        )
    lines += [
        "",
        "Return JSON only, this shape:",
        '{"records":[{"species":"...","sex":null,"life_stage":null,"stressor":null,',
        ' "up_arm":"<group the UPSTREAM measurement came from, or null>",',
        ' "dn_arm":"<group the DOWNSTREAM measurement came from, or null>",',
        ' "n_subjects":"<group size as reported, or null>",',
        ' "pmcid":"PMC...",',
        ' "up_effect":true,"up_dose":{"value":"0.5 mg/kg","pmcid":"PMC..","paragraph_index":3,"verbatim_quote":"BMD 0.5 mg/kg"},',
        ' "up_time":null,"up_incidence":null,',
        ' "dn_effect":true,"dn_dose":null,"dn_time":null,"dn_incidence":null}]}',
        "Each of up_dose/up_time/up_incidence/dn_dose/dn_time/dn_incidence is EITHER null "
        "OR an object with value+pmcid+paragraph_index+verbatim_quote.",
    ]
    return "\n".join(lines)


def _default_model() -> str:
    """Provider-correct model id for the extraction stage (Gemini or Claude)."""
    from backend.llm_provider import default_model
    return default_model("extraction")


def _call_llm(client: Any | None, prompt: str, model: str | None = None,
              *, on_failure: Any = None) -> dict:
    try:
        from backend import llm_types as _types
        resp = gated_generate(
            client,
            model=model or _default_model(),
            contents=prompt,
            config=_types.GenerateContentConfig(
                # Raised from 8192 for the same reason as the per-paper extraction:
                # a paper's study records must fit one reply, and these records are
                # the only input to dose, temporal and incidence concordance.
                max_output_tokens=32768,
                response_mime_type="application/json",
                system_instruction=(
                    "You extract grounded quantitative study records for an Adverse "
                    "Outcome Pathway KER. Never fabricate a number or a quote — only "
                    "report a value you can quote verbatim from the provided passages. "
                    "Output JSON only."
                ),
            ),
        )
        res = _salvage.parse_json_payload(
            resp.text, list_key="records",
            finish_reason=_salvage.finish_reason_of(resp))
        if res.kind != "clean":
            log.warning("Study-record reply needed salvage (%s): %s", res.kind, res.note)
        return res.payload if isinstance(res.payload, dict) else {}
    except Exception as exc:  # noqa: BLE001
        # An empty dict is indistinguishable from "this paper reported no study
        # records", so the caller is told which it was. Without this the study
        # records — the only input to dose/temporal/incidence concordance — lose
        # papers silently, and the empirical rating reads a smaller sample than
        # the run believes it read.
        log.warning("Study-record extraction failed (non-fatal): %s", exc)
        if on_failure is not None:
            on_failure(exc)
        return {}


def _verify_span(field_obj: Any, passage_store) -> tuple[str | None, PassageSpan | None]:
    """Verify one value-bearing field against the indexed text.

    Two addressing vocabularies are accepted, and both end in the same guarantee:
    the value is returned ONLY when it is present verbatim in the source.

    SENTENCE (the dossier contract) — ``{value, pmcid, paragraph_index,
    sentence_index}``. The server reconstructs the sentence from its own offsets
    and checks that ``value`` occurs inside it. The model transcribes only the
    value itself, which is a number and a unit; it never re-types a long quote, so
    there is nothing to drift. This also removes a hazard the sentence markers
    introduced: a model reading ``(s3) ...`` text can copy the marker into a quote,
    which would then fail verification against the unmarked source.

    CHAR (legacy) — ``{value, pmcid, paragraph_index, verbatim_quote}``, verified
    through ``span_for_quote`` as before. Retained for stored records and for any
    caller still on the quote contract.

    Returns ``(value, span)`` on success, ``(None, None)`` otherwise — an
    unverified field is dropped, never guessed.
    """
    if not isinstance(field_obj, dict):
        return None, None
    value = field_obj.get("value")
    pmcid = field_obj.get("pmcid")
    para_idx = field_obj.get("paragraph_index")
    if not (value and pmcid and para_idx is not None):
        return None, None
    try:
        para_idx = int(para_idx)
    except (TypeError, ValueError):
        return None, None
    candidates = [
        p for p in passage_store._paragraphs
        if p.pmcid == pmcid and p.paragraph_index == para_idx
    ]
    if not candidates:
        return None, None
    para = candidates[0]

    sent_idx = field_obj.get("sentence_index")
    if sent_idx is not None and str(sent_idx) != "":
        try:
            s_i = int(sent_idx)
        except (TypeError, ValueError):
            return None, None
        offsets = para.sentence_span(s_i)
        if offsets is None:
            return None, None
        sentence = para.text[offsets[0]:offsets[1]]
        # The value must really be in the sentence the model pointed at. Without
        # this the sentence index alone would let any number be attached to any
        # sentence, which is a weaker guarantee than the quote contract it replaces.
        if str(value).strip() not in sentence:
            return None, None
        return str(value), PassageSpan(
            pmcid=pmcid, section_xpath=para.section_xpath,
            paragraph_index=para_idx, char_start=offsets[0], char_end=offsets[1],
            verbatim_quote=sentence, sentence_start=s_i, sentence_end=s_i,
            span_vocabulary="sentence",
            segmenter=_canon.segmenter_version(),
        )

    quote = field_obj.get("verbatim_quote")
    if not quote:
        return None, None
    offsets = para.span_for_quote(str(quote))
    if offsets is None:
        return None, None
    return str(value), PassageSpan(
        pmcid=pmcid, section_xpath=para.section_xpath,
        paragraph_index=para_idx, char_start=offsets[0], char_end=offsets[1],
        verbatim_quote=str(quote),
    )


def _plain(value: Any) -> str | None:
    """A model-supplied scalar, however the model chose to wrap it.

    The dossier prompt asks for grounded fields as objects carrying a value
    plus the sentence it came from. The model generalises that shape to the
    PLAIN fields too — a live run returned
    ``n_subjects = {"value": "Twenty", "paragraph_index": 7, "sentence_index": 0}``
    where a string was expected, and the whole assessment died in Pydantic
    validation after forty minutes of retrieval, inside a thread pool, on
    paper 23 of 60.

    So: unwrap ``{"value": x}`` to x, take anything else as written, and
    return None for an empty one. Dropping the span here is deliberate —
    these fields have no span column to put it in, and inventing one would
    assert a verification that never happened.
    """
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("value")
        if value is None:
            return None
    text = str(value).strip()
    return text or None


def _build_grounded_record(item: dict, record, passage_store) -> tuple[StudyEvidenceRecord | None, int]:
    species = _plain(item.get("species")) or ""
    if not species:
        return None, 0
    pmcid = item.get("pmcid") or ""
    fields: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "evaluation_id": record.id,
        "species": species,
        "sex": _plain(item.get("sex")),
        "life_stage": _plain(item.get("life_stage")),
        "stressor": _plain(item.get("stressor")),
        # Experimental arm per measurement (A8): concordance requires both KEs to
        # have changed in the same group. Stored as reported; never inferred.
        "up_arm": _plain(item.get("up_arm")),
        "dn_arm": _plain(item.get("dn_arm")),
        "n_subjects": _plain(item.get("n_subjects")),
        "up_effect": bool(item.get("up_effect", False)),
        "dn_effect": bool(item.get("dn_effect", False)),
        "pmcid": pmcid,
    }
    dropped = 0
    for value_field, span_field in _GROUNDED_FIELDS:
        value, span = _verify_span(item.get(value_field), passage_store)
        if value is None and item.get(value_field):
            dropped += 1  # a value was proposed but its span did not verify
        fields[value_field] = value
        fields[span_field] = span
        # backfill pmcid from a verified span if the record lacked one
        if not fields["pmcid"] and span is not None:
            fields["pmcid"] = span.pmcid
    return StudyEvidenceRecord(**fields), dropped


def format_study_records(records: list[StudyEvidenceRecord]) -> str:
    """Render verified study records for the §5.2 verdict prompt's {study_records}."""
    if not records:
        return "(no per-species study records could be grounded)"
    lines = []
    for r in records:
        up = _fmt_side("KEup", r.up_effect, r.up_dose, r.up_time, r.up_incidence)
        dn = _fmt_side("KEdown", r.dn_effect, r.dn_dose, r.dn_time, r.dn_incidence)
        scope = ", ".join(filter(None, [
            r.species,
            f"sex={r.sex}" if r.sex else None,
            f"life-stage={r.life_stage}" if r.life_stage else None,
            f"stressor={r.stressor}" if r.stressor else None,
            f"n={r.n_subjects}" if r.n_subjects else None,
        ]))
        tag = ""
        if r.domain_scope:
            tag = f" [{r.domain_scope.upper()}"
            if r.domain_basis:
                tag += f": {r.domain_basis}"
            tag += "]"
        # Arm match decides whether this record is a Handbook concordance unit (A8).
        from .domain_scope import concordance_unit
        unit = concordance_unit(r)
        arms = ""
        if r.up_arm or r.dn_arm:
            arms = f" arms(KEup={r.up_arm or 'unreported'}; KEdown={r.dn_arm or 'unreported'})"
        if unit == "both":
            arms += " [DEPENDENT CHANGE IN BOTH, same arm]"
        elif unit == "undetermined":
            arms += (" [both events changed but the arms could not be matched \u2014 "
                     "NOT counted as concordance]")
        # The concordance re-read's own words, where it ran. These are the three
        # characteristics A.3.2 defines empirical support in terms of, and they are
        # relational — no single field carries them.
        conc = "; ".join(filter(None, [
            f"dose: {r.dose_concordance}" if r.dose_concordance else None,
            f"temporal: {r.temporal_concordance}" if r.temporal_concordance else None,
            f"incidence: {r.incidence_concordance}" if r.incidence_concordance else None,
        ]))
        if r.same_experiment is False:
            conc = ("the two events were measured in SEPARATE experiments"
                    + (f"; {conc}" if conc else ""))
        lines.append(f"- [{r.pmcid}] {scope}: {up}; {dn}{arms}{tag}"
                     + (f"\n    concordance \u2014 {conc}" if conc else ""))
    return "\n".join(lines)


def _fmt_side(label: str, effect: bool, dose, time, incidence) -> str:
    bits = [f"affected={effect}"]
    if dose:
        bits.append(f"dose={dose}")
    if time:
        bits.append(f"time={time}")
    if incidence:
        bits.append(f"incidence={incidence}")
    return f"{label}({', '.join(bits)})"
