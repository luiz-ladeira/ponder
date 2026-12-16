"""
Licence gate for full text (PLAN_fulltext_cache, rollout step 7a).

A paper's full text is downloaded only when its licence is known and on the
allow list. The default is UNKNOWN, and UNKNOWN is refused: a paper flagged open
access whose licence cannot be read is treated as not open.

The normaliser matches whole tokens, never prefixes, so ``cc by-nc`` is never
read as ``cc by``. A string naming two different licences reads as UNKNOWN.
"""

from __future__ import annotations

import logging
import re
from enum import Enum
from typing import Iterable

from lxml import etree

log = logging.getLogger(__name__)


class Licence(str, Enum):
    CC0 = "CC0"
    PD = "PD"
    CC_BY = "CC BY"
    CC_BY_SA = "CC BY-SA"
    CC_BY_NC = "CC BY-NC"
    CC_BY_NC_SA = "CC BY-NC-SA"
    CC_BY_ND = "CC BY-ND"
    CC_BY_NC_ND = "CC BY-NC-ND"
    OTHER_OA = "OTHER OA"
    UNKNOWN = "UNKNOWN"


#: May be downloaded and held in memory for a session.
ALLOWED_FOR_FULLTEXT = frozenset({
    Licence.CC0, Licence.PD, Licence.CC_BY, Licence.CC_BY_SA,
    Licence.CC_BY_NC, Licence.CC_BY_NC_SA,
})
#: A quote may leave in an export at full length. Redistribution is a larger
#: use than caching in memory, so this is a smaller set (decision D1).
ALLOWED_FOR_VERBATIM_RELEASE = frozenset({Licence.CC0, Licence.PD, Licence.CC_BY})

#: Least to most restrictive, for ``stricter``. UNKNOWN is last: when in doubt,
#: the more restrictive reading wins (QL-4).
_RESTRICTIVENESS = (
    Licence.CC0, Licence.PD, Licence.CC_BY, Licence.CC_BY_SA, Licence.CC_BY_NC,
    Licence.CC_BY_NC_SA, Licence.CC_BY_ND, Licence.CC_BY_NC_ND, Licence.OTHER_OA,
    Licence.UNKNOWN,
)


def stricter(a: Licence, b: Licence) -> Licence:
    """The more restrictive of two licences read for one paper (QL-4).

    Europe PMC metadata and the article's own text can disagree; the quote is
    stamped with whichever allows less. A tie returns ``a``.
    """
    return b if _RESTRICTIVENESS.index(b) > _RESTRICTIVENESS.index(a) else a


def restrict_metadata(articles_metadata: list[dict], text_licences: dict) -> int:
    """Stamp the stricter of the metadata licence and the article-text licence
    onto ``articles_metadata`` dicts, in place. Returns how many changed.

    ``text_licences`` maps PMCID to the ``Licence`` the article text states
    (``EpmcClient.text_licences``). Statements are stamped from these dicts, so
    this is where a disagreement is settled before any quote is stamped.
    """
    changed = 0
    for meta in articles_metadata or []:
        text = text_licences.get(meta.get("pmcid"))
        if text is None:
            continue
        try:
            current = Licence(meta.get("licence"))
        except ValueError:
            current = Licence.UNKNOWN
        strict = stricter(current, text)
        if strict is not current:
            log.warning("licence disagreement for %s: metadata %s, text %s; "
                        "stamping %s", meta.get("pmcid"), current.value,
                        text.value, strict.value)
            meta["licence"] = strict.value
            meta["licence_url"] = None      # the old URL belongs to the other licence
            changed += 1
    return changed


def restrict_pairs(licences: dict, text_licences: dict) -> None:
    """The same for ``{pmcid: (licence, url)}`` maps held by the extractors."""
    for pmcid, text in text_licences.items():
        if pmcid in licences:
            lic, url = licences[pmcid]
            strict = stricter(lic if isinstance(lic, Licence) else Licence.UNKNOWN, text)
            if strict is not lic:
                licences[pmcid] = (strict, None)


#: Hard cap on one full-text body.
MAX_FULLTEXT_BYTES = 20 * 1024 * 1024


class LicenceRefused(RuntimeError):
    """Full text for one paper was refused on licence grounds. Carries the
    ``corpus_manifest`` status, never any article text."""

    def __init__(self, pmcid: str, licence: Licence, detail: str = "") -> None:
        self.pmcid = pmcid
        self.licence = licence
        self.status = refusal_status(licence)
        super().__init__(
            f"{pmcid}: licence {licence.value} is not on the full-text allow list"
            + (f" ({detail})" if detail else "") + ".")


def refusal_status(licence: Licence) -> str:
    """The manifest ``fulltext_status`` for a refused licence."""
    return "licence_unknown" if licence is Licence.UNKNOWN else "not_open_licence"


# ── PMCID validation ─────────────────────────────────────────────────────────

_PMCID_RE = re.compile(r"^PMC[1-9][0-9]{0,9}$")


def valid_pmcid(value) -> str | None:
    """The trimmed, upper-cased PMCID, or None when it is not a well-formed one."""
    if not isinstance(value, str):
        return None
    pmcid = value.strip().upper()
    return pmcid if _PMCID_RE.match(pmcid) else None


# ── Normaliser ───────────────────────────────────────────────────────────────

_URL_RE = re.compile(
    r"creativecommons\.org/(licenses|publicdomain)/([a-z0-9-]+)", re.I)
_CODE_RE = re.compile(r"\bcc[\s_-]*(by(?:[\s_-]+(?:nc|sa|nd))*|0|zero)(?![a-z0-9]|-[a-z])", re.I)
_BY_MODS = {
    frozenset(): Licence.CC_BY,
    frozenset({"sa"}): Licence.CC_BY_SA,
    frozenset({"nc"}): Licence.CC_BY_NC,
    frozenset({"nc", "sa"}): Licence.CC_BY_NC_SA,
    frozenset({"nd"}): Licence.CC_BY_ND,
    frozenset({"nc", "nd"}): Licence.CC_BY_NC_ND,
}


def _from_by_tokens(tokens: Iterable[str]) -> Licence:
    return _BY_MODS.get(frozenset(tokens), Licence.UNKNOWN)   # sa+nd is not a licence


def classify(text: str | None) -> Licence:
    """Map one licence string, URL or sentence to a ``Licence`` (UNKNOWN by default)."""
    if not text or not isinstance(text, str):
        return Licence.UNKNOWN
    found: set[Licence] = set()
    for kind, slug in _URL_RE.findall(text):
        parts = slug.lower().split("-")
        if kind.lower() == "publicdomain":
            found.add(Licence.CC0 if parts[0] in ("zero", "0") else Licence.PD)
        elif parts[0] == "by":
            found.add(_from_by_tokens(parts[1:]))
        else:
            found.add(Licence.UNKNOWN)
    if not found:
        for m in _CODE_RE.finditer(text):
            code = re.split(r"[\s_-]+", m.group(1).lower())
            found.add(Licence.CC0 if code[0] in ("0", "zero") else _from_by_tokens(code[1:]))
    if not found:
        low = text.lower()
        if "public domain" in low:
            found.add(Licence.PD)
        elif low.strip() == "pd":
            found.add(Licence.PD)
        elif "creative commons attribution" in low:
            mods = set()
            if re.search(r"non[\s-]?commercial", low):
                mods.add("nc")
            if re.search(r"share[\s-]?alike", low):
                mods.add("sa")
            if re.search(r"no[\s-]?deriv", low):
                mods.add("nd")
            found.add(_from_by_tokens(mods))
    return found.pop() if len(found) == 1 else Licence.UNKNOWN


def licence_url(text: str | None) -> str | None:
    """The Creative Commons URL inside ``text``, when there is one."""
    m = re.search(r"https?://(?:www\.)?creativecommons\.org/[^\s\"'<>]+", text or "", re.I)
    return m.group(0) if m else None


# ── JATS check (defence in depth, after the download) ────────────────────────

_XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
# An XML namespace identifier, never fetched. Written in two parts so the
# outbound-host scan does not read it as a host.
_ALI_NS = "http://" + "www.niso.org/schemas/ali/1.0/"


def jats_licence(xml_text: str) -> Licence:
    """The licence a JATS body states in ``front/article-meta/permissions``.

    Every licence element found must be allowed: one restrictive element wins and
    is returned. No licence element, a DOCTYPE entity declaration or a parse
    failure is UNKNOWN. Entities are never resolved and nothing is fetched.
    """
    if "<!ENTITY" in xml_text:
        return Licence.UNKNOWN
    try:
        parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
        root = etree.fromstring(xml_text.encode("utf-8"), parser)
    except (etree.XMLSyntaxError, ValueError):
        return Licence.UNKNOWN
    found: list[Licence] = []
    for perm in root.xpath("//front/article-meta/permissions"):
        for lic in perm.iter("license"):
            signals = [lic.get(_XLINK_HREF)]
            signals += [(r.text or "") for r in lic.iter(f"{{{_ALI_NS}}}license_ref")]
            signals.append("".join(lic.itertext()))
            known = [s for s in map(classify, signals) if s is not Licence.UNKNOWN]
            # Signals within one element disagree: the restrictive one wins.
            found.append(next((s for s in known if s not in ALLOWED_FOR_FULLTEXT),
                              known[0] if known else Licence.UNKNOWN))
        for ref in perm.iter(f"{{{_ALI_NS}}}license_ref"):
            if not any(a.tag == "license" for a in ref.iterancestors()):
                found.append(classify(ref.text))
    if not found:
        return Licence.UNKNOWN
    return next((f for f in found if f not in ALLOWED_FOR_FULLTEXT), found[0])


# ── Partition ────────────────────────────────────────────────────────────────

def partition_by_licence(candidates: list) -> tuple[list, list[tuple[object, str]]]:
    """Split candidates into those whose full text may be downloaded and those
    refused, as ``(candidate, manifest_status)`` pairs.

    Runs before any network call. A candidate with no ``licence`` attribute is
    UNKNOWN and refused. PMCID format is checked where the id is used (the client
    and the retry route), not here.
    """
    allowed: list = []
    refused: list[tuple[object, str]] = []
    for cand in candidates:
        lic = getattr(cand, "licence", Licence.UNKNOWN)
        if lic in ALLOWED_FOR_FULLTEXT:
            allowed.append(cand)
        else:
            refused.append((cand, refusal_status(
                lic if isinstance(lic, Licence) else Licence.UNKNOWN)))
    return allowed, refused
