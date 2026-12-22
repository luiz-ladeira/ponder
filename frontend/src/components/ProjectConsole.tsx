/**
 * The project console: one project's own page, at #/project/<id>. It is shown
 * in the console's main area, so the console's left panel stays on screen.
 *
 * Everything on it comes from `GET /projects/{id}/summary`. The server decides
 * what the caller may do and says so per row in `actions`; this page draws a
 * button for each action it knows and disables the ones the row does not
 * list, with the reason as its tooltip. It never works a right out itself.
 */
import BackLabel from './BackLabel'
import axios from 'axios'
import { Fragment, useCallback, useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { apiError, type SessionState } from '../session'
import { navigate } from '../useHashRoute'
import { aopReportHref } from '../aop/api'
import RatingMark from '../design/RatingMark'
import { ratingState } from '../design/ratingState'
import AopEditPanel, { type AuthoredEntity } from './aop/AopEditPanel'
import { Card, Empty, Heading, MUTED, btn, cell, primaryBtn, th } from './Console'
import ExportMenu, { standardExportItems } from './ExportMenu'
import ProjectExportButton from './ProjectExportButton'
import ProjectMethods from './ProjectMethods'
import { VisibilityBadge, VisibilityControl, type ProjectVisibility } from './ProjectAopControls'
import SidePanel from './SidePanel'

export interface SummaryRow {
  id: string
  ponder_id: string
  origin: 'aopwiki' | 'ponder'
  title: string
  visibility: ProjectVisibility
  own_visibility: string
  rating: string | null
  last_run: string | null
  blockers: string[]
  actions: string[]
  from_kers?: { evaluation_id: string; ker_id: string }[]
  n_kers?: number
  n_done?: number
}

export interface Summary {
  project: { id: string; public_id: string; name: string; description: string;
             visibility: ProjectVisibility; owner_id: string | null }
  rights: string | null
  is_owner: boolean
  capabilities: string[]
  /** False while sharing outside the project is switched off (QL-1). */
  sharing_enabled?: boolean
  aops: SummaryRow[]
  kers: SummaryRow[]
  kes: SummaryRow[]
}

type Kind = 'aop' | 'ker' | 'ke'
type Act = 'run' | 'open' | 'edit' | 'share'

/** Only used to word a tooltip; whether to enable is `row.actions`. */
const CAP: Record<string, string> = {
  run: 'assess', open: 'read', edit: 'assess',
  export: 'export', share: 'administer',
}

const ORIGIN_LABEL = { aopwiki: 'AOP-Wiki', ponder: 'Ponder custom', legacy: 'Legacy custom' }

export function originOf(row: SummaryRow): keyof typeof ORIGIN_LABEL {
  if (row.origin === 'aopwiki') return 'aopwiki'
  return /^(custom-ke:|custom:|user:)/.test(row.ponder_id) ? 'legacy' : 'ponder'
}

const chip: CSSProperties = { display: 'inline-block', padding: '1px 8px', borderRadius: 10,
  border: '1px solid #e4e5e0', background: '#fbfbfa', fontSize: 12, color: '#3f464c' }
const mono: CSSProperties = { fontFamily: 'ui-monospace, monospace' }
/** A button that is off says so by look as well as by `disabled`. */
const look = (base: CSSProperties, off: boolean): CSSProperties =>
  off ? { ...base, opacity: 0.5, cursor: 'not-allowed' } : base
const srOnly: CSSProperties = { position: 'absolute', width: 1, height: 1, overflow: 'hidden',
  clip: 'rect(0 0 0 0)', whiteSpace: 'nowrap' }
const count = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

export default function ProjectConsole({ projectId, session, onBack, onSettings, onNewKer,
  onAssembleAop, onOpenAop, onOpenEvaluation, onOpenMethod }: {
  projectId?: string
  session: SessionState
  onBack: () => void
  onSettings: (projectId: string) => void
  onNewKer: () => void
  onAssembleAop: () => void
  /** Open an AOP evaluation in the AOP workspace. */
  onOpenAop: (aopEvalId: string) => void
  onOpenEvaluation: (evalId: string) => void
  /** Open a method in the console's Methods tab. */
  onOpenMethod?: (publicId: string) => void
}) {
  const [data, setData] = useState<Summary | null>(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [editing, setEditing] = useState<AuthoredEntity | null>(null)

  // The project being shown now: a late reply for another one is dropped.
  const shownId = useRef(projectId)

  const load = useCallback(() => {
    if (!projectId) return
    const current = () => shownId.current === projectId
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/summary`)
      .then((r) => { if (current()) { setData(r.data); setError('') } })
      .catch((e) => { if (current()) setError(apiError(e, 'This project could not be opened.')) })
  }, [projectId])

  // Declared before the load effect so the id is set when load runs.
  useEffect(() => {
    shownId.current = projectId
    setData(null)
    setError('')
    return () => { shownId.current = undefined }
  }, [projectId])

  useEffect(() => { load() }, [load])
  // Keep the request header (X-Ponder-Project) on the project being looked at.
  useEffect(() => {
    if (projectId && session.projects.some((p) => p.id === projectId)
        && session.activeProject?.id !== projectId) session.setProject(projectId)
  }, [projectId, session])

  const crumb = (
    <button onClick={onBack} style={{ ...btn, marginBottom: 14 }}><BackLabel text="← Projects" /></button>
  )

  if (!data) {
    return (
      <>
        {crumb}
        {error ? (
          <Card>
            <div role="alert" style={{ color: '#8d3621', fontSize: 13.5, marginBottom: 10 }}>{error}</div>
            <button style={btn} onClick={() => { setError(''); load() }}>Try again</button>
          </Card>
        ) : (
          <Card><div role="status" style={{ fontSize: 13.5, color: MUTED }}>Loading the project…</div></Card>
        )}
      </>
    )
  }

  const { project, capabilities } = data
  const member = data.rights !== null
  const demo = project.visibility === 'public' && !member
  const may = (c: string) => capabilities.includes(c)
  const sharing = data.sharing_enabled !== false
  const missing = [may('assess') ? '' : 'assessing', may('export') ? '' : 'exporting'].filter(Boolean)
  const assessTip = may('assess') ? undefined : 'Needs assessment rights in this project.'

  async function patch(path: string, level: string) {
    setSaving(true)
    try { await axios.patch(path, { visibility: level }); load() } catch (e) { setError(apiError(e)) }
    finally { setSaving(false) }
  }

  /** The route that changes this row's own level; null when it has none. */
  const shareTarget = (kind: Kind, row: SummaryRow): string | null => {
    const id = encodeURIComponent(row.id)
    if (kind === 'aop') return `/api/aop/${id}/visibility`
    // A custom KE or KER keeps its level on the authored item, which the
    // Ponder id names; an AOP-Wiki one is shared through its assessment.
    if (row.origin === 'ponder') return `/api/authored/${kind}/${encodeURIComponent(row.ponder_id)}/visibility`
    if (kind === 'ker') return `/api/evaluation/${id}/visibility`
    return row.id === row.ponder_id ? null : `/api/ke-eval/${id}/visibility`  // else read through its KERs
  }

  const evalOf = (kind: Kind, row: SummaryRow) =>
    kind === 'ke' ? row.from_kers?.[0]?.evaluation_id : row.id

  async function startEdit(kind: Kind, row: SummaryRow) {
    if (kind === 'aop') return onOpenAop(row.id)    // the workspace edits an AOP's structure
    try {
      const r = await axios.get(`/api/authored/${kind}/${encodeURIComponent(row.ponder_id)}`)
      setEditing(r.data)
    } catch (e) { setError(apiError(e)) }
  }

  async function act(name: Act, kind: Kind, row: SummaryRow) {
    // A KE opens its own workspace, never one of the KERs it belongs to.
    if (kind === 'ke' && name === 'open') return navigate('ke', [row.ponder_id])
    const ev = evalOf(kind, row)
    switch (name) {
      case 'run': return kind === 'aop' ? onOpenAop(row.id) : onNewKer()
      case 'open':
        return kind === 'aop' ? onOpenAop(row.id) : ev ? onOpenEvaluation(ev) : undefined
      case 'edit': return startEdit(kind, row)
      case 'share': {
        const path = shareTarget(kind, row)
        if (path) await patch(path, row.visibility === 'platform' ? 'private' : 'platform')
      }
    }
  }

  /** Why a button is off, or undefined when it is on. */
  function reason(name: string, kind: Kind, row: SummaryRow): string | undefined {
    // A KER with no assessment has nothing to open, whatever the list says.
    if (name === 'open' && kind === 'ker' && !evalOf(kind, row)) return 'Not available yet: run an assessment first.'
    if (row.actions.includes(name)) {
      if (name !== 'share') return undefined
      if (row.visibility === 'public') return 'A tool administrator changes a public item.'
      return shareTarget(kind, row) ? undefined : 'Shared through the KER assessments it comes from.'
    }
    if (!may(CAP[name])) return `Needs ${CAP[name]} rights in this project.`
    if (name === 'edit') return 'Only Ponder custom items can be edited here.'
    if (name === 'run') return 'Not available for this item.'
    return 'Not available yet: run an assessment first.'
  }

  const button = (name: Act, label: string, kind: Kind, row: SummaryRow) => {
    const why = reason(name, kind, row)
    const whyId = why ? whyIdOf(name, kind, row) : undefined
    return (
      <Fragment key={name}>
        <button disabled={!!why || (name === 'share' && saving)} title={why}
          aria-label={`${label} ${row.ponder_id}`} aria-describedby={whyId}
          onClick={() => void act(name, kind, row)}
          style={look({ ...btn, fontSize: 12, padding: '5px 9px' }, !!why)}>{label}</button>
        {why && <span id={whyId} style={srOnly}>{why}</span>}
      </Fragment>
    )
  }

  /** The id of the line that says why an action on this row is off; `title` alone reaches no keyboard or touch user. */
  const whyIdOf = (name: string, kind: Kind, row: SummaryRow) =>
    `why-${name}-${kind}-${row.id}-${row.ponder_id}`.replace(/\s/g, '_')

  function exportCell(kind: Kind, row: SummaryRow): ReactNode {
    const why = reason('export', kind, row)
    const ev = evalOf(kind, row)
    const items = kind === 'aop'
      ? standardExportItems({
          base: `/api/aop/${encodeURIComponent(row.id)}`, stem: `AOP-${row.ponder_id}`,
          txtHref: aopReportHref(row.id, 'md'),
          logHref: `/api/aop/${encodeURIComponent(row.id)}/session-log` })
      : ev ? standardExportItems({
          base: `/api/evaluation/${encodeURIComponent(ev)}`,
          stem: `${kind.toUpperCase()}-${row.ponder_id}`,
          txtHref: `/api/evaluation/${encodeURIComponent(ev)}/report`,
          logHref: `/api/evaluation/${encodeURIComponent(ev)}/session-log` })
      : []
    if (why || items.length === 0) {
      const text = why || 'Nothing to export yet.'
      const whyId = whyIdOf('export', kind, row)
      return <>
        <button disabled title={text} aria-label={`Export ${row.ponder_id}`} aria-describedby={whyId}
          style={look({ ...btn, fontSize: 12, padding: '5px 9px' }, true)}>Export</button>
        <span id={whyId} style={srOnly}>{text}</span>
      </>
    }
    return <ExportMenu items={items}
      reportHref={`/api/${kind === 'aop' ? 'aop' : 'evaluation'}/${encodeURIComponent(kind === 'aop' ? row.id : ev!)}/report.html`} />
  }

  const section = (title: string, kind: Kind, rows: SummaryRow[], emptyHint: string) => (
    <Card title={`${title} (${rows.length})`}>
      {rows.length === 0 ? (
        <Empty text={`None in this project yet.${may('assess') ? ` ${emptyHint}` : ''}`} />
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table aria-label={`${title} (${rows.length})`} style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>
              <th scope="col" style={th}>Item</th><th scope="col" style={th}>Origin</th>
              <th scope="col" style={th}>Sharing</th>
              <th scope="col" style={th}>Rating</th><th scope="col" style={th}>Last run</th>
              <th scope="col" style={th}><span style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden',
                clip: 'rect(0 0 0 0)' }}>Actions</span></th>
            </tr></thead>
            <tbody>
              {rows.map((row) => (
                <tr key={`${row.id}:${row.ponder_id}`} data-testid={`row-${kind}`}>
                  <th scope="row" style={{ ...cell, textAlign: 'left', fontWeight: 'normal' }}>
                    <span data-testid="ponder-id" style={{ ...chip, ...mono }}>{row.ponder_id}</span>{' '}
                    {row.title}
                    {row.blockers.length > 0 && (
                      <span style={{ display: 'block', fontSize: 12, color: MUTED, marginTop: 3 }}>
                        {row.blockers.join(' ')}</span>
                    )}
                  </th>
                  <td style={cell}><span data-testid="origin-badge" style={chip}>{ORIGIN_LABEL[originOf(row)]}</span></td>
                  <td style={cell}><span data-testid="level-badge" data-level={row.visibility} style={chip}>
                    {row.visibility[0].toUpperCase() + row.visibility.slice(1)}</span></td>
                  <td style={cell}>
                    {row.rating
                      ? <span data-testid="rating-pill"><RatingMark state={ratingState(row.rating)} word={row.rating} /></span>
                      : <span style={{ color: MUTED }}>Not rated</span>}
                  </td>
                  <td style={{ ...cell, whiteSpace: 'nowrap' }}>
                    {row.last_run ? new Date(row.last_run).toLocaleDateString() : '—'}</td>
                  <td style={cell}>
                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
                      {kind !== 'ke' && !row.actions.includes('reassess')
                        && button('run', 'Run assessment', kind, row)}
                      {button('open', 'Open', kind, row)}
                      {row.origin === 'ponder' && button('edit', 'Edit info', kind, row)}
                      {exportCell(kind, row)}
                      {sharing && button('share', row.visibility === 'platform' ? 'Make private' : 'Share on platform', kind, row)}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )

  return (
    <>
      {crumb}
      {error && (
        <div role="alert" style={{ background: '#f3d0c3', border: '1px solid #f3cdbd', color: '#8d3621',
          borderRadius: 8, padding: '10px 13px', fontSize: 13, marginBottom: 14 }}>{error}</div>
      )}
      {demo && (
        <div role="note" data-testid="demo-banner" style={{ background: '#f8eabe', padding: '10px 13px',
          borderRadius: 8, marginBottom: 14, fontSize: 13 }}>
          This is a public demo project. It is read-only and anonymised.
        </div>
      )}
      <div role="status" style={srOnly}>{saving ? 'Saving…' : ''}</div>
      <Heading title={project.name} sub={project.description} />

      <Card>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          {project.public_id && <span style={{ ...chip, ...mono }}>{project.public_id}</span>}
          {data.is_owner && <span style={chip}>You own this project</span>}
          {data.rights && <span style={chip}>Your role: {data.rights.replace('_', ' ')}</span>}
          <VisibilityBadge level={project.visibility} />
        </div>
        <p style={{ fontSize: 13, color: MUTED, margin: '10px 0 0' }}>
          {count(data.aops.length, 'AOP')}, {count(data.kers.length, 'KER')}, {count(data.kes.length, 'KE')}
        </p>
        {member && missing.length > 0 && (
          <p style={{ fontSize: 13, color: MUTED, margin: '10px 0 0' }}>
            Your role is {data.rights?.replace('_', ' ')}: {missing.join(' and ')} need more rights.
          </p>
        )}
        <p style={{ fontSize: 12.5, color: MUTED, margin: '6px 0 0' }}>
          A greyed-out action is not available for that item yet, for instance
          because no assessment has been run on it.
        </p>
        {(member || data.is_owner || session.isAdmin) && (
          <div style={{ display: 'flex', gap: 8, marginTop: 14, flexWrap: 'wrap', alignItems: 'center' }}>
            {member && (
              <>
                <button disabled={!may('assess')} title={assessTip} onClick={onNewKer}
                  style={look(primaryBtn, !may('assess'))}>New KER assessment</button>
                <button disabled={!may('assess')} title={assessTip} onClick={onAssembleAop}
                  style={look(btn, !may('assess'))}>New AOP assessment</button>
                <ProjectExportButton projectId={project.id} name={project.name} style={btn}
                  disabledReason={may('export') ? undefined : 'Needs export rights in this project.'} />
              </>
            )}
            {(data.is_owner || session.isAdmin) && (
              <button style={btn} onClick={() => onSettings(project.id)}>Project settings</button>
            )}
          </div>
        )}
      </Card>

      {may('administer') && sharing && (
        <Card title="Sharing" note="Who may read this project. Items can be set more narrowly below.">
          <VisibilityControl scope="project" level={project.visibility} isAdmin={session.isAdmin}
            onChange={(level) => void patch(`/api/projects/${encodeURIComponent(project.id)}/visibility`, level)} />
        </Card>
      )}

      {section('AOPs', 'aop', data.aops, 'Use New AOP assessment above.')}
      {section('KERs', 'ker', data.kers, 'Use New KER assessment above.')}
      {section('KEs', 'ke', data.kes, 'Key events appear once a KER assessment or an AOP uses them.')}
      <Card><ProjectMethods projectId={project.id} onOpenMethod={onOpenMethod} /></Card>

      {editing && (
        <AopEditPanel entity={editing} panel={SidePanel} author={session.user?.name}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); load() }} />
      )}
    </>
  )
}
