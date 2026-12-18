"""
The ``sop`` reference of a method: where its written protocol is.

A person types one line and this module says what it is. Only the DOI and RRID forms have their
syntax checked; anything else is kept as typed. Nothing is fetched or resolved.

    10.17504/protocols.io.<suffix>   a protocols.io DOI (a ``/v<n>`` version may follow)
    DB-ALM 115                       a DB-ALM protocol number; kept as a label, with the PID of
                                     the JRC dataset, because the protocol files are not
                                     promised a stable address
    https://...                      a plain link
    RRID:AB_123456                   a research resource id, kept with its prefix
    anything else                    kept as typed

The register's natural key is the DOI, then the link, then the title, so each form below is one
source row however many methods cite it.
"""

from __future__ import annotations

import re

from backend.catalogue import methods as m
from backend.catalogue.sources import register_source

#: The JRC dataset that holds the DB-ALM protocols (verified 2026-12-18).
DB_ALM_DATASET_PID = "http://data.europa.eu/89h/b7597ada-148d-4560-9079-ab0a5539cad3"

_PROTOCOLS_IO = re.compile(r"^10\.17504/protocols\.io\.[A-Za-z0-9]+(/v\d+)?$")
_DOI_PREFIX = re.compile(r"^(https?://(dx\.)?doi\.org/|doi:)", re.I)
_RRID = re.compile(r"^RRID:[A-Za-z][A-Za-z0-9]*[_:][A-Za-z0-9_:\-]+$")
_DB_ALM = re.compile(r"^DB-?ALM\s*(protocol\s*)?(n°|no\.?|#)?\s*(\d+)$", re.I)
_URL = re.compile(r"^https?://\S+$", re.I)
_MAX = 500


def parse(text: str) -> dict:
    """What a typed reference is: a ``source_record`` row and the locator for the method's link."""
    text = " ".join(str(text or "").split())
    if not text:
        raise ValueError("the protocol reference is empty")
    if len(text) > _MAX:
        raise ValueError("the protocol reference is too long")
    doi = _DOI_PREFIX.sub("", text)
    if doi.startswith("10.17504/"):
        if not _PROTOCOLS_IO.match(doi):
            raise ValueError("a protocols.io DOI looks like 10.17504/protocols.io.xxxx")
        return {"row": {"kind": "web", "title": doi, "doi": doi,
                        "url": f"https://doi.org/{doi}"}, "locator": ""}
    if text.upper().startswith("RRID:"):
        if not _RRID.match(text):
            raise ValueError("an RRID looks like RRID:AB_123456 (prefix, letters, underscore or "
                             "colon, then the id)")
        return {"row": {"kind": "web", "title": text}, "locator": ""}
    db_alm = _DB_ALM.match(text)
    if db_alm:
        return {"row": {"kind": "dataset", "title": f"DB-ALM Protocol n° {db_alm.group(3)}"},
                "locator": f"JRC DB-ALM dataset {DB_ALM_DATASET_PID}"}
    if _URL.match(text):
        return {"row": {"kind": "web", "title": text, "url": text}, "locator": ""}
    return {"row": {"kind": "web", "title": text}, "locator": ""}


def set_sop(conn, method_id: str, text: str) -> dict | None:
    """Make ``text`` the method's one ``sop`` reference; empty text removes it."""
    conn.execute("DELETE FROM catalogue_method_ref WHERE method_id=? AND role='sop'", [method_id])
    if not (text or "").strip():
        return None
    parsed = parse(text)
    source = register_source(conn, parsed["row"])
    return m.add_method_ref(conn, method_id, source["id"], role="sop", locator=parsed["locator"])
