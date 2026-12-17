"""The release export: a filtered deposit of assessments and statements
(database separation, rollout step 5).

What goes out: assessments (key-event-relationship and AOP) whose effective
visibility is PUBLIC, and the statements of those assessments with an
anonymous validation tally. Key-event assessments are left out because they
carry no visibility setting to filter on. What never goes out: any user id (the
authorship and override fields are replaced by the role label "reviewer"), any
name, e-mail or ORCID, voters, validation rationales, and the full-text cache.

Fail closed: the consistency check must pass first, a scan of every free-text
value must find no e-mail, ORCID or known user name, and no user id may appear
anywhere in the output. Nothing is written until all of that has passed; the
manifest is written last.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from backend.export.source_licence import release_quotes

#: The licence is the owner's to choose; until then the deposit asserts none.
LICENCE = "NOASSERTION"

SCHEMA_VERSION = 1
ROLE_LABEL = "reviewer"

_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
_ORCID = re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dXx]\b")
#: Fields a person types (or that echo one): the only places a user's NAME is
#: scanned for, so a paper author's name inside a quotation cannot fail the
#: export. E-mails and ORCID iDs are scanned everywhere.
_USER_TEXT_KEYS = {"rationale", "note", "accepted_as_complete_note",
                   "change_note", "references", "reference", "description",
                   "title", "text", "comment", "progress_log"}


class ReleaseBlocked(RuntimeError):
    """The scan found personal data. Names the place, never the value."""

    def __init__(self, where: str, what: str):
        self.where, self.what = where, what
        super().__init__(f"release blocked: {what} found in {where}")


def _scrub(node):
    """Replace every authorship / reviewer field with the role label."""
    if isinstance(node, dict):
        return {k: (ROLE_LABEL if (k.endswith("_by") or k == "user_session")
                    and v else _scrub(v)) for k, v in node.items()}
    if isinstance(node, list):
        return [_scrub(v) for v in node]
    return node


def _walk(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")
    elif isinstance(node, str):
        yield path, node


def _scan(label: str, record, names: list[re.Pattern]) -> None:
    for path, text in _walk(record):
        if _EMAIL.search(text):
            raise ReleaseBlocked(f"{label} field {path}", "an e-mail address")
        if _ORCID.search(text):
            raise ReleaseBlocked(f"{label} field {path}", "an ORCID iD")
        key = re.sub(r"\[\d+\]", "", path.split(".")[-1])
        if key in _USER_TEXT_KEYS:
            for pat in names:
                if pat.search(text):
                    raise ReleaseBlocked(f"{label} field {path}", "a user's name")


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=5,
                             cwd=Path(__file__).resolve().parent)
        return out.stdout.strip() or None if out.returncode == 0 else None
    except Exception:           # noqa: BLE001 - optional
        return None


def build_release(store, dest_dir: str) -> dict:
    """Write the deposit into ``dest_dir`` (created, mode 0700) and return the
    manifest. Raises ``ReconcileFailed`` or ``ReleaseBlocked`` before writing."""
    from backend.api import visibility as vis
    from backend.store import entities_db as ents
    from backend.store import reconcile
    from backend.store.db import schema_version
    from backend.store.vote_tally import summarise

    reconcile.assert_consistent(store)
    conn = store.conn

    users = conn.execute("SELECT id, name, deleted_at IS NOT NULL FROM users").fetchall()
    user_ids = {u[0] for u in users}
    names = [re.compile(r"(?<!\w)" + re.escape(u[1].strip()) + r"(?!\w)",
                        re.IGNORECASE)
             for u in users
             if not u[2] and u[1] and len(u[1].strip()) >= 4]

    assessments: list[dict] = []
    statements: list[dict] = []
    snapshots: set[str] = set()
    fingerprints = {"models": set(), "prompt_bundle_sha": set(),
                    "code_version": set()}

    def public(table: str, kind: str, item_id: str) -> bool:
        pids = (store.projects_of_evaluation(item_id) if table == "evaluations"
                else ents.projects_of_item(conn, kind, item_id))
        return vis.effective(conn, project_ids=pids, table=table,
                             item_id=item_id) == vis.PUBLIC

    exported_ker: list[str] = []
    for table, kind in (("evaluations", "ker_eval"), ("aop_evaluations", "aop_eval")):
        for eid, snap, payload in conn.execute(
                f"SELECT id, snapshot_ver, CAST(payload AS VARCHAR) FROM {table} "
                "ORDER BY id").fetchall():
            if not public(table, kind, eid):
                continue
            data = json.loads(payload)
            if table == "evaluations":
                # The embedded statements are the loader's, not the stored copy.
                stmts = store.get_statements(eid)
                if stmts:
                    data["statements"] = [json.loads(x.model_dump_json()) for x in stmts]
            rec = _scrub(data)
            rec = release_quotes(rec, rec.get("articles_metadata"))
            assessments.append({"kind": kind, "id": eid, "record": rec})
            if snap:
                snapshots.add(str(snap))
            fp = rec.get("run_fingerprint") or {}
            for m in (fp.get("models") or {}).values():
                fingerprints["models"].add(m)
            for k in ("prompt_bundle_sha", "code_version"):
                if fp.get(k):
                    fingerprints[k].add(fp[k])
            if table == "evaluations":
                exported_ker.append(eid)

    for eid in exported_ker:
        # Through the loader (the statement model), the same use view every
        # other reader gets, never a stored copy.
        for stmt in sorted(store.get_statements(eid), key=lambda s: s.id):
            sid = stmt.id
            votes = conn.execute(
                "SELECT action, user_session, CAST(timestamp AS VARCHAR), "
                "rationale FROM user_validations WHERE statement_id=? "
                "ORDER BY timestamp", [sid]).fetchall()
            counts, _ = summarise(votes)      # counts only: no voters, no text
            statements.append({"id": sid, "evaluation_id": eid,
                               "statement": release_quotes(_scrub(json.loads(stmt.model_dump_json()))),
                               "validation": counts})

    files = {"assessments.jsonl": assessments, "statements.jsonl": statements}
    texts = {}
    for name, records in files.items():
        for r in records:
            _scan(f"{name} record {r['id']}", r, names)
        texts[name] = "".join(json.dumps(r, sort_keys=True, ensure_ascii=False)
                              + "\n" for r in records)
        for uid in user_ids:
            if uid in texts[name]:
                raise ReleaseBlocked(name, "a user id")

    out = Path(dest_dir)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(out, 0o700)
    entries = []
    for name, text in texts.items():
        data = text.encode("utf-8")
        fd = os.open(out / name, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        entries.append({"name": name, "schema_version": SCHEMA_VERSION,
                        "records": len(files[name]),
                        "sha256": hashlib.sha256(data).hexdigest()})
    try:
        store_schema = schema_version(conn)
    except Exception:           # noqa: BLE001 - informational only
        store_schema = None
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "files": entries,
        "aopwiki_snapshot_versions": sorted(snapshots),
        "git_commit": _git_commit(),
        "models": sorted(fingerprints["models"]),
        "prompt_bundle_sha": sorted(fingerprints["prompt_bundle_sha"]),
        "code_version": sorted(fingerprints["code_version"]),
        "store_schema_version": store_schema,
        "licence": LICENCE,
    }
    fd = os.open(out / "manifest.json", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True)
    return manifest
