import { EmptyState } from './UnderConstruction'
import { paperUrl } from '../links'

/** Mirrors backend ``models.evaluation.StudyEvidenceRecord`` (span fields omitted). */
export interface StudyEvidenceRecord {
  pmcid: string
  species?: string | null
  sex?: string | null
  life_stage?: string | null
  stressor?: string | null
  up_effect?: boolean
  up_dose?: string | null
  up_time?: string | null
  up_incidence?: string | null
  up_arm?: string | null
  dn_effect?: boolean
  dn_dose?: string | null
  dn_time?: string | null
  dn_incidence?: string | null
  dn_arm?: string | null
  n_subjects?: string | null
  domain_scope?: string | null
  domain_basis?: string | null
}

const SCOPE_STYLE: Record<string, { label: string; bg: string; color: string; help: string }> = {
  'in-domain': {
    label: 'in domain', bg: '#d9e8cf', color: '#35611f',
    help: 'This study falls inside the applicability domain the assessment '
        + 'authored for this relationship, so it can establish concordance '
        + 'within that domain.',
  },
  'out-of-domain': {
    label: 'out of domain', bg: '#f3d0c3', color: '#8d3621',
    help: 'The species, life stage or sex falls outside the applicability '
        + 'domain authored for this relationship. The study still informs the '
        + 'mechanism-wide picture, but it cannot establish concordance inside '
        + 'the domain, so it is not counted towards the empirical descriptors.',
  },
  undetermined: {
    label: 'undetermined', bg: '#f6f7f4', color: '#4b5157',
    help: 'The study did not report enough about its model to place it inside '
        + 'or outside the applicability domain. Not a judgement about the '
        + 'study — a gap in what it reported.',
  },
}

//: What the concordance column means, spelled out on hover. These phrases are
//: terse by necessity in a table cell, and a reader deciding how much weight a
//: row carries should not have to infer them.
/** "Surname et al. 2026" from Europe PMC author strings, as the backend does.
 *  The Source column used to print the accession, which names a database row
 *  and not a paper — a reader could not match a row to the citation used for
 *  the same study everywhere else in the assessment. */
function citationFor(m: { authors?: string[]; year?: string; _suffix?: string }): string {
  const authors = m.authors || []
  const year = (m.year || '').trim()
  if (!authors.length || !year) return ''
  const parts = String(authors[0]).trim().split(/\s+/)
  const tail = (parts[parts.length - 1] || '').replace(/\./g, '')
  const surname = parts.length > 1 && tail.length <= 3 && tail === tail.toUpperCase()
    ? parts.slice(0, -1).join(' ')
    : parts[parts.length - 1]
  if (!surname) return ''
  const y = `${year}${m._suffix || ''}`
  return authors.length > 1 ? `${surname} et al. ${y}` : `${surname} ${y}`
}

const CONCORDANCE_HELP = {
  oneEvent: 'Only one of the two key events changed in this study, so it '
    + 'cannot show dependent change in both — the quantity the empirical '
    + 'descriptors count.',
  sameArm: 'Both key events changed and were measured in the SAME treatment '
    + 'group, so the change in one accompanies the change in the other within '
    + 'one experiment. This is what the descriptors mean by dependent change '
    + 'in both events.',
  notMatched: 'Both key events changed, but they were measured in different '
    + 'treatment groups (different dose, timepoint or cohort). The two '
    + 'observations may still be consistent, but as reported they are not a '
    + 'paired measurement, so this study cannot demonstrate dependent change '
    + 'in both events on its own.',
}

/**
 * The per-study empirical-support table.
 *
 * A grounded statement carries one claim and one span, which cannot express
 * concordance — concordance is relational. These records hold the upstream and
 * downstream measurements of one study side by side, each numeric field grounded
 * by its own verified span, so dose, temporal and incidence concordance can be
 * read off the evidence rather than taken on the verdict's word.
 */
export default function StudyRecordTable({
  records, metaByPmcid,
}: {
  records?: StudyEvidenceRecord[] | null
  metaByPmcid?: Record<string, {
    pmid?: string; doi?: string; authors?: string[]; year?: string
    /** a/b suffix where two papers share first author and year */
    _suffix?: string
  }>
}) {
  if (!records || records.length === 0) return (
    <EmptyState
      what="Study records"
      why="No statement in this assessment carried a species, stressor, dose, time and incidence that could be read into a study row."
    />
  )
  // The header is sticky inside the table's own scroll box (see maxHeight on the
  // wrapper): with 12+ rows of three-line cells a reader loses which column is
  // "Upstream" and which "Downstream" after the first screenful.
  const th: React.CSSProperties = {
    textAlign: 'left', padding: '5px 8px', background: '#3f464c', color: '#ffffff',
    fontWeight: 600, fontSize: 11.5, borderBottom: '1px solid #d7d9d3',
    position: 'sticky', top: 0, zIndex: 2,
  }
  const td: React.CSSProperties = {
    padding: '5px 8px', borderBottom: '1px solid #e4e5e0', fontSize: 11.5,
    color: '#2b3136', verticalAlign: 'top', background: '#ffffff',
  }
  // Source is the way from a row to its paper, so it stays pinned to the right
  // edge when the table is wider than its container instead of scrolling out of
  // sight behind an invisible scrollbar.
  const pinRight: React.CSSProperties = {
    position: 'sticky', right: 0, boxShadow: '-6px 0 6px -6px rgba(31,35,40,0.35)',
  }
  const dash = (v?: string | null) => (v && v.trim() ? v : '—')
  const measured = (
    effect?: boolean, dose?: string | null, time?: string | null, inc?: string | null,
    arm?: string | null,
  ) => (
    <>
      <div style={{ fontWeight: 600, color: effect ? '#35611f' : '#8d3621' }}>
        {effect ? 'change observed' : 'no change reported'}
      </div>
      <div style={{ color: '#6b7178', fontSize: 11, lineHeight: 1.5 }}>
        {[dose && `dose ${dose}`, time && `at ${time}`, inc && `incidence ${inc}`]
          .filter(Boolean).join(' · ') || 'no dose, time or incidence reported'}
      </div>
      <div style={{ color: arm ? '#6b7178' : '#7d5200', fontSize: 10.5, lineHeight: 1.5 }}>
        {arm ? `group: ${arm}` : 'group not reported'}
      </div>
    </>
  )
  // Concordance is only established when BOTH measurements come from the same
  // experimental group; two measurements from two experiments in one paper are not
  // one study showing dependent change in both events.
  const sameArm = (r: StudyEvidenceRecord): boolean | null => {
    const norm = (s?: string | null) =>
      (s || '').trim().toLowerCase().replace(/[,;]/g, ' ').replace(/\s+/g, ' ')
    const a = norm(r.up_arm), b = norm(r.dn_arm)
    if (!a || !b) return null
    return a === b || a.includes(b) || b.includes(a)
  }
  const nScoped = records.filter((r) => r.domain_scope && r.domain_scope !== 'undetermined').length
  return (
    <div style={{ marginBottom: 12 }}>
      <div
        tabIndex={0}
        role="region"
        aria-label="Study records table; scroll to see more"
        style={{ overflow: 'auto', maxHeight: '70vh', border: '1px solid #e4e5e0', borderRadius: 4 }}
      >
        <table style={{ borderCollapse: 'separate', borderSpacing: 0, width: '100%', minWidth: 560 }}>
          <thead>
            <tr>
              <th style={th}>Test system</th>
              <th style={th}>Stressor</th>
              <th style={th}>Upstream event</th>
              <th style={th}>Downstream event</th>
              <th style={th}>Concordance unit</th>
              <th style={{ ...th, ...pinRight, zIndex: 3 }}>Source</th>
            </tr>
          </thead>
          <tbody>
            {records.map((r, i) => {
              const m = metaByPmcid?.[r.pmcid] || {}
              const href = paperUrl(r.pmcid, m.pmid, m.doi)
              const scope = r.domain_scope ? SCOPE_STYLE[r.domain_scope] : undefined
              return (
                <tr key={i}>
                  <td style={td}>
                    {dash([r.species, r.life_stage, r.sex].filter(Boolean).join(' · ') || null)}
                    {scope && (
                      <div
                        title={(r.domain_basis ? r.domain_basis + ' — ' : '') + scope.help}
                        style={{
                          display: 'inline-block', marginTop: 3, fontSize: 10.5, fontWeight: 600,
                          background: scope.bg, color: scope.color, padding: '0 6px', borderRadius: 8,
                        }}
                      >{scope.label}</div>
                    )}
                  </td>
                  <td style={{ ...td, overflowWrap: 'break-word' }}>{dash(r.stressor)}</td>
                  <td style={td}>{measured(r.up_effect, r.up_dose, r.up_time, r.up_incidence, r.up_arm)}</td>
                  <td style={td}>{measured(r.dn_effect, r.dn_dose, r.dn_time, r.dn_incidence, r.dn_arm)}</td>
                  <td style={td}>
                    {!(r.up_effect && r.dn_effect)
                      ? <span title={CONCORDANCE_HELP.oneEvent}
                              style={{ color: '#6b7178', cursor: 'help',
                                       textDecoration: 'underline dotted' }}>
                          only one event changed
                        </span>
                      : sameArm(r) === true
                        ? <span title={CONCORDANCE_HELP.sameArm}
                                style={{ color: '#35611f', fontWeight: 600, cursor: 'help',
                                         textDecoration: 'underline dotted' }}>
                            both events, same group
                          </span>
                        : <span title={CONCORDANCE_HELP.notMatched}
                                style={{ color: '#7d5200', fontWeight: 600, cursor: 'help',
                                         textDecoration: 'underline dotted' }}>
                            arms not matched
                          </span>}
                    {r.n_subjects && (
                      <div style={{ color: '#6b7178', fontSize: 10.5, marginTop: 2 }}>n = {r.n_subjects.replace(/^\s*n\s*=\s*/i, '')}</div>
                    )}
                  </td>
                  <td style={{ ...td, ...pinRight }}>
                    {href
                      ? <a href={href} target="_blank" rel="noreferrer"
                           title={r.pmcid}
                           style={{ color: '#3f464c', textDecoration: 'none' }}>
                          {citationFor(m) || r.pmcid}
                        </a>
                      : r.pmcid}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p style={{ fontSize: 11, color: '#6b7178', marginTop: 4, lineHeight: 1.55 }}>
        {records.length} study {records.length === 1 ? 'record' : 'records'} behind the
        empirical-support call
        {nScoped > 0 && <>, {nScoped} of them placed relative to the authored applicability domain</>}.
        Every dose, time and incidence value shown is a verbatim value from the source text.
        A record counts toward the Handbook&rsquo;s empirical unit only when both events changed in
        the same experimental group; records whose arms cannot be matched are reported separately
        and counted neither for nor against the relationship.
      </p>
    </div>
  )
}
