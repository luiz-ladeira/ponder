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
import { ORIGIN_KEY, writeStored } from '../origin'
import { isPlainClick } from './ConsoleNav'
import { AopRefs, KerRefs } from '../aopLinks'
import ItemList, { type ListGroup } from './ItemList'
import { studyTypeLabel } from './studyTypes'
import ItemProjectsModal from './ItemProjectsModal'
import AdminEditModal from './AdminEditModal'
import ExportMenu, { standardExportItems } from './ExportMenu'
import { toneOf } from '../design/ratingTone'
import type { NavSection } from './SideNav'

const INK = '#1f2328'
const MUTED = '#6b7178'

export interface KeRow {
  /** The key-event assessment's id; empty when the key event is only part of a KER or AOP. */
  id: string
  /** The key event's own code: its assessment's code, or `KE-<id>` when it has none. */
  code?: string
  ke_id: string
  version: number
  complete: boolean
  created_at?: string
  title?: string
  short_name?: string
  level?: string
  organ_term?: string
  cell_term?: string
  public_id?: string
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
      const why = r.id && !r.complete
        ? 'A partial run is not exported. Finish or re-run its topics.' : undefined
      const stem = r.id ? `KE-${r.ke_id}-v${r.version}` : `KE-${r.ke_id}`
      // An assessed key event downloads its assessment; any other, its structure.
      const base = r.id ? `/api/ke-eval/${r.id}` : `/api/ke/${encodeURIComponent(r.ke_id)}`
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
          key: r.id || r.ke_id, version: r.id ? `v${r.version}` : '-',
          code: r.code || r.public_id || `KE-${r.ke_id}`,
          chips: <Chip text={assessmentLabel(r)} />,
          statusText: assessmentLabel(r),
          detail: part === '-' ? '' : `in ${part}`,
          date: r.created_at ?? '',
          actions: {
            onEdit: !r.id || (isAdmin && projects.length) || r.can_manage
              ? () => setEditing(r) : undefined,
            editTitle: r.id ? undefined : 'See which projects, AOPs and KERs hold this key event',
            open: { ariaLabel: `Open KE ${r.ke_id} in its KE workspace`, onClick: () => navigate('ke', [r.ke_id]),
                    title: 'Open this KE in its KE workspace' },
            pdf: `${base}/report.pdf`,
            txt: { href: r.id ? `${base}/report?format=md` : `${base}/report`, name: `${stem}.txt` },
            log: { href: `${base}/session-log`, name: `${stem}-session-log.txt` },
            zip: { href: `${base}/export.zip`, name: `${stem}.zip` },
            why,
            logWhy: r.id ? '' : undefined,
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
      {editing && !editing.id && (
        <AdminEditModal title={`KE ${editing.ke_id}`} subtitle={editing.title || undefined}
          dirty={false} onSave={() => setEditing(null)} onCancel={() => setEditing(null)}>
          <p style={{ fontSize: 13, color: '#3f464c', lineHeight: 1.6, margin: '0 0 10px' }}>
            This key event has no assessment of its own. It is listed because the items below
            hold it, and it stays available for as long as one of them does.
          </p>
          {([['Projects', (editing.projects ?? []).map((p) => p.name)],
             ['AOPs', (editing.aops ?? []).map((a) => `AOP ${a}`)],
             ['KERs', (editing.kers ?? []).map((k) => `KER ${k}`)]] as const)
            .filter(([, v]) => v.length).map(([k, v]) => (
              <p key={k} style={{ fontSize: 13, margin: '0 0 6px' }}>
                <strong>{k}:</strong> {v.join(', ')}</p>))}
        </AdminEditModal>
      )}
      {editing && editing.id && (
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

/** The left panel's sections of the KE workspace. Export closes the list, as in the KER workspace. */
export const KE_SECTIONS: NavSection[] = [
  { key: 'page', label: 'Key event page', icon: 'page' },
  { key: 'assessment', label: 'Ponder assessment', icon: 'woe' },
  { key: 'methods', label: 'Methods', icon: 'assessment' },
  { key: 'statements', label: 'Evidence', icon: 'bank' },
  { key: 'export', label: 'Export', icon: 'export' },
]
export type KeSection = 'page' | 'assessment' | 'methods' | 'export' | 'statements'

/** What the left panel names: the key event, and the assessment its Edit card opens. */
export interface KeHeader { title: string; subtitle?: string; wikiUrl?: string | null; evalId?: string }

/** The key event's own page, `#/ke/<ke_id>`: looks the row up, then shows it. */
export function KePage({ keId, section = 'page', onHeader }: {
  keId: string
  section?: KeSection
  /** Reports the open key event so the left panel can name it. */
  onHeader?: (h: KeHeader | null) => void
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
  useEffect(() => {
    if (!row) { onHeader?.(null); return }
    onHeader?.({
      title: `KE ${row.ke_id}${row.id ? ` · v${row.version}` : ''}`,
      subtitle: row.title || undefined,
      wikiUrl: aopWikiKeUrl(row.ke_id) || null,
      evalId: row.id || undefined,
    })
  }, [row])  // eslint-disable-line react-hooks/exhaustive-deps
  if (row) return <KeDetailView row={row} section={section} />
  // Two elements, not one whose role changes: a mounted alert is announced, a role added later is not.
  return error
    ? <p key="error" role="alert" style={{ fontSize: 13, color: '#8a2b2b' }}>{error}</p>
    : <p key="loading" role="status" style={{ fontSize: 13, color: MUTED }}>Loading…</p>
}

/** The structure Ponder holds for a key event, when the server sends it. */
interface KeStructure {
  components?: { process?: string; object?: string; action?: string }[]
  stressors?: string[]
  organ_term?: string
  cell_term?: string
  aops?: { aop_id: string; role: string; title?: string; status?: string }[]
}

const NOT_COMPLETED = 'Not completed'

function Block({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section style={card} aria-label={label}>
      <h3 style={{ fontSize: 15, margin: '0 0 8px', color: INK }}>{label}</h3>
      {children ?? <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>{NOT_COMPLETED}</p>}
    </section>
  )
}

const Empty = () => <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>{NOT_COMPLETED}</p>

function KeDetailView({ row, section }: { row: KeRow; section: KeSection }) {
  const [detail, setDetail] = useState<(KeDetail & { structure?: KeStructure }) | null>(null)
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
  const text = (k: string) => detail?.fields?.[k]?.text?.trim() || ''
  const prose = (k: string): ReactNode => {
    const f = detail?.fields?.[k]
    return f?.text?.trim()
      ? <><p style={{ fontSize: 13.5, lineHeight: 1.6, margin: '3px 0' }}>{f.text}</p>
          <div style={{ fontSize: 12, color: MUTED }}>{f.label}</div></>
      : <Empty />
  }
  const st = detail?.structure
  const organ = st?.organ_term || row.organ_term
  const cell = st?.cell_term || row.cell_term
  const ratings = Object.entries(row.ratings ?? {})
  const wikiUrl = aopWikiKeUrl(row.ke_id)
  const stem = `KE-${row.ke_id}-v${row.version}`
  const base = `/api/ke-eval/${encodeURIComponent(row.id)}`
  const exportItems = standardExportItems({
    base, stem, txtHref: `${base}/report?format=md`, logHref: `${base}/session-log`,
  })
  const list = (items: string[]) => items.length
    ? <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13.5, lineHeight: 1.7 }}>
        {items.map((t) => <li key={t}>{t}</li>)}</ul>
    : <Empty />
  const roles = new Set((st?.aops ?? []).map((a) => a.role))
  const components = (st?.components ?? [])
    .map((c) => ['process', 'object', 'action'].filter((k) => c[k as 'process']).map((k) => `${k}: ${c[k as 'process']}`).join('; '))
    .filter(Boolean)

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <div style={{ fontSize: 12, color: MUTED }}>KE workspace</div>
          <h2 style={{ fontSize: 21, margin: '2px 0 4px', color: INK, letterSpacing: '-0.015em' }}>
            {row.title || `KE ${row.ke_id}`}
          </h2>
        </div>
        {row.id ? (
          <ExportMenu reportHref={`${base}/report.html`}
            items={exportItems} />
        ) : (
          <span style={{ fontSize: 12, color: MUTED }}>No assessment of its own, so nothing to export.</span>
        )}
      </div>
      <p style={{ fontSize: 13, color: MUTED, margin: '0 0 16px', lineHeight: 1.6 }}>
        {wikiUrl ? (
          <a href={wikiUrl} target="_blank" rel="noopener noreferrer">KE {row.ke_id} on AOP-Wiki</a>
        ) : <span>KE {row.ke_id}</span>}
        {wikiUrl ? ' (opens in a new tab)' : ''}. Ponder keeps only the identifier, title and level from
        AOP-Wiki; the rest below is Ponder&apos;s own.
      </p>
      {error && <p role="alert" style={{ color: '#8a2b2b', fontSize: 13 }}>{error}</p>}

      {section === 'page' && (
        <>
          <Block label="Title and short name">
            {row.title || row.short_name ? (
              <p style={{ fontSize: 13.5, margin: 0 }}>{row.title}{row.short_name ? ` (${row.short_name})` : ''}</p>
            ) : <Empty />}
          </Block>
          <Block label="Key event components (process, object, action)">{list(components)}</Block>
          <Block label="AOPs including this key event">
            {(st?.aops?.length ?? 0) > 0
              ? list(st!.aops!.map((a) => `AOP ${a.aop_id} (${a.role}${a.status ? `, ${a.status}` : ''})${a.title ? `: ${a.title}` : ''}`))
              : (row.aops?.length ?? 0) > 0
                ? <p style={{ fontSize: 13.5, margin: 0 }}><AopRefs aops={row.aops ?? []} /></p>
                : <Empty />}
          </Block>
          <Block label="KERs including this key event">
            {(row.kers?.length ?? 0) > 0
              ? <p style={{ fontSize: 13.5, margin: 0 }}><KerRefs kers={row.kers ?? []} /></p>
              : <Empty />}
          </Block>
          <Block label="Stressors">
            {list((st?.stressors ?? []).filter(Boolean))}</Block>
          <Block label="Biological context">
            {row.level || organ || cell ? (
              <dl style={{ display: 'grid', gridTemplateColumns: 'max-content 1fr', gap: '4px 14px', fontSize: 13, margin: 0 }}>
                {([['Level of biological organisation', row.level],
                   ['Organ term', organ], ['Cell term', cell]] as const)
                  .filter(([, v]) => v).map(([k, v]) => (
                    <div key={k} style={{ display: 'contents' }}>
                      <dt style={{ color: MUTED }}>{k}</dt><dd style={{ margin: 0 }}>{v}</dd>
                    </div>))}
              </dl>
            ) : <Empty />}
          </Block>
          <Block label="Taxonomic, life stage and sex applicability">
            {['taxonomic_applicability', 'life_stage_applicability', 'sex_applicability'].some(text)
              ? ['taxonomic_applicability', 'life_stage_applicability', 'sex_applicability'].filter(text).map((k) => (
                <div key={k}><strong style={{ fontSize: 12.5 }}>{label(k)}</strong>{prose(k)}</div>))
              : <Empty />}
          </Block>
          <Block label="Description">{prose('description')}</Block>
          <Block label="How it is measured or detected">
            {prose('how_it_is_measured')}
            <p style={{ fontSize: 12.5, color: MUTED, margin: '6px 0 0' }}>Methods are listed under Methods.</p>
          </Block>
          <Block label="Domain of applicability">{prose('applicability_evidence_call')}</Block>
          {roles.has('MIE') && <Block label="Evidence for chemical initiation">{prose('chemical_initiation')}</Block>}
          {(roles.has('AO') || text('regulatory_significance')) && (
            <Block label="Regulatory significance of the adverse outcome">{prose('regulatory_significance')}</Block>
          )}
          <Block label="References">{prose('references')}</Block>
        </>
      )}

      {section === 'assessment' && (row.id ? (
        <Block label="Ponder assessment">
          <p style={{ fontSize: 13, color: '#3f464c', margin: '0 0 8px' }}>
            Version {row.version}, <Chip text={assessmentLabel(row)} />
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
                    <td style={{ padding: '3px 0' }}>
                      <span style={{ background: toneOf(v).bg, color: toneOf(v).fg, border: `1px solid ${toneOf(v).fg}`,
                                     borderRadius: 999, padding: '1px 8px', fontSize: 12, fontWeight: 600 }}>{v}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Block>
      ) : (
        <Block label="Ponder assessment">
          <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>
            This key event has not been assessed on its own. It is listed because a KER or AOP
            in {(row.projects ?? []).map((p) => p.name).join(', ') || 'a project'} contains it.
          </p>
        </Block>
      ))}

      {section === 'methods' && (
        <Block label="Methods">
          {methods === null ? (
            <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>Loading…</p>
          ) : methods.length === 0 ? (
            <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>No methods recorded for this key event yet.</p>
          ) : (
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13.5, lineHeight: 1.7 }}>
              {methods.map((m) => (
                <li key={m.id}>
                  <a href={hashFor('console', ['methods', m.public_id])}
                     onClick={(e) => { if (isPlainClick(e)) writeStored(ORIGIN_KEY, window.location.hash) }}>{m.title}</a>
                  {' '}<code style={{ fontSize: 12 }}>{m.public_id}</code>
                  {m.study_type ? <span style={{ color: MUTED }}> · {studyTypeLabel(m.study_type)}</span> : null}
                </li>
              ))}
            </ul>
          )}
        </Block>
      )}

      {section === 'export' && (
        <Block label="Export">
          {row.id ? (
            <ExportMenu align="left" reportHref={`${base}/report.html`}
              items={exportItems} />
          ) : <p style={{ fontSize: 13, color: MUTED, margin: 0 }}>This key event has no assessment of its own.</p>}
        </Block>
      )}

      {section === 'statements' && (
        <Block label="Evidence">
          <p style={{ fontSize: 13, color: '#3f464c', margin: 0 }}>
            The statements behind this key event are in the{' '}
            <a href={hashFor('console', ['statements'])}>Evidence</a>.
          </p>
        </Block>
      )}
    </div>
  )
}
