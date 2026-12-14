"""
Every AOP-Wiki URL Ponder builds, in one module (NA-19).

Before this, ``aopwiki.org`` was written as a literal in nine modules: the API
handlers built relationship links inline (``app.py:513,555,2144``), the page
order module built event and AOP links, the settings manager held five download
URLs and two release templates, and the export page carried the wiki's own
navigation. A second source could not be added without finding all of them, and
a URL that changed had to be changed in nine places.

A URL is a property of the SOURCE, not of the caller. Everything here is a pure
function of an identifier, so nothing in this module performs I/O and nothing
imports it for a side effect.
"""

from __future__ import annotations

#: The site itself. Every other constant is built from it.
BASE = "https://aopwiki.org"

#: Where an operator is sent when an automatic download fails.
DOWNLOADS_PAGE = f"{BASE}/downloads"

#: The XML export, tried in order. The first is the current nightly; the rest
#: are paths earlier releases used and are kept because an instance pinned to an
#: older snapshot still resolves them.
DOWNLOAD_URLS: tuple[str, ...] = (
    f"{BASE}/downloads/aop-wiki-xml.gz",     # current nightly export
    f"{BASE}/aop-wiki-xml.gz",
    f"{BASE}/aop-wiki-xml.zip",
    f"{BASE}/downloads/aop-wiki-xml.zip",
    f"{BASE}/aops.xml",
)

NIGHTLY_URL = f"{BASE}/downloads/aop-wiki-xml.gz"
QUARTERLY_TEMPLATE = f"{BASE}/downloads/aop-wiki-xml-{{d}}.gz"

#: The wiki's own navigation, reproduced on the AOP-Wiki-styled export page so
#: that a reader who opens it offline can still reach the live entries.
NAV_LINKS: tuple[tuple[str, str], ...] = (
    (f"{BASE}/aops", "AOPs"),
    (f"{BASE}/events", "Key Events"),
    (f"{BASE}/relationships", "KE Relationships"),
    (f"{BASE}/stressors", "Prototypical Stressors"),
    (f"{BASE}/sub_events", "Event Components"),
    (f"{BASE}/handbooks/6", "Developers' Handbook"),
)

#: Namespace for the GUIDs the XSD export mints, seeded on the wiki's own URL so
#: that the same entity yields the same GUID in every Ponder instance.
GUID_NAMESPACE_URL = f"{BASE}/"


def aop_url(aop_id: str | int | None) -> str:
    """``https://aopwiki.org/aops/<id>``. Empty string for a missing id."""
    text = str(aop_id or "").strip()
    return f"{BASE}/aops/{text}" if text else ""


def event_url(aop_wiki_id: str | int | None, fallback_id: str = "") -> str:
    """``https://aopwiki.org/events/<id>``, falling back to ``fallback_id``.

    An authored key event has no wiki number and therefore no wiki page, so the
    caller gets an empty string instead of a link to ``/events/`` that 404s.
    """
    text = str(aop_wiki_id or "").strip() or str(fallback_id or "").strip()
    return f"{BASE}/events/{text}" if text else ""


def relationship_url(ker_id: str | int | None) -> str:
    """``https://aopwiki.org/relationships/<id>``. Empty string for a missing id."""
    text = str(ker_id or "").strip()
    return f"{BASE}/relationships/{text}" if text else ""


def relationship_json_url(ker_id: str | int | None) -> str:
    """The per-entity JSON feed for one relationship."""
    text = str(ker_id or "").strip()
    return f"{BASE}/relationships/{text}.json" if text else ""


def event_json_url(ke_id: str | int | None) -> str:
    """The per-entity JSON feed for one key event."""
    text = str(ke_id or "").strip()
    return f"{BASE}/events/{text}.json" if text else ""


def aop_json_url(aop_id: str | int | None) -> str:
    """The per-entity JSON feed for one AOP."""
    text = str(aop_id or "").strip()
    return f"{BASE}/aops/{text}.json" if text else ""


def quarterly_url(release_date: str) -> str:
    """The XML export of one quarterly release, by its ``YYYY-MM-DD`` date."""
    return QUARTERLY_TEMPLATE.format(d=release_date)
