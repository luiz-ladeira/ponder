"""
The AOP synthesis agent — the new agent the AOP layer adds.

It composes the AOP-level sections from two inputs and nothing else:

(a) the AOP's own context — title, topology, each key
    event's biological level **and where that level came from**, the stressors
    and the applicability; and
(b) the assessments of the individual relationships, **as already stored**.

Three constraints are structural rather than stylistic, and each is enforced in
code below rather than asked for in a prompt:

* **It reads stored KER records. It never retrieves and never re-rates.**
  ``_ker_digest`` is built from ``EvaluationRecord`` objects loaded from the
  store; no retrieval client and no rating function is reachable from here.

* **Every claim is traceable.** Each section's output is a list of claims, each
  naming the KER evaluations and grounded statements it rests on. A claim citing
  a relationship that is not in this AOP is recorded in ``ungrounded_citations``
  and marked, never silently deleted: an untraceable claim is a finding, and the
  KER layer holds the same contract.

* **It produces no aggregate High/Moderate/Low.** ``_as_topic_result`` discards
  any rating a model returns for an unrated topic and records that it did. §4
  integrates the component assessments; it does not reduce them.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from backend.assessment.aop_topics import AOP_TOPIC_REGISTRY, AopTopicKind
from backend.models.aop import AopEvaluationRecord, AopKerLink
from backend.models.evaluation import EvaluationRecord, TopicResult

log = logging.getLogger(__name__)

#: ``prompt -> parsed JSON``. Injected so the agent runs against the live model
#: client in the application and against a scripted stub in the tests, with no
#: branch inside the agent itself and no network reachable from it.
LlmJson = Callable[[str], dict]


#: Sections whose prompt asks for no uncertainties (plan items 14 and 19), and
#: whose uncertainties the engine writes (item 16, decision C).
_NO_UNCERTAINTIES = frozenset({"aop_overall_description", "potential_applications",
                               "aop_weight_of_evidence"})


class AopSynthesisAgent:
    """Composes the §4 sections from the AOP context and the stored KER reports."""

    def __init__(self, llm_json: LlmJson,
                 progress_cb: Callable[[str], None] | None = None) -> None:
        self._llm = llm_json
        self._progress = progress_cb

    def _log(self, msg: str) -> None:
        log.info(msg)
        if self._progress:
            self._progress(msg)

    # ── the sections ──────────────────────────────────────────────────────────

    def compose(self, record: AopEvaluationRecord,
                children: dict[str, EvaluationRecord],
                essentiality_digest: str = "") -> dict[str, TopicResult]:
        """Every narrative AOP topic, in registry order.

        ``children`` maps evaluation id → the stored KER record. A link whose
        evaluation is missing from it is reported as unassessed rather than
        quietly omitted.
        """
        from backend.assessment import aop_prompts as P

        topology = render_topology(record)
        digest = self._ker_digest(record, children)
        counts = rating_summary(record, children)
        out: dict[str, TopicResult] = {}

        sections = (
            ("aop_overall_description", lambda: P.build_aop_overall_description_prompt(
                aop_title=record.title,
                topology=topology, ker_digest=digest)),
            ("aop_domain_of_applicability", lambda: P.build_aop_domain_of_applicability_prompt(
                aop_title=record.title, topology=topology,
                ker_domains=self._facet_digest(record, children, "applicability"),
                coverage=domain_coverage(record, children))),
            ("aop_weight_of_evidence", lambda: P.build_aop_weight_of_evidence_prompt(
                aop_title=record.title, topology=topology, ker_digest=digest,
                essentiality_digest=essentiality_digest,
                rating_counts=counts["text"])),
            ("aop_known_modulating_factors", lambda: P.build_aop_modulating_factors_prompt(
                aop_title=record.title,
                ker_modulators=self._facet_digest(record, children, "modulating"))),
            ("aop_quantitative_considerations",
             lambda: P.build_aop_quantitative_considerations_prompt(
                 aop_title=record.title, topology=topology,
                 ker_quantitative=self._facet_digest(record, children, "quantitative"),
                 supply=quantitative_supply(record, children))),
        )
        for key, build in sections:
            out[key] = self._run_section(key, build, record, children)

        # Decision C: the weight-of-evidence uncertainties are the counts, the
        # Not Specified count and the weakest relationship, written from the
        # stored ratings. No dominant item is picked.
        woe = out["aop_weight_of_evidence"]
        if not woe.extra.get("failed"):
            woe.uncertainties = counts["text"]
            woe.extra["rating_counts"] = counts["counts"]
            woe.extra["weakest_kers"] = counts["weakest"]

        # §4F reads what §4C concluded, so it runs after it.
        woe = out.get("aop_weight_of_evidence")
        out["potential_applications"] = self._run_section(
            "potential_applications",
            lambda: P.build_aop_potential_applications_prompt(
                aop_title=record.title,
                woe_digest=(woe.narrative if woe else "")),
            record, children)
        return out

    def _run_section(self, key: str, build: Callable[[], str],
                     record: AopEvaluationRecord,
                     children: dict[str, EvaluationRecord]) -> TopicResult:
        spec = AOP_TOPIC_REGISTRY[key]
        self._log(f"AOP synthesis: {spec.label} (Handbook §{spec.handbook_section})…")
        try:
            out = self._llm(build()) or {}
        except Exception as exc:   # noqa: BLE001 — a failed section is reported, not hidden
            log.warning("AOP section %s failed: %s", key, exc)
            return TopicResult(
                topic_key=key, kind=spec.kind.value,
                narrative="",
                uncertainties=("This section was not produced: the call did not "
                               f"complete ({exc.__class__.__name__}). Nothing was "
                               "assessed here, and the absence of text must not be "
                               "read as an absence of findings."),
                no_evidence=True,
                extra={"provenance": "the call did not complete", "failed": True},
            )
        return self._as_topic_result(key, out, record, children)

    # ── output contract ───────────────────────────────────────────────────────

    def _as_topic_result(self, key: str, out: dict, record: AopEvaluationRecord,
                         children: dict[str, EvaluationRecord]) -> TopicResult:
        spec = AOP_TOPIC_REGISTRY[key]
        known_kers = {link.ker_id for link in record.ker_links}
        known_statements = {s.id for rec in children.values() for s in rec.statements}
        known_statements |= {s.public_id for rec in children.values()
                             for s in rec.statements if s.public_id}

        claims: list[dict] = []
        ungrounded: list[str] = []
        statement_ids: list[str] = []
        source_evals: list[str] = []
        for raw in (out.get("claims") or []):
            if not isinstance(raw, dict):
                continue
            text = str(raw.get("text") or "").strip()
            if not text:
                continue
            kers = [str(k) for k in (raw.get("source_ker_ids") or [])]
            stmts = [str(s) for s in (raw.get("statement_ids") or [])]
            # A citation outside this AOP, or a statement no child record holds,
            # is RECORDED. It is a traceability failure a reader has to be able
            # to see, and deleting it would hide exactly that.
            unknown = ([k for k in kers if k not in known_kers]
                       + [s for s in stmts if known_statements and s not in known_statements])
            ungrounded.extend(unknown)
            kept_kers = [k for k in kers if k in known_kers]
            claims.append({
                "text": text,
                "source_ker_ids": kept_kers,
                "statement_ids": stmts,
                "not_characterised": bool(raw.get("not_characterised")),
                "ungrounded_citations": unknown,
            })
            statement_ids.extend(stmts)
            for k in kept_kers:
                link = record.link(k)
                if link and link.evaluation_id:
                    source_evals.append(link.evaluation_id)

        narrative = " ".join(c["text"] for c in claims).strip()
        if not narrative:
            narrative = str(out.get("narrative") or "").strip()

        rating = None
        dropped_rating = out.get("rating") or out.get("confidence")
        if spec.rated:
            rating = _confidence(dropped_rating)
        elif dropped_rating:
            # Handbook §4 defines no aggregate level for this section. A model
            # that returns one is not obeyed, and the attempt is recorded.
            log.warning("AOP topic %s returned a rating %r; discarded — §4 defines "
                        "no aggregate level for this section.", key, dropped_rating)

        provenance = _provenance(spec, record, sorted(set(source_evals)))
        return TopicResult(
            topic_key=key,
            kind=spec.kind.value,
            rating=rating,
            narrative=narrative,
            narrative_claims=claims,
            ungrounded_citations=sorted(set(ungrounded)),
            uncertainties=("" if key in _NO_UNCERTAINTIES
                           else str(out.get("uncertainties") or "").strip()),
            supporting_statement_ids=sorted(set(statement_ids)),
            no_evidence=not narrative,
            extra={
                "provenance": provenance,
                "source_evaluation_ids": sorted(set(source_evals)),
                "discarded_rating": str(dropped_rating) if (dropped_rating and not spec.rated) else "",
            },
        )

    # ── the material the sections reason over ─────────────────────────────────

    def _ker_digest(self, record: AopEvaluationRecord,
                    children: dict[str, EvaluationRecord]) -> str:
        blocks: list[str] = []
        for link in record.ker_links:
            blocks.append(_link_block(link, children.get(link.evaluation_id or "")))
        return "\n\n".join(blocks) or "No relationship in this AOP has been assessed yet."

    def _facet_digest(self, record: AopEvaluationRecord,
                      children: dict[str, EvaluationRecord], facet: str) -> str:
        keys = {
            "applicability": ("taxonomic_applicability", "sex_applicability",
                              "life_stage_applicability", "domain_of_applicability"),
            "modulating": ("modulating_factors",),
            "quantitative": ("quantitative_understanding", "response_response_relationship",
                             "time_scale", "feedback_loops"),
        }[facet]
        blocks: list[str] = []
        for link in record.ker_links:
            rec = children.get(link.evaluation_id or "")
            if rec is None:
                blocks.append(f"### KER {link.ker_id} ({link.adjacency.value})\n"
                              "Not assessed — nothing to report for this relationship.")
                continue
            lines = [f"### KER {link.ker_id} ({link.adjacency.value}): {link.title}",
                     f"evaluation_id: {rec.id}"]
            for key in keys:
                tr = (rec.topic_results or {}).get(key)
                if tr is None:
                    continue
                rating = f" [{tr.rating.value}]" if tr.rating else ""
                lines.append(f"- {key}{rating}: {_trim(tr.narrative, 900)}")
                if tr.table_rows:
                    lines.append(f"  rows: {tr.table_rows[:8]}")
                if tr.uncertainties:
                    lines.append(f"  uncertainties: {_trim(tr.uncertainties, 400)}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks) or "No relationship in this AOP has been assessed yet."


# ── facts counted from the stored KER assessments ────────────────────────────

_LEVELS = ("High", "Moderate", "Low", "Not Specified")
_CONSIDERATIONS = (("biological_plausibility", "biological plausibility"),
                   ("empirical_support", "empirical support"),
                   ("quantitative_understanding", "quantitative understanding"))


_INSTRUMENT_FAILURES = ("call_failed", "unparseable")
_RANKED = ("biological_plausibility", "empirical_support")


def rating_summary(record: AopEvaluationRecord,
                   children: dict[str, EvaluationRecord]) -> dict:
    """Counts by rating per consideration, the Not Specified count, the weakest KER.

    Written from the stored ratings. No aggregate rating and no dominant item.
    """
    counts = {key: dict.fromkeys(_LEVELS, 0) for key, _ in _CONSIDERATIONS}
    lowest: dict[str, int] = {}
    n_assessed = 0
    n_failed = 0
    for link in record.ker_links:
        rec = children.get(link.evaluation_id or "")
        tbh = rec.tailored_bh if rec else None
        if tbh is None:
            continue
        n_assessed += 1
        for key, _ in _CONSIDERATIONS:
            cons = getattr(tbh, key, None)
            if cons is None:                       # an axis never rated is Not Specified
                counts[key]["Not Specified"] += 1
            elif cons.abstention_kind in _INSTRUMENT_FAILURES:
                n_failed += 1                      # nothing was assessed: not a finding
            else:
                counts[key][cons.rating.value] += 1
        # Weakest: lowest rated level of the two Handbook considerations. Not
        # Specified is the absence of a call, not a level, so it does not rank;
        # quantitative understanding is a non-Handbook roll-up and does not rank.
        ranked = [_LEVELS.index(c.rating.value) for k in _RANKED
                  if (c := getattr(tbh, k, None)) is not None
                  and c.abstention_kind not in _INSTRUMENT_FAILURES
                  and c.rating.value != "Not Specified"]
        if ranked:
            lowest[link.ker_id] = max(ranked)      # higher index = lower level
    n_total = len(record.ker_links)
    if not n_assessed:
        return {"text": (f"No relationship in this AOP has a stored rating "
                         f"({n_total} not assessed)."),
                "counts": counts, "weakest": []}
    parts = [f"Ratings across {n_assessed} assessed relationship(s):"]
    for key, label in _CONSIDERATIONS:
        parts.append(f"{label}: " + ", ".join(f"{lv} {counts[key][lv]}" for lv in _LEVELS) + ";")
    ns = sum(c["Not Specified"] for c in counts.values())
    parts.append(f"Not Specified, total across the three considerations: {ns}.")
    weakest: list[str] = []
    if lowest:
        floor = max(lowest.values())
        weakest = [k for k, r in lowest.items() if r == floor]
        parts.append(f"Weakest relationship ({_LEVELS[floor]} on biological plausibility "
                     f"or empirical support): " + ", ".join(f"KER {k}" for k in weakest) + ".")
    else:
        parts.append("No relationship has a rated biological plausibility or empirical support.")
    if n_failed:
        parts.append(f"{n_failed} rating(s) did not complete and are not counted.")
    if n_total > n_assessed:
        parts.append(f"{n_total - n_assessed} of {n_total} relationships not assessed.")
    return {"text": " ".join(parts), "counts": counts, "weakest": weakest}


def domain_coverage(record: AopEvaluationRecord,
                    children: dict[str, EvaluationRecord]) -> str:
    """Which relationships lack taxonomic, sex or life-stage evidence."""
    axes = (("taxonomic_applicability", "taxonomic"), ("sex_applicability", "sex"),
            ("life_stage_applicability", "life stage"))
    lines: list[str] = []
    for link in record.ker_links:
        rec = children.get(link.evaluation_id or "")
        if rec is None:
            lines.append(f"- KER {link.ker_id}: not assessed.")
            continue
        missing = []
        for key, label in axes:
            tr = (rec.topic_results or {}).get(key)
            if tr is None or tr.no_evidence or not (tr.table_rows or tr.narrative.strip()):
                missing.append(label)
        if missing:
            lines.append(f"- KER {link.ker_id}: no {', '.join(missing)} evidence.")
    n = len(record.ker_links)
    head = f"Coverage across {n} relationship(s)."
    return head + ("\n" + "\n".join(lines) if lines
                   else " Every relationship has taxonomic, sex and life-stage evidence.")


def quantitative_supply(record: AopEvaluationRecord,
                        children: dict[str, EvaluationRecord]) -> str:
    n = sum(1 for link in record.ker_links
            if (rec := children.get(link.evaluation_id or "")) and rec.quantitative_findings)
    return f"{n} of {len(record.ker_links)} relationships supply quantitative inputs."


# ── rendering helpers, shared with the report and the export ──────────────────

def render_topology(record: AopEvaluationRecord) -> str:
    """The ordered key events with their levels, and how each level was obtained.

    The level annotation travels with the topology everywhere it is rendered, so
    an inferred or user-placed level can never be read as an AOP-Wiki lookup.
    """
    lines: list[str] = []
    for ke in record.key_events:
        lines.append(f"- [{ke.role.value}] {ke.title} (id {ke.id}) — "
                     f"biological level: {ke.level_annotation()}")
    lines.append("")
    for link in record.ker_links:
        span = (f", crosses {link.level_span} level(s)"
                if link.crosses_levels else ", within one level")
        lines.append(f"- KER {link.ker_id}: {link.upstream_ke_id} → "
                     f"{link.downstream_ke_id} [{link.adjacency.value}{span}]")
    return "\n".join(lines)


def _link_block(link: AopKerLink, rec: EvaluationRecord | None) -> str:
    head = (f"### KER {link.ker_id} — {link.title or 'untitled'}\n"
            f"adjacency: {link.adjacency.value}; "
            f"crosses_levels: {link.crosses_levels} (span {link.level_span})")
    if link.caveat:
        head += f"\ncaveat: {link.caveat}"
    if rec is None:
        return head + "\nstatus: not assessed. Nothing may be claimed from this " \
                      "relationship."
    head += f"\nevaluation_id: {rec.id} (version {rec.version})"
    tbh = rec.tailored_bh
    if tbh is not None:
        head += (f"\n- biological plausibility [{tbh.biological_plausibility.rating.value}]: "
                 f"{_trim(tbh.biological_plausibility.narrative, 1200)}"
                 f"\n- empirical support [{tbh.empirical_support.rating.value}]: "
                 f"{_trim(tbh.empirical_support.narrative, 1200)}")
        qu = tbh.quantitative_understanding
        if qu is not None:
            head += (f"\n- quantitative understanding [{qu.rating.value}]: "
                     f"{_trim(qu.narrative, 900)}")
        head += (f"\n- KER confidence summary indicator: {tbh.overall_ker_woe.value}"
                 "  (a Ponder convenience indicator, not a Handbook element)")
        ids = sorted(set(tbh.biological_plausibility.supporting_statement_ids
                         + tbh.empirical_support.supporting_statement_ids))
        if ids:
            head += f"\n- statement ids behind those ratings: {', '.join(ids[:40])}"
    else:
        head += "\n- no ratings were derived for this relationship."
    return head


def _provenance(spec, record: AopEvaluationRecord, source_evals: list[str]) -> str:
    if spec.kind is AopTopicKind.STRUCTURAL:
        return "read from the AOP-Wiki record; no model call"
    n = len(source_evals) or record.n_done()
    return (f"composed from {n} stored KER assessment(s) of the "
            f"{len(record.ker_links)} relationship(s) in this AOP; no literature "
            f"was retrieved and no relationship was re-rated")


def _confidence(value):
    from backend.models.xsd_types import ConfidenceLevel
    try:
        return ConfidenceLevel(str(value).strip())
    except Exception:   # noqa: BLE001
        return ConfidenceLevel.NOT_SPECIFIED


def _trim(text: str | None, n: int) -> str:
    t = (text or "").strip()
    return t if len(t) <= n else t[:n].rstrip() + " […]"
