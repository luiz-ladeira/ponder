"""Privacy levels, decided in one place (NP-01, NP-02, NP-05, NP-06).

Three levels for a project — ``private``, ``platform``, ``public`` — and four
for a component, which adds ``inherit`` and defaults to it.

**The owner's decision reverses the plan's rule.** The plan said a component
may be more restrictive than its project and more open only if OD-21 allowed
it. The owner's answer is that a component MAY be more open than its project,
with an explicit confirmation (NP-05). So the rule enforced here is not "never
wider than the parent" but "wider than the parent only when somebody said so,
in a field that records who and when". The confirmation is a column, not a
dialog: a dialog is a thing that happened once in a browser, and the question a
year later is who opened this.

**``public`` is a tool administrator's to set (NP-06).** Not the project's
owner. Publishing is irreversible in the way that matters — once a URL has
served a record without a session, the record has been served — and it is the
installation, not one project, that carries the consequence.

**One decision function.** ``may_read`` is called by the policy middleware and
by nothing else. A second copy in a handler is how the interface and the server
come to disagree about who may read something, and the disagreement is only
ever discovered from the wrong side.
"""
from __future__ import annotations

import json
import logging
import os
import re

log = logging.getLogger(__name__)


def sharing_enabled() -> bool:
    """Whether ``platform`` and ``public`` levels do anything (QL-1).

    Decision of 2026-12-16: sharing beyond a project is switched off. Nothing is
    readable by a non-member of the project, whatever a row stores. The concept
    is kept as a future option behind this one switch: set
    ``PONDER_ENABLE_SHARING=1`` to bring it back. Rows already marked platform
    or public stay stored and behave as private while the switch is off.
    """
    return os.environ.get("PONDER_ENABLE_SHARING", "").strip().lower() in (
        "1", "true", "yes", "on")

PRIVATE = "private"
PLATFORM = "platform"
PUBLIC = "public"
INHERIT = "inherit"

PROJECT_LEVELS = (PRIVATE, PLATFORM, PUBLIC)
COMPONENT_LEVELS = (INHERIT, PRIVATE, PLATFORM, PUBLIC)

#: Weakest to strongest protection, so "more open than" is a comparison and
#: not a table of special cases.
_OPENNESS = {PRIVATE: 0, PLATFORM: 1, PUBLIC: 2}

LEVEL_LABEL = {
    PRIVATE: "Private — members of this project only",
    PLATFORM: "Platform — every approved user may read; only members may write",
    PUBLIC: "Public — readable without signing in",
    INHERIT: "Inherit — whatever the project is set to",
}

#: Capabilities that a non-member may hold through visibility alone. Reading
#: and exporting, never writing: ``platform`` means every approved user may
#: READ, and a level that silently granted authoring would turn a privacy
#: control into a permissions control.
READ_CAPABILITIES = frozenset({"read", "export"})


def project_visibility(conn, project_id: str) -> str:
    """A project's level. NULL means private, which is the old behaviour.

    Reading the absent value as ``private`` rather than backfilling it means no
    existing project changes meaning on the day this ships.
    """
    if not project_id or not sharing_enabled():
        return PRIVATE
    try:
        row = conn.execute("SELECT visibility FROM projects WHERE id=?",
                           [project_id]).fetchone()
    except Exception:           # noqa: BLE001 — a missing column is private
        return PRIVATE
    return (row[0] if row and row[0] in PROJECT_LEVELS else PRIVATE)


def component_visibility(conn, table: str, item_id: str) -> str:
    if not item_id:
        return INHERIT
    if not sharing_enabled():
        return PRIVATE
    try:
        row = conn.execute(f"SELECT visibility FROM {table} WHERE id=?",
                           [item_id]).fetchone()
    except Exception:           # noqa: BLE001
        return INHERIT
    return (row[0] if row and row[0] in COMPONENT_LEVELS else INHERIT)


def effective(conn, *, project_ids: list[str], table: str | None = None,
              item_id: str | None = None) -> str:
    """The level in force for one thing, across every project holding it.

    The MOST OPEN of the projects wins, which is the rule NP-02 asks to be
    documented and tested: a component sitting in several projects is readable
    by members of any of them, so a privacy level that took the most restrictive
    parent would promise a confidentiality the membership rule already does not
    give. Its own setting wins over all of them when it is not ``inherit``.
    """
    own = component_visibility(conn, table, item_id) if table and item_id \
        else INHERIT
    if own != INHERIT:
        return own
    levels = [project_visibility(conn, pid) for pid in (project_ids or [])]
    if not levels:
        return PRIVATE
    return max(levels, key=lambda lvl: _OPENNESS[lvl])


def is_more_open(component_level: str, project_level: str) -> bool:
    if component_level == INHERIT:
        return False
    return _OPENNESS[component_level] > _OPENNESS[project_level]


def may_read(level: str, caller) -> bool:
    """Whether visibility ALONE admits this caller to a read.

    Membership is decided elsewhere and comes first; this answers the second
    question only, which is whether a non-member gets in anyway.
    """
    if not sharing_enabled():
        return False
    if level == PUBLIC:
        return True
    if level == PLATFORM:
        return caller is not None and getattr(caller, "is_approved", False)
    return False


def check_change(conn, *, caller, project_ids: list[str], new_level: str,
                 confirmed: bool, kind: str = "component") -> None:
    """Refuse a visibility change that is not this caller's to make.

    Raises ``ValueError`` with the sentence the API hands to whoever is making
    the change, so the reason is the same in the log, the response and the
    screen.
    """
    levels = COMPONENT_LEVELS if kind == "component" else PROJECT_LEVELS
    if new_level not in levels:
        raise ValueError(f"visibility must be one of {', '.join(levels)}")
    if new_level not in (PRIVATE, INHERIT) and not sharing_enabled():
        raise ValueError("Sharing outside the project is switched off. "
                         "Everything stays private to its project members.")
    if new_level == PUBLIC and not getattr(caller, "is_admin", False):
        # NP-06.
        raise ValueError(
            "Only a tool administrator can make something public. Publishing "
            "is irreversible in the way that matters — once it has been served "
            "without a session, it has been served — and the installation "
            "carries that, not one project.")
    if kind != "component":
        return
    parent = max([project_visibility(conn, pid) for pid in project_ids]
                 or [PRIVATE], key=lambda lvl: _OPENNESS[lvl])
    if is_more_open(new_level, parent) and not confirmed:
        # NP-05. Allowed, but not by accident.
        raise ValueError(
            f"This would make one component more open ({LEVEL_LABEL[new_level]}) "
            f"than the project it sits in ({LEVEL_LABEL[parent]}). That is "
            f"allowed, and it is recorded against your name. Send "
            f"confirm_more_open=true to proceed.")


#: The tables a component's own level lives in. A whitelist, because the name
#: goes into SQL.
COMPONENT_TABLES = ("evaluations", "aop_evaluations", "ke_evaluations",
                    "authored_entities")


def mark_private(conn, table: str, item_id: str) -> None:
    """Create-time default for a custom item: private, explicitly (not inherit)."""
    if table not in COMPONENT_TABLES:
        raise ValueError(f"not a component table: {table}")
    conn.execute(f"UPDATE {table} SET visibility=? WHERE id=?",
                 [PRIVATE, item_id])


def change_component(conn, *, table: str, subject_kind: str, item_id: str,
                     caller, project_ids: list[str], level: str,
                     confirmed: bool) -> dict:
    """Validate, write and audit one component's level (NP-02, NP-05, NP-06).

    The single implementation behind every ``PATCH .../visibility`` route.
    Raises ``ValueError`` with the sentence to hand back to the caller.
    """
    from datetime import datetime, timezone

    from backend.store import accounts as acc
    if table not in COMPONENT_TABLES:
        raise ValueError(f"not a component table: {table}")
    before = component_visibility(conn, table, item_id)
    check_change(conn, caller=caller, project_ids=project_ids,
                 new_level=level, confirmed=confirmed, kind="component")
    parent = effective(conn, project_ids=project_ids)
    widened = is_more_open(level, parent)
    conn.execute(
        f"UPDATE {table} SET visibility=?, visibility_confirmed_by=?, "
        "visibility_confirmed_at=? WHERE id=?",
        [level, caller.user_id if widened else None,
         datetime.now(timezone.utc) if widened else None, item_id])
    acc.record_audit(conn, actor=caller, action="visibility.change",
                     subject_kind=subject_kind, subject_id=item_id,
                     field="visibility", before=before, after=level,
                     note=("set more open than the project, confirmed"
                           if widened else None))
    return {"ok": True, "visibility": level, "project_level": parent,
            "more_open_than_project": widened, "label": LEVEL_LABEL[level]}


# ── the public demo: what a reader without membership may be shown ───────────
#
# A public project is a read-only demo. Whoever reads it is not a member, so
# nothing that names a person may travel with it. Two layers, because the way
# an identity leaks is a field somebody forgot: field names that carry a person
# are dropped, and every value that equals a known user's name, e-mail, ORCID
# iD or id is replaced wherever it appears, whatever the field is called.

_PERSON_KEY = re.compile(
    r"(email|orcid|user|reviewer|validator|owner|member|session|author_id|"
    r"creator|curator|annotator|contributor|owner_name|author_name|authored_by|(^|_)by$)", re.I)
REDACTED = "[removed]"


def _known_people(conn) -> list[str]:
    try:
        rows = conn.execute(
            "SELECT id, name, email, orcid, orcid_name FROM users").fetchall()
    except Exception:           # noqa: BLE001 — no users table, nothing to hide
        return []
    found = {str(v).strip() for row in rows for v in row if v}
    # Longest first, so "Jane Q. Roe" goes before "Jane".
    return sorted((v for v in found if len(v) >= 3), key=len, reverse=True)


def scrub_text(text: str, people: list[str]) -> str:
    for value in people:
        text = re.sub(re.escape(value), REDACTED, text, flags=re.I)
    return text


def anonymise(payload, conn):
    """A copy of ``payload`` with user data removed. The one public-read filter."""
    people = _known_people(conn)

    def walk(node):
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items()
                    if not _PERSON_KEY.search(str(k))}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, str):
            return scrub_text(node, people)
        return node

    return walk(payload)


def anonymise_body(body: bytes, content_type: str, conn) -> bytes | None:
    """The same filter over a response body, or None when it cannot be applied.

    JSON and text bodies are filtered; anything binary (a zip, a PDF) cannot be
    scanned and so is not served on the public path.
    """
    ctype = (content_type or "").lower()
    if "json" in ctype:
        from backend.export.source_licence import release_quotes
        data = json.loads(body)
        # Quotes are third-party text: a reader outside the project gets them cut
        # to what each paper's licence allows, as in every export.
        data = release_quotes(data, data.get("articles_metadata")
                              if isinstance(data, dict) else None)
        # Same bytes as a FastAPI JSON body, so a public read of a refusal cannot
        # be told from a private one by its formatting.
        return json.dumps(anonymise(data, conn), default=str, ensure_ascii=False,
                          separators=(",", ":")).encode()
    if ctype.startswith("text/") and "event-stream" not in ctype or "xml" in ctype:
        return scrub_text(body.decode("utf-8", "replace"),
                          _known_people(conn)).encode()
    return None
