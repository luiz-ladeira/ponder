"""One-off, idempotent backfills for stored statements (QL-2, QL-4).

Both are dry runs unless ``apply=True``; the scripts in ``scripts/`` expose that
as ``--apply``. Neither is run by the application. They are for an operator,
with a backup, against a database the operator names.

* ``backfill_quote_hashes``: statements written before the verification triple
  have no ``quote_sha256``. It is computed from the stored quote, and the offsets
  from the stored span, in both statement tables (column and payload copy).
* ``backfill_licences``: statements whose licence is UNKNOWN get the stricter of
  the licence the metadata lookup gives and any licence already recorded for the
  paper, in the three places the licence is kept: the statement table, the
  statement bank and the evaluation payload. Licence fields only. The statement
  text, quote, ratings and timestamps are not touched; one audit row records the
  run.
* ``backfill_votes``: bring stored bank statuses under the vote rule (P2).
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import Callable
from types import SimpleNamespace

from backend.retrieval.licence import Licence, stricter

log = logging.getLogger(__name__)

#: (table, key column) of the two statement copies that carry the licence columns.
STATEMENT_TABLES = (("grounded_statements", "id"),
                    ("statement_bank", "statement_id"))

ACTOR = SimpleNamespace(user_id=None, name="backfill script", email=None, orcid=None)


def _as_licence(value) -> Licence:
    try:
        return Licence(value)
    except ValueError:
        return Licence.UNKNOWN


def backfill_quote_hashes(conn, *, apply: bool = False) -> dict:
    """Fill ``quote_sha256`` (and empty ``quote_offsets``) from the stored quote."""
    from backend.assessment.source_stamp import sha256_normalised
    report = {"applied": apply}
    for table, key in STATEMENT_TABLES:
        rows = conn.execute(
            f"SELECT {key}, CAST(payload AS VARCHAR) FROM {table} "
            "WHERE quote_sha256 IS NULL").fetchall()
        n = 0
        for row_id, payload in rows:
            data = json.loads(payload)
            span = data.get("span") or {}
            quote = span.get("verbatim_quote")
            if not quote:
                continue
            n += 1
            if not apply:
                continue
            sha = sha256_normalised(quote)
            offsets = f"{span.get('char_start')}:{span.get('char_end')}"
            data["quote_sha256"] = sha
            data["quote_offsets"] = data.get("quote_offsets") or offsets
            conn.execute(
                f"UPDATE {table} SET quote_sha256=?, "
                "quote_offsets=COALESCE(quote_offsets, ?), "
                f"payload=CAST(? AS JSON) WHERE {key}=?",
                [sha, offsets, json.dumps(data, ensure_ascii=False), row_id])
        report[table] = n
    # The statement model's copy (``evidence_item``) carries the quote in a column.
    items = conn.execute(
        "SELECT id, quote, char_start, char_end FROM evidence_item "
        "WHERE quote_sha256 IS NULL").fetchall()
    report["evidence_item"] = len(items)
    if apply:
        for item_id, quote, start, end in items:
            conn.execute(
                "UPDATE evidence_item SET quote_sha256=?, "
                "quote_offsets=COALESCE(quote_offsets, ?) WHERE id=?",
                [sha256_normalised(quote), f"{start}:{end}", item_id])
    return report


def _statement_pmcids(conn, evaluation_ids) -> dict[str, set[str]]:
    """pmcid -> evaluation ids, for statements whose licence is UNKNOWN."""
    sql = ("SELECT evaluation_id, json_extract_string(payload, '$.span.pmcid') "
           "FROM grounded_statements WHERE COALESCE(source_licence, 'UNKNOWN') = 'UNKNOWN'")
    params: list = []
    if evaluation_ids:
        sql += " AND evaluation_id IN (" + ",".join("?" * len(evaluation_ids)) + ")"
        params = list(evaluation_ids)
    out: dict[str, set[str]] = {}
    for eval_id, pmcid in conn.execute(sql, params).fetchall():
        if pmcid:
            out.setdefault(pmcid, set()).add(eval_id)
    return out


def _recorded_licences(conn, pmcid: str, eval_ids: set[str]) -> list[Licence]:
    """Licences already on record for ``pmcid`` in the evaluations' own payloads."""
    found: list[Licence] = []
    for eval_id in eval_ids:
        row = conn.execute("SELECT CAST(payload AS VARCHAR) FROM evaluations "
                           "WHERE id=?", [eval_id]).fetchone()
        for meta in (json.loads(row[0]).get("articles_metadata") or []) if row else []:
            if meta.get("pmcid") == pmcid:
                lic = _as_licence(meta.get("licence"))
                if lic is not Licence.UNKNOWN:
                    found.append(lic)
    return found


def backfill_licences(conn, *, lookup: Callable[[list[str]], dict],
                      evaluation_ids: list[str] | None = None,
                      apply: bool = False) -> dict:
    """Stamp the stricter licence on statements whose licence is UNKNOWN.

    ``lookup(pmcids)`` is called ONCE with every paper and returns
    ``{pmcid: (Licence, licence_url)}``; a paper it does not answer for, or
    answers UNKNOWN for, stays as it is (nothing is learnt, so nothing is
    changed). ``evaluation_ids`` limits the run; None means every UNKNOWN row.
    """
    from backend.store import accounts as acc
    papers = _statement_pmcids(conn, evaluation_ids)
    looked_up = lookup(sorted(papers)) if papers else {}
    plan: dict[str, tuple[Licence, str | None]] = {}
    for pmcid, eval_ids in papers.items():
        found, url = looked_up.get(pmcid, (Licence.UNKNOWN, None))
        found = _as_licence(found)
        if found is Licence.UNKNOWN:
            continue
        licence = found
        for recorded in _recorded_licences(conn, pmcid, eval_ids):
            licence = stricter(licence, recorded)
        plan[pmcid] = (licence, url if licence is found else None)

    report = {"applied": apply, "papers_unknown": len(papers),
              "papers_resolved": len(plan), "grounded_statements": 0,
              "statement_bank": 0, "evaluations": 0, "by_licence": {}}
    for pmcid, (licence, url) in plan.items():
        for table, key in STATEMENT_TABLES:
            rows = conn.execute(
                f"SELECT {key}, CAST(payload AS VARCHAR) FROM {table} WHERE "
                "COALESCE(source_licence,'UNKNOWN')='UNKNOWN' AND "
                "json_extract_string(payload,'$.span.pmcid')=?" + _in(evaluation_ids),
                [pmcid, *(evaluation_ids or [])]).fetchall()
            report[table] += len(rows)
            if table == "grounded_statements":
                report["by_licence"][licence.value] = (
                    report["by_licence"].get(licence.value, 0) + len(rows))
            if not apply:
                continue
            if table == "grounded_statements":
                conn.execute(
                    "UPDATE evidence_item SET source_licence=?, source_licence_url=? "
                    "WHERE pmcid=? AND source_licence='UNKNOWN'"
                    + _in(evaluation_ids, "origin_evaluation_id"),
                    [licence.value, url, pmcid, *(evaluation_ids or [])])
            for row_id, payload in rows:
                data = json.loads(payload)
                data["source_licence"] = licence.value
                data["source_licence_url"] = url
                conn.execute(
                    f"UPDATE {table} SET source_licence=?, source_licence_url=?, "
                    f"payload=CAST(? AS JSON) WHERE {key}=?",
                    [licence.value, url, json.dumps(data, ensure_ascii=False), row_id])
        for eval_id in papers[pmcid]:
            if apply:
                report["evaluations"] += _stamp_evaluation(conn, eval_id, pmcid,
                                                           licence, url)
    if apply and plan:
        acc.record_audit(
            conn, actor=ACTOR, action="licence.backfill",
            subject_kind="statements", subject_id="UNKNOWN",
            field="source_licence", before="UNKNOWN",
            after=json.dumps(report["by_licence"], sort_keys=True),
            note=f"{len(plan)} paper(s); licence fields only")
    return report


def _in(evaluation_ids, column: str = "evaluation_id") -> str:
    if not evaluation_ids:
        return ""
    return f" AND {column} IN (" + ",".join("?" * len(evaluation_ids)) + ")"


def _stamp_evaluation(conn, eval_id: str, pmcid: str, licence: Licence,
                      url: str | None) -> int:
    """Licence fields in one evaluation payload: the paper's metadata entry and
    the embedded statements of that paper. Returns 1 when the payload changed."""
    row = conn.execute("SELECT CAST(payload AS VARCHAR) FROM evaluations WHERE id=?",
                       [eval_id]).fetchone()
    if not row:
        return 0
    data = json.loads(row[0])
    changed = False
    for meta in data.get("articles_metadata") or []:
        if meta.get("pmcid") == pmcid and _as_licence(meta.get("licence")) is Licence.UNKNOWN:
            meta["licence"], meta["licence_url"] = licence.value, url
            changed = True
    for stmt in data.get("statements") or []:
        if (((stmt.get("span") or {}).get("pmcid") == pmcid)
                and _as_licence(stmt.get("source_licence")) is Licence.UNKNOWN):
            stmt["source_licence"], stmt["source_licence_url"] = licence.value, url
            changed = True
    if changed:
        conn.execute("UPDATE evaluations SET payload=CAST(? AS JSON) WHERE id=?",
                     [json.dumps(data, ensure_ascii=False), eval_id])
    return int(changed)


def backfill_votes(store, *, apply: bool = False) -> dict:
    """Bring stored bank statuses under the vote rule (P2). Dry run by default.

    Classes of bank row, reported by count and by id:

    * ``a_consistent``: has votes and the stored status is what the rule gives.
    * ``b_rewrite``: has votes and the stored status differs; the rule wins.
    * ``c_legacy_override``: a status but no votes (or only an admin's ruling
      then), so it is kept as an audited admin override (decision 16).
    * ``d_copy_votes``: votes cast on a reused copy that are missing under the
      origin statement; copied there, never moved.

    ``newly_reusable`` lists rows the old stored status refused that the rule
    would now allow (the gate: it must stay empty). Apply writes through
    ``refresh_bank_status`` and ``set_bank_override`` only, with one audit row
    per class that changed anything. Votes are never deleted or edited.
    """
    from backend.store import accounts as acc
    from backend.store.vote_tally import reusable, summarise
    conn = store.conn
    report: dict = {"a_consistent": [], "b_rewrite": [], "c_legacy_override": [],
                    "d_copy_votes": [], "newly_reusable": []}
    # d: copy votes missing under the origin.
    rows = conn.execute(
        "SELECT v.id, v.user_session, v.action, v.rationale, v.reason_code, "
        "v.timestamp, v.statement_id, "
        "json_extract_string(g.payload, '$.reused_from_statement_id') "
        "FROM user_validations v JOIN grounded_statements g ON g.id = v.statement_id "
        "WHERE json_extract_string(g.payload, '$.reused_from_statement_id') IS NOT NULL"
    ).fetchall()
    for vid, user, action, why, code, ts, copy_id, origin in rows:
        entry = store.get_bank_entry(origin)
        if not entry or origin == copy_id:
            continue
        have = conn.execute(
            "SELECT 1 FROM user_validations WHERE statement_id=? AND "
            "user_session=? AND timestamp=? AND action=?",
            [origin, user, ts, action]).fetchone()
        if have:
            continue
        report["d_copy_votes"].append(f"{vid} -> {origin}")
        if apply:
            store._insert_vote(str(uuid.uuid4()), entry["evaluation_id"], user,
                               origin, action, why, code, ts)
    for sid, stored, override in conn.execute(
            "SELECT statement_id, validation_status, admin_override "
            "FROM statement_bank").fetchall():
        votes = store.bank_votes(sid)
        counts, _ = summarise(votes, override or None, stored)
        want = counts["verdict"]
        if not votes and not override:
            if stored in ("accepted", "rejected"):
                report["c_legacy_override"].append(sid)
                if apply:
                    store.set_bank_override(sid, stored)
            continue
        if want == stored:
            report["a_consistent"].append(sid)
            continue
        report["b_rewrite"].append(f"{sid}: {stored} -> {want}")
        if reusable(want) and not reusable(stored):
            report["newly_reusable"].append(sid)
        if apply:
            store.refresh_bank_status(sid)
    if apply:
        for cls in ("b_rewrite", "c_legacy_override", "d_copy_votes"):
            if report[cls]:
                acc.record_audit(
                    conn, actor=ACTOR, action="statement.update",
                    subject_kind="statements", subject_id="vote backfill",
                    field=cls, before=None, after=str(len(report[cls])),
                    note="vote rule backfill (P2); votes are kept")
    report["counts"] = {k: len(v) for k, v in report.items()}
    return report
