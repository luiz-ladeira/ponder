"""
NH-07: what licence one AOP record's content is under, and the notice owed when
that licence is "All rights reserved".

``for_record`` is the single answer. Before it existed, the AOP-Wiki XML export
wrote ``All rights reserved`` into ``<wiki-license>`` for every AOP, although
the pinned snapshot marks 528 AOPs BY-SA, 41 "Open for adoption" and only 30
"All rights reserved". Ponder had read the real value into
``source_ref.wiki_status.wiki_license`` and then discarded it, so most exports
claimed a restriction the AOP-Wiki does not impose on the AOP.

The other half is owed to the 30 that ARE reserved. Reusing a reserved AOP
needs its owner's permission, so the notice names the AOP's own
point-of-contact and its AOP-Wiki page, where permission can be asked. It never
names Ponder's address (Ponder does not own the content) and never invents a
contact: when the snapshot recorded none, the notice says so.
"""

from __future__ import annotations

from dataclasses import dataclass

from backend.export.attribution import PONDER_RESERVED
from backend.sources.aopwiki import links

#: The three values the AOP-Wiki XSD allows in ``<wiki-license>``.
ALL_RIGHTS_RESERVED = "All rights reserved"
BY_SA = "BY-SA"
OPEN_FOR_ADOPTION = "Open for adoption"

#: Key under which the snapshot reader stores the AOP's ``<point-of-contact>``
#: in ``AopStructure.status`` (and so in ``AopEvaluationRecord.status``).
POC_STATUS_KEY = "wiki_point_of_contact"

# The source's host is deliberately NOT written in this module.
# ``backend.sources.aopwiki.links`` is the one place that knows it; see
# tests/unit/test_source_isolation.py, which exists because the host was once a
# literal in nine modules and which fails on any new mention of it, prose
# included. An attention block naming an AOP's own page has to build that page's
# address, so it asks ``links.aop_url`` rather than formatting one here.


@dataclass(frozen=True)
class RecordLicence:
    """The licence of one record's content, as ingested.

    ``value`` is the AOP-Wiki's own string, or ``""`` when none was recorded.
    ``user_authored`` marks an AOP built in Ponder, which has no AOP-Wiki
    licence at all and is Ponder's own pre-release, all-rights-reserved work.
    """

    value: str
    user_authored: bool = False
    contact: str = ""
    author: str = ""
    url: str = ""

    @property
    def recorded(self) -> bool:
        return bool(self.value) or self.user_authored

    @property
    def all_rights_reserved(self) -> bool:
        """True only where reservation is the recorded fact, not a guess."""
        return self.user_authored or self.value == ALL_RIGHTS_RESERVED

    @property
    def needs_notice(self) -> bool:
        """Reserved, or unrecorded (which must be treated as reserved)."""
        return self.all_rights_reserved or not self.recorded

    @property
    def xml_value(self) -> str:
        """The value for the schema-required ``<wiki-license>`` element.

        The XSD admits only three strings and no empty one. When nothing was
        recorded the most restrictive is used, because the alternative is to
        grant a licence nobody granted; the attention block says it is a
        fallback and not a reading.
        """
        if self.user_authored or not self.value:
            return ALL_RIGHTS_RESERVED
        return self.value


def for_record(record) -> RecordLicence:
    """The licence of ``record``, read from what was ingested, never assumed."""
    from backend.models.aop import AuthoredOrigin

    status = getattr(record, "status", None) or {}
    if getattr(record, "origin", None) is AuthoredOrigin.USER:
        return RecordLicence(
            value=PONDER_RESERVED, user_authored=True,
            author=getattr(record, "authored_by", "") or "")
    ref = getattr(record, "source_ref", None)
    wiki = getattr(ref, "wiki_status", None)
    value = (getattr(wiki, "wiki_license", "") or status.get("wiki_license") or "").strip()
    aop_id = str(getattr(record, "aop_id", "") or "")
    return RecordLicence(
        value=value,
        contact=(status.get(POC_STATUS_KEY) or "").strip(),
        url=links.aop_url(aop_id))


def attention_text(record) -> str:
    """The notice for a reserved or unrecorded licence; ``""`` when none is owed."""
    lic = for_record(record)
    if not lic.needs_notice:
        return ""
    if lic.user_authored:
        who = lic.author or "an unidentified user"
        return (f"ATTENTION: all rights reserved. This AOP was authored in Ponder by "
                f"{who} and is not licensed for reuse. No contact address was recorded "
                f"for the author; ask the author named here for permission.")
    contact = (f"The AOP's own point-of-contact is: {lic.contact}."
               if lic.contact else
               "No point-of-contact was recorded for this AOP in the AOP-Wiki snapshot.")
    where = f" Its AOP-Wiki page is {lic.url}." if lic.url else ""
    if lic.recorded:
        head = ("ATTENTION: all rights reserved. The AOP-Wiki marks this AOP "
                "\"All rights reserved\"; reusing it needs its authors' permission.")
    else:
        head = ("ATTENTION: no licence was recorded for this AOP in the AOP-Wiki "
                "snapshot, so it must be treated as all rights reserved. The "
                "wiki-license element in the XML is a schema-required fallback, "
                "not a value read from the AOP-Wiki.")
    return f"{head} {contact}{where} Ask the authors there; Ponder cannot grant permission."
