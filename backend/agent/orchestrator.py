"""
High-level orchestrator: CLI entry point for running a KER assessment.
Wraps the full pipeline: fetch → retrieve → assess → store → report.
"""

from __future__ import annotations

import logging
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from backend.agent.cancellation import JobCancelled, raise_if_cancelled
from backend.api.settings_mgr import get_cap
from backend.assessment import KERAssessor
from backend.assessment.run_provenance import capture_corpus_hash, detect_cap_degradations
from backend.sources.aopwiki import AopWikiSnapshot, fetch_ke, fetch_ker
from backend.models import EvaluationRecord
from backend.retrieval import EpmcClient, JatsChunker, search_articles
from backend.retrieval.epmc import (
    _DATE_WINDOW_YEARS, FullTextUnrenderable, resolve_date_range,
)
from backend.retrieval.fulltext import FetchResult, build_manifest_rows
from backend.retrieval.licence import LicenceRefused, partition_by_licence
from backend.retrieval.passage_store import PassageStore
from backend.retrieval.spec import SOURCE_MAIN, spec_from_resolved
from backend.store import CausalityStore
from backend.store.digest import jats_digest
from backend.synthesis import render_report

log = logging.getLogger(__name__)


def run_ker_assessment(
    ker_id: str,
    *,
    force_new: bool = False,
    max_articles: int | None = None,
    db_path: str | None = None,
    snapshot_path: str | None = None,
    output_dir: Path = Path("output"),
    progress_cb: Callable[[str], None] | None = None,
    topics_selected: list[str] | None = None,
    cancel_check: Callable[[], bool] | None = None,
    store: CausalityStore | None = None,
    fulltext_cache=None,
) -> EvaluationRecord:
    """Run one KER assessment end to end.

    ``cancel_check`` makes this path stop when the user asks it to, exactly as
    the API's own ``/evaluate`` pipeline does: it is polled at every stage
    boundary and handed down to the retrieval walk, the assessor and the topic
    pass, and :class:`~backend.agent.cancellation.JobCancelled` is raised before
    the next stage starts. Nothing is persisted after a cancellation, so a
    stopped run leaves no partial evaluation behind. ``None`` — the CLI default
    — restores the behaviour this function had before cancellation existed: no
    polling at all.
    """
    _started = time.monotonic()

    def _log(msg: str) -> None:
        log.info(msg)
        if progress_cb:
            progress_cb(msg)

    def _stop() -> None:
        raise_if_cancelled(cancel_check)

    # A caller that already holds the process store passes it in: with
    # PONDER_SPLIT_DB a second store on the same files cannot ATTACH them
    # (rollout step 2 review). A store passed in is the caller's to close.
    owns_store = store is None
    if owns_store:
        store = CausalityStore(db_path)
    existing = store.list_evaluations_for_ker(ker_id)
    if existing and not force_new:
        _log(f"{len(existing)} existing evaluation(s) found for KER {ker_id}. Loading latest.")
        return existing[-1]

    _log(f"Starting new evaluation for KER {ker_id}…")
    snap_p = snapshot_path or os.getenv("AOPWIKI_DUMP_PATH", "data/aop-wiki-snapshot.xml")
    snapshot = AopWikiSnapshot(Path(snap_p)) if Path(snap_p).exists() else None

    ker = fetch_ker(ker_id, snapshot)
    up_ke = fetch_ke(ker.upstream_ke_id, snapshot)
    dn_ke = fetch_ke(ker.downstream_ke_id, snapshot)
    _log(f"KER: {up_ke.title} → {dn_ke.title}")
    from backend.sources.aopwiki import is_stub
    if is_stub(ker) or is_stub(up_ke) or is_stub(dn_ke):
        raise RuntimeError(
            f"AOP-Wiki structure for KER {ker_id} could not be resolved "
            "(no snapshot and the native AOP-Wiki JSON feed was unreachable). "
            "Provide an AOP-Wiki snapshot or restore network access; the assessment "
            "was NOT run on placeholder structure."
        )

    version = store.next_version(ker_id)
    from backend.assessment import expand_selection
    record = EvaluationRecord(
        id=str(uuid.uuid4()),
        ker_id=ker_id,
        version=version,
        aop_wiki_snapshot_version=ker.aop_wiki_snapshot_version,
        ker_structure=ker,
        upstream_ke=up_ke,
        downstream_ke=dn_ke,
        topics_selected=expand_selection(topics_selected),
    )

    # What produced this run: provider, per-stage models, effective caps, the
    # named preset when the caps match one, and the code version. The API path
    # has captured this since the fingerprint existed; this path did not, so a
    # CLI run stored run_fingerprint=None and nothing downstream — the cap
    # degradation check, the corpus hash, the report's provenance block — had
    # anything to read (R-08).
    from backend.assessment.run_provenance import capture_fingerprint
    record.run_fingerprint = capture_fingerprint(ker.aop_wiki_snapshot_version)
    if record.run_fingerprint.preset:
        _log(f"Run configuration: {record.run_fingerprint.preset} preset")

    eff_max_articles = max_articles if max_articles is not None else get_cap("MAX_ARTICLES")
    # Stage boundary: before anything is retrieved. A run stopped here has cost
    # the structure lookups only.
    _stop()
    _log("Searching Europe PMC…")
    query = f"{up_ke.title} {dn_ke.title}"
    # One clock read for the publication window, at the job boundary (R-06).
    date_range = resolve_date_range()
    record.date_window_years = _DATE_WINDOW_YEARS
    _resolved: dict = {}
    articles, expanded_terms, total_hits = search_articles(
        query, store=store, max_results=eff_max_articles,
        date_range=date_range, resolved=_resolved,
    )
    record.search_terms_used = expanded_terms
    record.topic_queries = {"search": query}
    record.retrieval_specs.append(spec_from_resolved(
        _resolved, source=SOURCE_MAIN, epmc_total_hit_count=total_hits))
    record.articles_metadata = [
        {
            "pmcid": a.pmcid, "pmid": a.pmid, "title": a.title,
            "authors": a.authors, "journal": a.journal,
            "year": a.year, "doi": a.doi, "apa7": a.apa7_citation(),
            "licence": a.licence.value, "licence_url": a.licence_url,
        }
        for a in articles if a.pmcid
    ]
    _log(f"Found {len(articles)} articles. Fetching full texts…")
    epmc = EpmcClient(cache=fulltext_cache)
    chunker = JatsChunker()
    all_paragraphs = []
    # The same accounting the API path keeps, so the corpus manifest can be built
    # from one definition rather than two (R-05/R-08).
    ftres = FetchResult()
    candidates = [a for a in articles if a.pmcid]
    # Licence gate before any download; refused papers are recorded, not fetched.
    allowed, refused = partition_by_licence(candidates)
    for art, status in refused:
        ftres.failures[art.pmcid] = (
            status, f"Licence {art.licence.value} is not on the full-text allow list.")
    epmc.register_licences(allowed)
    for art in allowed:
        # Between papers, not inside one: the fetch in flight is allowed to
        # return and the next one is never started.
        if cancel_check is not None and cancel_check():
            _log("⛔ Full-text retrieval stopped at the user's request.")
            raise JobCancelled()
        ftres.attempted += 1
        try:
            xml_text = epmc.fetch_fulltext_xml(art.pmcid)
        except LicenceRefused as exc:
            ftres.failures[art.pmcid] = (exc.status, str(exc))
            _log(f"  \u26a0 {exc}")
            continue
        except FullTextUnrenderable as exc:
            # Europe PMC holds no servable full text for this record; the walk
            # reads the rest rather than ending on one unreadable paper.
            ftres.ft_unrenderable += 1
            ftres.failures[art.pmcid] = ("unrenderable", str(exc))
            _log(f"  \u26a0 {exc} Skipping it.")
            continue
        if xml_text:
            paras = chunker.chunk(art.pmcid, xml_text)
            all_paragraphs.extend(paras)
            record.pmcids_retrieved.append(art.pmcid)
            ftres.pmcids_retrieved.append(art.pmcid)
            ftres.body_digests[art.pmcid] = jats_digest(xml_text)
            ftres.paragraph_counts[art.pmcid] = len(paras)
            ftres.fetched_at[art.pmcid] = datetime.now(timezone.utc)
            src = getattr(epmc, "fulltext_sources", {}).get(art.pmcid, "europepmc")
            ftres.fulltext_sources[art.pmcid] = src
            ftres.ft_pmc_fallback += src == "pmc"
            ftres.fetched += 1
        else:
            ftres.ft_404 += 1
            ftres.failures[art.pmcid] = (
                "no_fulltext", "The full-text source has no open-access full text (HTTP 404).")
    fetched = ftres.fetched
    # QL-4: stamp the stricter of the metadata and the article-text licence.
    from backend.retrieval.licence import restrict_metadata
    restrict_metadata(record.articles_metadata, getattr(epmc, "text_licences", {}))
    # Pin the corpus: which paper, and which TEXT of that paper, this run read.
    record.corpus_digest.update(ftres.body_digests)
    if record.run_fingerprint is not None:
        record.run_fingerprint.corpus_hash = capture_corpus_hash(record.pmcids_retrieved)
    try:
        store.save_corpus_manifest(
            record.id, build_manifest_rows(candidates, ftres))
    except Exception as exc:   # noqa: BLE001 — provenance must not fail a run
        log.warning("corpus manifest not written for %s: %s", record.id, exc)
    _log(f"Indexed {len(all_paragraphs)} paragraphs.")
    ps = PassageStore(all_paragraphs)

    from backend.llm_provider import api_key as _provider_api_key
    # paper_store: the shared ``paper`` table, so a paper's design is assigned on
    # this path as it is in the API (without it no statement carries a design).
    assessor = KERAssessor(api_key=_provider_api_key(), passage_store=ps,
                           paper_store=store)
    # Before extraction, and then throughout it: ``assess`` hands the same check
    # to the gather, the per-axis sweeps, the verdicts and ``run_topics``, which
    # is where the model spend of a KER assessment actually is.
    _stop()
    record = assessor.assess(record, progress_cb=_log, cancel_check=cancel_check)
    # ``assess`` and ``run_topics`` stop cooperatively rather than raising, so a
    # run cancelled inside them arrives here with a partial record. It must not
    # be written: a half-assessed evaluation stored as a complete one is the
    # failure mode cancellation exists to avoid.
    _stop()

    from backend.synthesis.prisma import populate_prisma_counts
    populate_prisma_counts(
        record, identified=total_hits or len(articles), articles=articles,
        screened=len(articles), fulltext_retrieved=fetched,
    )
    # Everything the run had to do differently from its configuration. Reachable
    # on this path only now that the fingerprint it compares against exists.
    detect_cap_degradations(record)

    # Last boundary before anything is written.
    _stop()
    record.duration_seconds = round(time.monotonic() - _started, 1)
    store.save_evaluation(record)
    assessor.match_claims(store, record.id, _log)

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / f"ker_{ker_id}_v{version}_report.md"
    report_path.write_text(render_report(record), encoding="utf-8")
    _log(f"Report written to {report_path}")

    from backend.synthesis.xml_builder import export_to_file
    xml_path = output_dir / f"ker_{ker_id}_v{version}.xml"
    errors = export_to_file(record, xml_path)
    if errors:
        _log(f"XML validation warnings: {errors}")
    else:
        _log(f"XML exported to {xml_path}")

    if owns_store:
        store.close()
    return record
