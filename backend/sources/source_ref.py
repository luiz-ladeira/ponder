"""
Where one piece of content came from, carried on the record itself (NA-20).

Every derived record — a relationship, an AOP, a key event, anything a user
authored here — carries a :class:`SourceRef`: the source it was read from, the
release of that source, its sha256, when it was retrieved, and the Ponder
version that read it. Five facts, on the record, because a page footer saying
"snapshot 2026-10-01" cannot answer the question a reader actually asks, which
is where *this field* came from.

Two status systems travel with it and are never merged (plan §3.3):

* :class:`WikiStatus` is quoted as ingested and labelled with the snapshot it
  was ingested from. Ponder does not compute it, correct it or update it.
* :class:`PonderStatus` is local quality control: machine-drafted, human-edited,
  or checked in Ponder by a named person. It is never review, endorsement,
  validation or approval in the AOP-KB sense (plan §3.4, NH-22).

Merging them would produce exactly the claim the compliance layer forbids: a
Ponder sign-off rendered where a reader expects an OECD status.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, model_validator

from backend.version import APP_VERSION

#: Rendered wherever a record predates the checksum being recorded. A legacy
#: record is not wrong, it is unverifiable, and those read differently.
LEGACY_CHECKSUM_NOTE = "snapshot checksum not recorded"

#: Rendered for a field no person has signed off in Ponder (NA-23).
UNSIGNED_FIELD_NOTE = "AI-drafted, not expert reviewed"


class SourceKind(str, Enum):
    """What produced the content, not how good it is."""
    AOPWIKI_SNAPSHOT = "aop-wiki-snapshot"      # pinned local XML export
    AOPWIKI_NATIVE = "aop-wiki-native-json"     # content-negotiated JSON feed
    PONDER_AUTHORED = "ponder-authored"         # authored in Ponder
    PONDER_FORK = "ponder-fork"                 # forked from a wiki entity
    LITERATURE = "literature"                   # Europe PMC full text
    STUB = "stub"                               # placeholder; never exportable

    @property
    def is_wiki_derived(self) -> bool:
        return self in (SourceKind.AOPWIKI_SNAPSHOT, SourceKind.AOPWIKI_NATIVE)


#: How a source is named to a reader. The snapshot and the live feed are both
#: AOP-Wiki, and a reader needs to know which one answered.
SOURCE_DISPLAY: dict[SourceKind, str] = {
    SourceKind.AOPWIKI_SNAPSHOT: "AOP-Wiki XML snapshot",
    SourceKind.AOPWIKI_NATIVE: "AOP-Wiki live JSON feed",
    SourceKind.PONDER_AUTHORED: "authored in Ponder",
    SourceKind.PONDER_FORK: "forked in Ponder from AOP-Wiki",
    SourceKind.LITERATURE: "open-access literature",
    SourceKind.STUB: "placeholder, no structure resolved",
}


class StubNotExportable(RuntimeError):
    """A record built on placeholder structure was offered for export.

    Refused rather than exported with a caveat: the export is a proposal for
    human submission to AOP-Wiki, and a proposal whose structure was never
    resolved proposes nothing.
    """


class WikiStatus(BaseModel):
    """AOP-Wiki's own status tags, quoted as ingested.

    Field names mirror the XML. Ponder never writes these values; it quotes
    them with the snapshot they were quoted from, so a reader can check them.
    """
    oecd_status: str = ""
    saaop_status: str = ""
    wiki_development_status: str = ""
    wiki_license: str = ""

    @classmethod
    def from_status_map(cls, status: dict[str, str] | None) -> "WikiStatus":
        s = status or {}
        return cls(
            oecd_status=str(s.get("oecd_status") or s.get("oecd-status") or ""),
            saaop_status=str(s.get("saaop_status") or s.get("saaop-status") or ""),
            wiki_development_status=str(
                s.get("wiki_development_status") or s.get("wiki-status") or ""),
            wiki_license=str(s.get("wiki_license") or s.get("wiki-license") or ""),
        )

    def is_empty(self) -> bool:
        return not any((self.oecd_status, self.saaop_status,
                        self.wiki_development_status, self.wiki_license))

    def label(self, release: str = "") -> str:
        """``wiki status: … per AOP-Wiki snapshot X``, or that none was given."""
        parts = [v for v in (self.oecd_status, self.saaop_status,
                             self.wiki_development_status) if v]
        body = "; ".join(parts) if parts else "no status recorded in the source"
        where = f" per AOP-Wiki snapshot {release}" if release else " per AOP-Wiki snapshot"
        return f"wiki status: {body}{where}"


class PonderStatus(BaseModel):
    """Local quality control on one field (NA-23).

    ``drafted_by`` says who produced the text; ``draft_hash`` pins which text
    was signed off. Editing after a sign-off changes the hash, which drops the
    sign-off: a signature that survived the text it signed would be a signature
    on something nobody read.
    """
    drafted_by: str = "llm"           # "llm" | "user" | "ingested"
    draft_hash: str = ""
    approved_in_ponder_by: str = ""
    approved_in_ponder_at: datetime | None = None

    @staticmethod
    def hash_of(text: str | None) -> str:
        return hashlib.sha256(str(text or "").encode("utf-8", "replace")).hexdigest()[:16]

    @classmethod
    def drafted(cls, text: str | None, *, by: str = "llm") -> "PonderStatus":
        return cls(drafted_by=by, draft_hash=cls.hash_of(text))

    def is_signed(self) -> bool:
        return bool(self.approved_in_ponder_by and self.approved_in_ponder_at)

    def sign_off(self, user: str, text: str | None) -> "PonderStatus":
        """Record that *user* checked this exact text, in Ponder."""
        self.draft_hash = self.hash_of(text)
        self.approved_in_ponder_by = user
        self.approved_in_ponder_at = datetime.now(UTC)
        return self

    def after_edit(self, text: str | None, *, by: str = "user") -> "PonderStatus":
        """Re-stamp for edited text. A sign-off does not survive the edit."""
        if self.hash_of(text) == self.draft_hash:
            return self
        self.draft_hash = self.hash_of(text)
        self.drafted_by = by
        self.approved_in_ponder_by = ""
        self.approved_in_ponder_at = None
        return self

    def label(self) -> str:
        """What a reader is told. Never 'reviewed', 'approved' or 'validated'
        without 'in Ponder' beside it (plan §3.4)."""
        if self.is_signed():
            when = self.approved_in_ponder_at.date().isoformat() if self.approved_in_ponder_at else ""
            stamp = f" on {when}" if when else ""
            return f"Ponder status: checked in Ponder by {self.approved_in_ponder_by}{stamp}"
        if self.drafted_by == "ingested":
            return "Ponder status: ingested unchanged, not edited in Ponder"
        if self.drafted_by == "user":
            return f"Ponder status: human-edited in Ponder; {UNSIGNED_FIELD_NOTE}"
        return f"Ponder status: machine-drafted; {UNSIGNED_FIELD_NOTE}"


class SourceRef(BaseModel):
    """The provenance block carried by every derived record."""
    source: SourceKind = SourceKind.AOPWIKI_SNAPSHOT
    #: The citable quarterly release date, e.g. ``2026-10-01``. Empty when the
    #: file's provenance was never recorded (a hand-placed snapshot).
    release_date: str = ""
    #: Full sha256 of the source file. Empty on a legacy record.
    sha256: str = ""
    #: When the source file was retrieved, not when this record was built.
    retrieved_at: datetime | None = None
    #: The Ponder version that read the source.
    platform_version: str = APP_VERSION
    source_url: str = ""
    #: For a fork (NH-11): the AOP-Wiki identifier this was derived from.
    derived_from: str = ""
    #: How that entity is named in the note, e.g. ``Event 386``. Kept beside
    #: the id because "Event 386" and "Relationship 386" are different things.
    derived_from_label: str = ""
    #: The URN of the Ponder-minted entity, when this record is one (NF-12).
    ponder_urn: str = ""
    wiki_status: WikiStatus = Field(default_factory=WikiStatus)
    ponder_status: PonderStatus = Field(default_factory=PonderStatus)
    #: The opaque content id (``sha256[:12]``) a pre-NA-20 row quoted, when one
    #: did. Kept for continuity of display; never presented as a checksum.
    legacy_content_id: str = ""

    @model_validator(mode="after")
    def _ingested_text_is_not_drafted(self) -> "SourceRef":
        """Content read from AOP-Wiki is ingested, never machine-drafted.

        The default ``PonderStatus`` says "machine-drafted" because most
        Ponder-held text is. Over a wiki-derived block that would be a false
        claim about who wrote it, so an untouched default is corrected here
        rather than at every construction site.
        """
        if self.source.is_wiki_derived and self.ponder_status == PonderStatus():
            self.ponder_status = PonderStatus(drafted_by="ingested")
        return self

    # ── constructors ─────────────────────────────────────────────────────────

    @classmethod
    def from_snapshot(cls, snapshot: Any, **kw: Any) -> "SourceRef":
        """Read the five fields off a loaded :class:`AopWikiSnapshot`."""
        meta = getattr(snapshot, "release_meta", None) or {}
        retrieved = meta.get("downloaded_at")
        if isinstance(retrieved, str):
            try:
                retrieved = datetime.fromisoformat(retrieved)
            except ValueError:
                retrieved = None
        return cls(
            source=SourceKind.AOPWIKI_SNAPSHOT,
            release_date=str(meta.get("release") or ""),
            sha256=str(getattr(snapshot, "sha256", "") or ""),
            retrieved_at=retrieved,
            source_url=str(meta.get("url") or ""),
            **kw,
        )

    @classmethod
    def legacy(cls, snapshot_version: str = "", **kw: Any) -> "SourceRef":
        """A record stored before provenance was captured.

        The content id (``sha256[:12]``) may survive on an old row, but the full
        digest, the release and the retrieval time do not, and a 12-character
        prefix is not a checksum. The ref is therefore built empty and renders
        through :data:`LEGACY_CHECKSUM_NOTE`, so it reads as unverifiable
        instead of reading as verified. ``snapshot_version`` is accepted and
        kept only as the content id a legacy row quoted.
        """
        kw.setdefault("ponder_status", PonderStatus(drafted_by="ingested"))
        ref = cls(source=SourceKind.AOPWIKI_SNAPSHOT, sha256="", release_date="",
                  retrieved_at=None, **kw)
        ref.legacy_content_id = str(snapshot_version or "")
        return ref

    @classmethod
    def stub(cls, reason: str = "", **kw: Any) -> "SourceRef":
        return cls(source=SourceKind.STUB, source_url=reason, **kw)

    @classmethod
    def authored(cls, *, by: str = "", urn: str = "", **kw: Any) -> "SourceRef":
        return cls(source=SourceKind.PONDER_AUTHORED, ponder_urn=urn,
                   ponder_status=PonderStatus(drafted_by="user" if by else "llm"),
                   **kw)

    def fork(self, *, wiki_id: str, urn: str, by: str = "") -> "SourceRef":
        """A fork of a wiki entity (NH-11): the wiki provenance is KEPT, and the
        source becomes a Ponder fork pointing back at it."""
        return SourceRef(
            source=SourceKind.PONDER_FORK,
            release_date=self.release_date, sha256=self.sha256,
            retrieved_at=self.retrieved_at, platform_version=APP_VERSION,
            source_url=self.source_url, derived_from=str(wiki_id),
            ponder_urn=urn,
            derived_from_label=self.derived_from_label,
            wiki_status=self.wiki_status.model_copy(deep=True),
            ponder_status=PonderStatus(drafted_by="user" if by else "llm"),
        )

    # ── reading ──────────────────────────────────────────────────────────────

    @property
    def is_stub(self) -> bool:
        return self.source is SourceKind.STUB

    @property
    def is_legacy(self) -> bool:
        """No checksum was recorded for the source this record was built from."""
        return not self.sha256 and not self.is_stub and self.source.is_wiki_derived

    def checksum_prefix(self) -> str:
        return self.sha256[:12] if self.sha256 else ""

    def checksum_display(self) -> str:
        return f"sha256 {self.checksum_prefix()}" if self.sha256 else LEGACY_CHECKSUM_NOTE

    def release_display(self) -> str:
        if self.release_date == "nightly":
            return "rolling nightly export (not a pinned quarterly release)"
        if self.release_date:
            return f"{self.release_date} quarterly release"
        if self.source.is_wiki_derived:
            return "release date not recorded"
        return ""

    def retrieved_display(self) -> str:
        if self.retrieved_at is None:
            return "retrieval time not recorded"
        return f"retrieved {self.retrieved_at.date().isoformat()}"

    def exportable(self) -> bool:
        return not self.is_stub

    def assert_exportable(self, what: str = "this record") -> None:
        if self.is_stub:
            raise StubNotExportable(
                f"{what} rests on placeholder AOP-Wiki structure "
                "(no snapshot resolved it), so it cannot be exported. Load an "
                "AOP-Wiki snapshot in Settings and re-resolve the structure."
            )

    def vendor_note(self, entity_label: str = "") -> str:
        """The note a forked entity carries into the export (NH-11)."""
        if self.source is not SourceKind.PONDER_FORK:
            return ""
        where = self.release_date or self.checksum_prefix() or "snapshot not recorded"
        label = entity_label or self.derived_from_label or f"Event {self.derived_from}"
        return f"proposed revision of {label} (snapshot {where})"


def source_ref_of(obj: Any) -> SourceRef | None:
    """The ref carried by a record, or ``None`` for one that carries none.

    A :class:`SourceRef` passed straight in is returned as itself, so callers
    can hand over either the record or the block without branching.
    """
    if isinstance(obj, SourceRef):
        return obj
    ref = getattr(obj, "source_ref", None)
    if isinstance(ref, SourceRef):
        return ref
    structure = getattr(obj, "structure", None)
    if structure is not None:
        ref = getattr(structure, "source_ref", None)
        if isinstance(ref, SourceRef):
            return ref
    return None


__all__ = [
    "LEGACY_CHECKSUM_NOTE", "PonderStatus", "SOURCE_DISPLAY", "SourceKind",
    "SourceRef", "StubNotExportable", "UNSIGNED_FIELD_NOTE", "WikiStatus",
    "source_ref_of",
]
