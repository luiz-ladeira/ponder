/**
 * The console's KE tab: the key events that Ponder assessments cover.
 *
 * A reader sees the key events assessed in projects they belong to (a platform
 * administrator, every project). One row is one key event, with its latest
 * assessment. Opening a row shows the AOP-Wiki's page for a key event, with its fields, in the
 * AOP-Wiki order (id, title, level of biological organisation, description,
 * how it is measured), but filled only with what Ponder holds:
 *
 * - the AOP-Wiki *structure* Ponder keeps: id, title, short name and level;
 * - the text Ponder's own assessment drafted from the literature, labelled with
 *   who wrote it. No AOP-Wiki free text is read or shown (structure-only rule,
 *   backend/sources/aopwiki/structure_only.py);
 * - how a key event is measured is a list of links into the Methods tab, never
 *   text.
 *
 * Rating words are written out ("High"), so no state is carried by colour.
 */
import axios from 'axios'
import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { apiError } from '../session'
import { aopWikiKeUrl } from '../links'
import { hashFor, navigate } from '../useHashRoute'
import { AopRefs } from '../aopLinks'
import BackLabel from './BackLabel'
import ItemList, { type ListGroup } from './ItemList'
import { BTN_LINK } from './ItemActions'
import ItemProjectsModal from './ItemProjectsModal'
import ItemControls from './ItemControls'

const INK = '#1f2328'
const MUTED = '#6b7178'

export interface KeRow {
  /** The key-event assessment's id; empty when the key event is only part of a KER or AOP. */
  id: string
  ke_id: string
  version: number
  complete: boolean
  created_at?: string
  title?: string
  short_name?: string
  level?: string
  n_statements?: number
  ratings?: Record<string, string>
  failed_topics?: string[]
  projects?: { id: string; name: string }[]
  aops?: string[]
  kers?: string[]
  /** The caller may delete this assessment (administrator, project owner or author). */
  can_manage?: boolean
}

interface KeDetail {
  id: string
  ke_id: string
  version: number
  complete: boolean
  incomplete_reason?: string
  fields: Record<string, { text: string; policy: string; label: string; author_kind: string }>
}

interface KeMethod { id: string; public_id: string; title: string; study_type?: string }

const plainBtn: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}
const card: React.CSSProperties = {
  background: 'white', border: '1px solid #e4e5e0', borderRadius: 12,
  padding: '16px 18px', marginBottom: 14,
}

function Chip({ text }: { text: string }) {
  return (
    <span style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: '1px solid #e3e5e0', background: '#f6f6f6', fontSize: 11.5, color: INK,
      whiteSpace: 'nowrap',
    }}>{text}</span>
  )
}

export function assessmentLabel(row: KeRow): string {
  if (!row.id) return 'not assessed on its own'
  if (row.complete) return 'complete'
  const failed = row.failed_topics?.length ?? 0
  return failed ? `partial, ${failed} topic${failed === 1 ? '' : 's'} failed` : 'partial'
}

/** The AOPs and KERs a key event belongs to, in words. */
export function partOf(row: KeRow): string {
  const parts = [...(row.aops ?? []).map((a) => `AOP ${a}`),
                 ...(row.kers ?? []).map((k) => `KER ${k}`)]
  return parts.join(', ') || '-'
}

export function ratingSummary(ratings: Record<string, string> | undefined): string {
  const counts: Record<string, number> = {}
  for (const v of Object.values(ratings ?? {})) counts[v] = (counts[v] || 0) + 1
  const parts = ['High', 'Moderate', 'Low'].filter((k) => counts[k])
    .map((k) => `${counts[k]} ${k.toLowerCase()}`)
  return parts.length ? parts.join(', ') : 'none rated'
}

export default function KeTab({ isAdmin = false, rows, projects = [] }: {
  isAdmin?: boolean
  /** Supplied by a caller that already has them; otherwise fetched here. */
  rows?: KeRow[]
  /** Every project, for the administrator's Edit. */
  projects?: { id: string; name: string }[]
}) {
  const [fetched, setFetched] = useState<KeRow[] | null>(rows ?? null)
  const [error, setError] = useState('')
  const [editing, setEditing] = useState<KeRow | null>(null)

  const load = () => {
    axios.get('/api/kes')
      .then((r) => setFetched(Array.isArray(r.data) ? r.data : []))
      .catch((e) => setError(apiError(e, 'The key events could not be loaded.')))
  }
  useEffect(() => {
    if (rows) { setFetched(rows); return }
    let live = true
    axios.get('/api/kes')
      .then((r) => { if (live) setFetched(Array.isArray(r.data) ? r.data : []) })
      .catch((e) => { if (live) setError(apiError(e, 'The key events could not be loaded.')) })
    return () => { live = false }
  }, [rows])

  const groups = useMemo<ListGroup[] | null>(() => {
    if (fetched === null) return null
    return fetched.map((r) => {
      const part = partOf(r)
      const why = !r.id ? 'This key event has no assessment of its own: it only appears in a KER or an AOP.'
        : !r.complete ? 'A partial run is not exported. Finish or re-run its topics.' : undefined
      const stem = `KE-${r.ke_id}-v${r.version}`
      return {
        key: r.ke_id,
        heading: `KE ${r.ke_id}`,
        title: r.title || '',
        number: Number(r.ke_id) || Number.MAX_SAFE_INTEGER,
        project: (r.projects ?? []).map((p) => p.name).join(', '),
        search: `${r.short_name ?? ''} ${r.level ?? ''} ${part}`,
        headerNote: (<>
          {r.level && <span style={{ fontSize: 12, color: MUTED }}>{r.level}</span>}
          {part !== '-' && <span style={{ fontSize: 12, color: MUTED }}>{part}</span>}
        </>),
        versions: [{
          key: r.id || r.ke_id, version: r.id ? `v${r.version}` : '-', code: '',
          chips: <Chip text={assessmentLabel(r)} />,
          statusText: assessmentLabel(r),
          detail: r.id ? `${r.n_statements ?? 0} statements, ${ratingSummary(r.ratings)}` : '',
          date: r.created_at ?? '',
          actions: {
            onEdit: r.id && ((isAdmin && projects.length) || r.can_manage) ? () => setEditing(r) : undefined,
            open: { ariaLabel: `Open KE ${r.ke_id} in its KE workspace`, onClick: () => navigate('ke', [r.ke_id]),
                    title: 'Open this KE in its KE workspace' },
            pdf: r.id ? `/api/ke-eval/${r.id}/report?format=html` : undefined,
            txt: r.id ? { href: `/api/ke-eval/${r.id}/report?format=md`, name: `${stem}.txt` } : undefined,
            log: r.id ? { href: `/api/ke-eval/${r.id}/session-log`, name: `${stem}-session-log.txt` } : undefined,
            why,
            logWhy: r.id ? '' : why,
          },
        }],
      }
    })
  }, [fetched, isAdmin, projects.length])

  return (
    <>
      <ItemList
        title="Key Events" noun="key event" numberLabel="KE number"
        intro={<>{isAdmin ? 'Every key event in any project.'
                          : 'Every key event in a project you belong to.'}{' '}
          A key event is listed when a project assessed it, assessed a KER that ends in it,
          or assembled an AOP that contains it.</>}
        groups={groups} loading={groups === null} error={error}
        filterLabel="Filter key events" placeholder="Search key event number, title, level or project"
        storeKey="ke" countTestId="ke-row-count" rowTestId="ke-row"
        emptyText="No key event in a project you can open. A key event appears here once a project has assessed it, assessed a KER that ends in it, or assembled an AOP that contains it." />
      {editing && (
        <ItemProjectsModal kind="ke_eval" itemId={editing.id}
          title={`KE ${editing.ke_id} \u00B7 version ${editing.version}`}
          current={(editing.projects ?? []).map((p) => p.id)}
          projects={isAdmin ? projects : []} canDelete={!!editing.can_manage}
          onClose={() => setEditing(null)}
          onChanged={() => { setEditing(null); load() }} />
      )}
    </>
  )
}

/** The key event's own page, `#/ke/<ke_id>`: looks the row up, then shows it. */
export function KePage({ keId, onBack, backLabel = '← All key events' }: {
  keId: string; onBack: () => void; backLabel?: string
}) {
  const [row, setRow] = useState<KeRow | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let live = true
    axios.get('/api/kes')
      .then((r) => {
        if (!live) return
        const found = (Array.isArray(r.data) ? r.data : []).find((k: KeRow) => k.ke_id === keId)
        if (found) setRow(found)
        else setError('This key event is not in a project you can open.')
      })
      .catch((e) => { if (live) setError(apiError(e, 'The key event could not be loaded.')) })
    return () => { live = false }
  }, [keId])
  if (row) return <KeDetailView row={row} onBack={onBack} backLabel={backLabel} />
  return (
    <div>
      <button type="button" style={plainBtn} onClick={onBack}><BackLabel text={backLabel} /></button>
      <p role={error ? 'alert' : undefined} style={{ fontSize: 13, color: error ? '#8a2b2b' : MUTED }}>
        {error || 'Loading…'}
      </p>
    </div>
  )
}

function KeDetailView({ row, onBack, backLabel }: { row: KeRow; onBack: () => void; backLabel: string }) {
  const [detail, setDetail] = useState<KeDetail | null>(null)
  const [topics, setTopics] = useState<Record<string, string>>({})
  const [methods, setMethods] = useState<KeMethod[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let live = true
    if (row.id) {
      axios.get(`/api/ke-eval/${encodeURIComponent(row.id)}`)
        .then((r) => { if (live) setDetail(r.data) })
        .catch((e) => { if (live) setError(apiError(e, 'This assessment could not be opened.')) })
    }
    axios.get('/api/ke/topics')
      .then((r) => {
        if (live) setTopics(Object.fromEntries(
          (r.data?.topics ?? []).map((t: { key: string; label: string }) => [t.key, t.label])))
      }).catch(() => undefined)
    axios.get(`/api/catalogue/key-events/${encodeURIComponent(row.ke_id)}/methods`)
      .then((r) => { if (live) setMethods(r.data?.methods ?? []) })
      .catch(() => { if (live) setMethods([]) })
    return () => { live = false }
  }, [row.id, row.ke_id])

  const label = (k: string) => topics[k] || k.replace(/_/g, ' ')
  // Ponder's own text only. The how-it-is-measured field is drafted prose; the
  // catalogue links below carry that content, so it is not repeated here.
  const written = Object.entries(detail?.fields ?? {})
    .filter(([k, v]) => v.text && v.policy !== 'structured_lookup' && v.policy !== 'system'
      && k !== 'how_it_is_measured')
  const facts: [string, ReactNode][] = [
    ['Identifier', `KE ${row.ke_id}`],
    ['Title', row.title || ''],
    ['Short name', row.short_name || ''],
    ['Level of biological organisation', row.level || ''],
    ['Part of', partOf(row) === '-' ? '' : (
      <>
        <AopRefs aops={row.aops ?? []} />
        {(row.aops?.length && row.kers?.length) ? ', ' : ''}
        {(row.kers ?? []).map((k) => `KER ${k}`).join(', ')}
      </>
    )],
  ]
  const ratings = Object.entries(row.ratings ?? {})
  const wikiUrl = aopWikiKeUrl(row.ke_id)

  return (
    <div>
      <button type="button" style={plainBtn} onClick={onBack}><BackLabel text={backLabel} /></button>
      {row.id && <ItemControls kind="ke_eval" id={row.id} onDeleted={onBack} />}
      <div style={{ fontSize: 12, color: MUTED, margin: '14px 0 0' }}>KE workspace</div>
      <h2 style={{ fontSize: 21, margin: '2px 0 4px', color: INK, letterSpacing: '-0.015em' }}>
        {row.title || `KE ${row.ke_id}`}
      </h2>
      <p style={{ fontSize: 13, color: MUTED, margin: '0 0 16px', lineHeight: 1.6 }}>
        {wikiUrl ? (
          <a href={wikiUrl} target="_blank" rel="noopener noreferrer">KE {row.ke_id} on AOP-Wiki</a>
        ) : <span>KE {row.ke_id}</span>}
        {wikiUrl ? ' (opens in a new tab)' : ''}. Ponder keeps only the identifier, title and level from
        AOP-Wiki; the rest below is Ponder&apos;s own.
      </p>
      {error && <p role="alert" style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>}

      <div style={{ display: 'flex', gap: 6, margin: '0 0 14px' }} aria-label="Key event actions">
        {([['PDF', `/api/ke-eval/${row.id}/report?format=html`, undefined],
           ['TXT', `/api/ke-eval/${row.id}/report?format=md`, `KE-${row.ke_id}-v${row.version}.txt`],
           ['Log', `/api/ke-eval/${row.id}/session-log`, `KE-${row.ke_id}-v${row.version}-session-log.txt`],
        ] as const).map(([label, href, name]) => row.id ? (
          <a key={label} href={href} style={BTN_LINK} {...(name ? { download: name } : { target: '_blank', rel: 'noreferrer' })}>{label}</a>
        ) : (
          <span key={label} aria-disabled="true" title="This key event has no assessment of its own."
                style={{ ...BTN_LINK, opacity: 0.5, cursor: 'not-allowed' }}>{label}</span>
        ))}
      </div>

      <section style={card} aria-label="Key event identity">
        <dl style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '4px 14px',
                     fontSize: 13, margin: 0 }}>
          {facts.filter(([, v]) => v).map(([k, v]) => (
            <div key={k} style={{ display: 'contents' }}>
              <dt style={{ color: MUTED }}>{k}</dt><dd style={{ margin: 0 }}>{v}</dd>
            </div>
          ))}
        </dl>
      </section>

      {!row.id && (
        <section style={card} aria-label="Ponder assessment">
          <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>Ponder assessment</h3>
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>
            This key event has not been assessed on its own. It is listed because a KER or AOP
            in {(row.projects ?? []).map((p) => p.name).join(', ') || 'a project'} contains it.
          </p>
        </section>
      )}

      {row.id && (
      <section style={card} aria-label="Ponder assessment">
        <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>Ponder assessment</h3>
        <p style={{ fontSize: 13, color: '#3f464c', margin: '0 0 8px' }}>
          Version {row.version}, <Chip text={assessmentLabel(row)} />
          {' '}{row.n_statements ?? 0} statement{row.n_statements === 1 ? '' : 's'}
          {(row.projects ?? []).length > 0 && <> · in {row.projects!.map((p) => p.name).join(', ')}</>}
        </p>
        {detail && !detail.complete && detail.incomplete_reason && (
          <p style={{ fontSize: 12.5, color: MUTED }}>Not complete: {detail.incomplete_reason}</p>
        )}
        {ratings.length === 0 ? (
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>No topic has been rated yet.</p>
        ) : (
          <table style={{ borderCollapse: 'collapse', fontSize: 13 }}>
            <tbody>
              {ratings.map(([k, v]) => (
                <tr key={k}>
                  <td style={{ padding: '3px 18px 3px 0', color: MUTED }}>{label(k)}</td>
                  <td style={{ padding: '3px 0', fontWeight: 600 }}>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      )}

      {written.length > 0 && (
        <section style={card} aria-label="Fields written by Ponder">
          <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>Written by Ponder</h3>
          {written.map(([k, v]) => (
            <div key={k} style={{ marginBottom: 12 }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: MUTED, textTransform: 'uppercase',
                            letterSpacing: '0.05em' }}>{label(k)}</div>
              <p style={{ fontSize: 13.5, lineHeight: 1.6, margin: '3px 0' }}>{v.text}</p>
              <div style={{ fontSize: 12, color: MUTED }}>{v.label}</div>
            </div>
          ))}
        </section>
      )}

      <section style={card} aria-label="How the key event is measured">
        <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>Methods</h3>
        {methods === null ? (
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>Loading…</p>
        ) : methods.length === 0 ? (
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>
            No methods recorded for this key event yet.
          </p>
        ) : (
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13.5, lineHeight: 1.7 }}>
            {methods.map((m) => (
              <li key={m.id}>
                <a href={hashFor('console', ['methods', m.public_id])}>{m.title}</a>
                {' '}<code style={{ fontSize: 12 }}>{m.public_id}</code>
                {m.study_type ? <span style={{ color: MUTED }}> · {m.study_type}</span> : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}
