"""APA 7th edition citations and references: one pure engine over article metadata dicts.

Every in-text citation and every reference-list line in Ponder is produced here,
so the same paper reads the same everywhere. The engine works on the dicts the
run already holds (``pmcid``, ``pmid``, ``title``, ``authors``, ``journal``,
``year``, ``doi`` and, when Europe PMC supplied them, ``authors_struct``,
``volume``, ``issue``, ``pages``, ``source``). An absent field is omitted, never
invented.
"""

from __future__ import annotations

import html as _html
import re
from dataclasses import dataclass, field

ND = 'n.d.'   # APA's marker for "no date"

PUBMED_URL = "https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
EPMC_URL = "https://europepmc.org/article/PMC/{digits}"

_PARTICLES = {"van", "von", "der", "den", "de", "del", "della", "di", "da", "du", "la", "le",
              "ter", "ten", "bin", "ibn", "al", "el", "dos", "das", "do"}
_ORG_WORDS = {"group", "consortium", "committee", "organization", "organisation", "agency",
              "association", "institute", "network", "team", "collaboration", "council",
              "society", "authority", "commission", "centre", "center", "university",
              "project", "panel", "working", "initiative", "foundation", "study", "oecd",
              "who", "efsa", "echa", "epa", "investigators", "members"}
# Europe PMC "source" codes that name a database, not a journal or repository.
_SOURCE_CODES = {"MED", "PMC", "PPR", "AGR", "CBA", "CTX", "ETH", "HIR", "PAT", "NBK"}


@dataclass(frozen=True)
class Author:
    family: str
    initials: str = ""     # "L. A."
    org: bool = False


@dataclass
class Ref:
    """One reference-list entry, held as parts and rendered three ways."""
    authors: str          # author block, ends with a full stop; "" when there is none
    year: str             # 2020, 2020a, or the no-date marker
    title: str
    container: str = ""   # journal, or the repository of a preprint
    volume: str = ""
    issue: str = ""
    pages: str = ""
    url: str = ""         # DOI link, else PubMed, else Europe PMC
    preprint: bool = False

    def _render(self, em, link) -> str:
        head = f"{self.authors} ({self.year})." if self.authors else f"{_stop(self.title)} ({self.year})."
        out = [head]
        if self.authors:
            out.append(_stop(self.title))
        src = ""
        if self.container:
            src = em(self.container)
            if not self.preprint:
                if self.volume:
                    src += ", " + em(self.volume) + (f"({self.issue})" if self.issue else "")
                if self.pages:
                    src += f", {self.pages}"
            src += "."
        if src:
            out.append(src)
        if self.url:
            out.append(link(self.url))
        return " ".join(out)

    @property
    def text(self) -> str:
        return self._render(lambda s: s, lambda u: u)

    @property
    def html(self) -> str:
        e = _html.escape
        # Escape each part, not the joined line, so the tags below stay markup.
        r = Ref(e(self.authors, quote=False), e(self.year), e(self.title, quote=False),
                e(self.container, quote=False), e(self.volume), e(self.issue), e(self.pages),
                self.url, self.preprint)
        return r._render(lambda s: f"<em>{s}</em>",
                         lambda u: f'<a href="{e(u)}">{e(u, quote=False)}</a>')

    @property
    def md(self) -> str:
        return self._render(lambda s: f"*{s}*", lambda u: f"[{u}]({u})")


@dataclass
class RefEntry:
    key: str
    in_text: str            # "Smith et al., 2020a" (use inside parentheses)
    in_text_narrative: str  # "Smith et al. (2020a)"
    reference: Ref
    suffix: str = ""
    pmcids: list[str] = field(default_factory=list)   # every PMCID that resolves to this entry


# ── authors ──────────────────────────────────────────────────────────────────

def _initials(given: str) -> str:
    """"Luiz Ana" or "LA" or "J.-P." to "L. A." / "L. A." / "J.-P."."""
    out = []
    for word in re.split(r"\s+", given.strip()):
        if not word:
            continue
        letters = word.replace(".", "")
        if letters.isupper() and 1 < len(letters) <= 3 and "-" not in letters:
            out.extend(f"{c}." for c in letters)          # "LA" is two initials
        else:
            out.append("-".join(f"{p[0].upper()}." for p in letters.split("-") if p))
    return " ".join(out)


def _is_org(name: str) -> bool:
    return any(w.strip(".,").lower() in _ORG_WORDS for w in name.split())


def _author_from_string(name: str) -> Author | None:
    name = name.strip().rstrip(",")
    if not name:
        return None
    if "," in name:                                        # "Smith, J. A."
        family, _, given = name.partition(",")
        return Author(family.strip(), _initials(given))
    parts = name.split()
    if len(parts) == 1:
        return Author(name)
    if _is_org(name):
        return Author(name, org=True)
    tail = parts[-1].replace(".", "")
    if len(tail) <= 3 and tail.isupper():                  # Europe PMC "Surname Initials"
        return Author(" ".join(parts[:-1]), _initials(parts[-1]))
    i = len(parts) - 1                                     # "Given [van der] Family"
    while i > 1 and parts[i - 1].lower() in _PARTICLES:
        i -= 1
    return Author(" ".join(parts[i:]), _initials(" ".join(parts[:i])))


def parse_authors(meta: dict | None) -> list[Author]:
    """Authors from ``authors_struct`` when present, else from the string list."""
    m = meta or {}
    out: list[Author] = []
    for a in m.get("authors_struct") or []:
        if a.get("org"):
            out.append(Author(str(a["org"]).strip(), org=True))
        elif a.get("family"):
            out.append(Author(str(a["family"]).strip(), _initials(str(a.get("given") or ""))))
    if out:
        return out
    return [a for a in map(_author_from_string, (str(x) for x in m.get("authors") or [])) if a]


def _author_label(a: Author) -> str:
    return f"{a.family}, {a.initials}" if a.initials and not a.org else a.family


def _reference_authors(authors: list[Author]) -> str:
    if not authors:
        return ""
    names = [_author_label(a) for a in authors]
    if len(names) == 1:
        text = names[0]
    elif len(names) == 2:
        text = f"{names[0]}, & {names[1]}"
    elif len(names) <= 20:
        text = ", ".join(names[:-1]) + f", & {names[-1]}"
    else:                                                  # 21 or more
        text = ", ".join(names[:19]) + ", . . . " + names[-1]
    return _stop(text)


# ── small helpers ────────────────────────────────────────────────────────────

def _stop(text: str) -> str:
    text = (text or "").strip()
    return text if not text or text[-1] in ".?!" else text + "."


def _year(meta: dict) -> str:
    m = re.search(r"\d{4}", str(meta.get("year") or ""))
    return m.group(0) if m else ND


def _with_suffix(year: str, suffix: str) -> str:
    if not suffix:
        return year
    return f"{year}-{suffix}" if year == ND else f"{year}{suffix}"


def normalise_doi(doi: str | None) -> str:
    """The bare DOI: any resolver prefix removed, case kept."""
    d = str(doi or "").strip()
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", d, flags=re.I)


def source_url(meta: dict | None, pmcid: str = "") -> str:
    """The canonical link for one source: PubMed where a PMID is held.

    Europe PMC is the fallback for an Open-Access paper whose PMID was not
    returned. Never a PubMed URL constructed from a PMCID, which would resolve to
    the wrong record or to nothing.
    """
    m = meta or {}
    pmid = str(m.get("pmid") or "").strip()
    if pmid.isdigit():
        return PUBMED_URL.format(pmid=pmid)
    digits = str(pmcid or m.get("pmcid") or "").replace("PMC", "").strip()
    return EPMC_URL.format(digits=digits) if digits.isdigit() else ""


def _short_title(title: str, words: int = 5) -> str:
    parts = (title or "").strip().rstrip(".").split()
    return " ".join(parts[:words]) + ("..." if len(parts) > words else "")


def _author_part(authors: list[Author], narrative: bool) -> str:
    if len(authors) == 1:
        return authors[0].family
    if len(authors) == 2:
        return f"{authors[0].family} {'and' if narrative else '&'} {authors[1].family}"
    return f"{authors[0].family} et al."


# ── in-text ──────────────────────────────────────────────────────────────────

def format_in_text(meta: dict | None, *, narrative: bool = False, suffix: str = "",
                   page: str | None = None) -> str:
    """The in-text citation.

    ``Smith, 2020`` (for use inside parentheses) or, with ``narrative=True``,
    ``Smith (2020)``. Two authors join with "&" / "and"; three or more give
    "et al."; an organisation is named in full; with no author the shortened
    title leads. ``suffix`` (the a/b/c year letter) and ``page`` ("p. 4") go on
    the year. Returns "" when there is neither an author nor a title to cite.
    """
    m = meta or {}
    authors = parse_authors(m)
    year = _with_suffix(_year(m), suffix)
    if page:
        year = f"{year}, {page}"
    if authors:
        who = _author_part(authors, narrative)
    elif m.get("title"):
        who = f'"{_short_title(plain_title(m["title"]))}"'
    else:
        return ""
    return f"{who} ({year})" if narrative else f"{who}, {year}"


# ── references ───────────────────────────────────────────────────────────────

def plain_title(title) -> str:
    """A title as plain text, never escaped (the html renderer escapes it).

    Europe PMC sends inline markup either as tags (``<sup>st</sup>``) or already
    escaped (``&lt;i&gt;C. difficile&lt;/i&gt;``): decode entities, strip the tags
    that surface, then decode any entity left (``&amp;`` inside a tag-free title).
    """
    text = _html.unescape(str(title or ""))
    return _html.unescape(re.sub(r"</?[A-Za-z][^<>]*>", "", text)).strip()


def format_reference(meta: dict | None, suffix: str | None = None) -> Ref:
    """The reference-list entry for one paper, with ``.text``, ``.html`` and ``.md``."""
    m = meta or {}
    if suffix is None:
        suffix = m.get("_suffix", "")
    source = str(m.get("source") or "")
    preprint = source == "PPR"
    journal = str(m.get("journal") or "").strip()
    if journal.upper() in _SOURCE_CODES:
        journal = ""
    doi = normalise_doi(m.get("doi"))
    return Ref(
        authors=_reference_authors(parse_authors(m)),
        year=_with_suffix(_year(m), suffix),
        title=plain_title(m.get("title")),
        container=journal,
        volume=str(m.get("volume") or "").strip(),
        issue=str(m.get("issue") or "").strip(),
        pages=str(m.get("pages") or "").strip().replace("-", "\u2013"),
        url=f"https://doi.org/{doi}" if doi else source_url(m),
        preprint=preprint,
    )


# ── a whole list ─────────────────────────────────────────────────────────────

def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(title or "").lower()).strip()


def _identity_keys(m: dict) -> list[str]:
    keys = []
    if normalise_doi(m.get("doi")):
        keys.append("doi:" + normalise_doi(m["doi"]).lower())
    if str(m.get("pmid") or "").strip():
        keys.append("pmid:" + str(m["pmid"]).strip())
    if m.get("pmcid"):
        keys.append("pmcid:" + str(m["pmcid"]))
    if _norm_title(m.get("title")):
        keys.append("title:" + _norm_title(m["title"]))
    return keys


def _letter(n: int) -> str:
    """0 to "a", 25 to "z", 26 to "aa"."""
    out = ""
    while True:
        out = chr(ord("a") + n % 26) + out
        n = n // 26 - 1
        if n < 0:
            return out


def _unique(metas) -> list[tuple[dict, list[str]]]:
    """One metadata dict per paper, with every PMCID that names it.

    Two records are the same paper when they share a DOI, a PMID, a PMCID or a
    normalised title; the first one seen is kept.
    """
    groups: list[tuple[dict, list[str]]] = []
    seen: dict[str, int] = {}
    for m in metas:
        keys = _identity_keys(m)
        hit = next((seen[k] for k in keys if k in seen), None)
        if hit is None:
            hit = len(groups)
            groups.append((m, []))
        if m.get("pmcid") and m["pmcid"] not in groups[hit][1]:
            groups[hit][1].append(m["pmcid"])
        for k in keys:
            seen.setdefault(k, hit)
    return groups


def _sort_key(m: dict) -> tuple:
    authors = parse_authors(m)
    lead = authors[0].family if authors else str(m.get("title") or "")
    y = _year(m)
    return (lead.casefold(), y != ND and 1 or 0, y, _norm_title(m.get("title")))


def year_suffixes(metas) -> dict[str, str]:
    """``pmcid -> a/b/c`` for papers whose in-text citation would otherwise collide.

    Computed once over the set given (callers pass the union for an AOP), in
    sorted-title order, so the letter is the same wherever the paper is cited.
    """
    groups: dict[tuple[str, str], list[tuple[dict, list[str]]]] = {}
    for m, pmcids in _unique(metas):
        who = format_in_text(m)
        if who:
            groups.setdefault((who, _year(m)), []).append((m, pmcids))
    out: dict[str, str] = {}
    for members in groups.values():
        if len(members) > 1:
            for i, (m, pmcids) in enumerate(sorted(members, key=lambda g: (_norm_title(g[0].get("title")), g[1]))):
                for p in pmcids or [_identity_keys(m)[0]]:
                    out[p] = _letter(i)
    return out


def build_reference_list(metas, cited_order: list[str] | None = None) -> dict[str, RefEntry]:
    """The reference list for a set of papers, keyed by PMCID, in APA order.

    Duplicates (same DOI, PMID, PMCID or title) become one entry reachable under
    each PMCID. Order is first-author family, then year (n.d. first), then
    title. ``cited_order``, when given, keeps only the PMCIDs listed (the works actually
    cited), and year letters are computed over those alone: APA letters only
    separate works that are in the list.
    """
    metas = [m for m in metas if m]
    if cited_order is not None:
        metas = [m for m in metas if m.get("pmcid") in cited_order]
    letters = year_suffixes(metas)
    out: dict[str, RefEntry] = {}
    for m, pmcids in sorted(_unique(metas), key=lambda g: _sort_key(g[0])):
        key = m.get("pmcid") or _identity_keys(m)[0]
        sfx = letters.get(key, "")
        entry = RefEntry(key, format_in_text(m, suffix=sfx), format_in_text(m, narrative=True, suffix=sfx),
                         format_reference(m, sfx), sfx, pmcids or [key])
        for p in entry.pmcids:
            out[p] = entry
    return out
