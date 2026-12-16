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
"""
from __future__ import annotations

import json
import logging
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


def _in(evaluation_ids) -> str:
    if not evaluation_ids:
        return ""
    return " AND evaluation_id IN (" + ",".join("?" * len(evaluation_ids)) + ")"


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
