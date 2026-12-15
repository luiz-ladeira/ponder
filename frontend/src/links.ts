/**
 * Canonical external article links — the frontend mirror of
 * ``backend/retrieval/links.py``: PubMed (PMID) → DOI → Europe PMC (PMCID).
 *
 * A PMCID always resolves at Europe PMC, so a paper Ponder retrieved never
 * renders as plain unlinked text.
 */

export function europepmcUrl(pmcid?: string | null): string {
  let pid = (pmcid || '').trim()
  if (pid.toUpperCase().startsWith('PMC')) pid = pid.slice(3)
  return pid ? `https://europepmc.org/article/PMC/${pid}` : ''
}

export function pubmedUrl(pmid?: string | null): string {
  const pid = (pmid || '').trim()
  return pid ? `https://pubmed.ncbi.nlm.nih.gov/${pid}/` : ''
}

export function doiUrl(doi?: string | null): string {
  const d = (doi || '').trim()
  if (!d) return ''
  return d.toLowerCase().startsWith('http') ? d : `https://doi.org/${d}`
}

/** Best link for a paper: PubMed, else DOI, else the Europe PMC article page. */
export function paperUrl(pmcid?: string | null, pmid?: string | null, doi?: string | null): string {
  return pubmedUrl(pmid) || doiUrl(doi) || europepmcUrl(pmcid)
}

/* ───────────────────────── AOP-Wiki pages ─────────────────────────────────
 *
 * The one place the AOP-Wiki host is written down in the frontend. A URL
 * built anywhere else is a second definition that will not be corrected when
 * this one is.
 *
 * Every builder returns '' rather than a URL when the thing has no AOP-Wiki
 * page, and the caller renders no anchor at all. That is the same honesty
 * rule the level-provenance marks follow: an AOP, key event or relationship
 * this project authored does not exist on the wiki, and a link to
 * /events/undefined or to a numeric id the wiki never issued is worse than no
 * link, because it looks checkable.
 */

const AOPWIKI_HOST = 'https://aopwiki.org'

/** Where an entity came from. 'user' means it was authored here. */
export type WikiOrigin = 'aopwiki' | 'user'

/**
 * True for an AOP authored in Ponder rather than read from the wiki.
 *
 * `POST /aop/author` mints a `PA` code (and keeps the old `user:<short-uuid>`
 * form as an alias that still resolves), so both forms are recognised here
 * rather than re-derived at each call site.
 */
export function isUserAuthoredAopId(aopId?: string | null): boolean {
  const id = (aopId || '').trim()
  return id.toLowerCase().startsWith('user:') || /^PA\d+$/i.test(id)
}

/** An AOP-Wiki numeric identifier, or '' when the value is not one. */
function wikiNumericId(value?: string | null): string {
  const v = (value || '').trim()
  return /^[0-9]+$/.test(v) ? v : ''
}

/** `https://aopwiki.org/aops/{aop_id}` — '' for an AOP authored here. */
export function aopWikiAopUrl(aopId?: string | null): string {
  if (isUserAuthoredAopId(aopId)) return ''
  const id = wikiNumericId(aopId)
  return id ? `${AOPWIKI_HOST}/aops/${id}` : ''
}

/**
 * `https://aopwiki.org/events/{ke_id}` — '' for a key event authored here.
 *
 * `keId` is the AOP-Wiki key event id: either `aopwiki_ke_id`, or the record's
 * own `id` where the backend derived it from the wiki. Anything that is not a
 * bare number is not a wiki id and gets no link.
 */
export function aopWikiKeUrl(keId?: string | null, origin: WikiOrigin = 'aopwiki'): string {
  if (origin === 'user') return ''
  const id = wikiNumericId(keId)
  return id ? `${AOPWIKI_HOST}/events/${id}` : ''
}

/** `https://aopwiki.org/relationships/{ker_id}` — '' for a KER authored here. */
export function aopWikiKerUrl(kerId?: string | null, origin: WikiOrigin = 'aopwiki'): string {
  if (origin === 'user') return ''
  const id = wikiNumericId(kerId)
  return id ? `${AOPWIKI_HOST}/relationships/${id}` : ''
}

/** Why there is no link, in the words the surface shows beside the absence. */
export const NO_WIKI_PAGE_REASON = {
  aop: 'Authored here, so it has no AOP-Wiki page.',
  key_event: 'Authored here, so it has no AOP-Wiki key event page.',
  relationship: 'Authored here, so it has no AOP-Wiki relationship page.',
} as const

/**
 * D-8 — the partner organisations Ponder is developed in, in one place.
 *
 * The same three entries were written out in `LandingPage.tsx`, in the archived
 * landing page and in two generated HTML mocks, which is four places for one
 * URL to be wrong in. The landing page is the source now; the mocks are
 * generated artefacts and are not call sites.
 *
 * `h` is the rendered logo height in CSS pixels. It differs per logo because
 * the three marks have different aspect ratios and are matched by optical
 * weight rather than by a single box.
 */
export interface PartnerLink {
  /** Served from `frontend/public/logos/`. */
  src: string
  alt: string
  href: string
  h: number
}

export const PARTNER_LINKS: PartnerLink[] = [
  { src: '/logos/biomech-ulg.png', alt: 'biomech — University of Liège Research Unit',
    href: 'http://www.biomech.ulg.ac.be/', h: 76 },
  { src: '/logos/giga.png', alt: 'GIGA Institute, University of Liège',
    href: 'https://www.giga.uliege.be/cms/c_4113263/fr/giga', h: 74 },
  { src: '/logos/uliege.png', alt: 'University of Liège',
    href: 'https://www.uliege.be/cms/c_8699436/fr/uliege', h: 104 },
]
