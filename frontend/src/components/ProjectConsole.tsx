/**
 * The project console: one project's own page, at #/project/<id>.
 *
 * Everything on it comes from `GET /projects/{id}/summary`. The server decides
 * what the caller may do and says so per row in `actions`; this page draws a
 * button for each action it knows and disables the ones the row does not
 * list, with the reason as its tooltip. It never works a right out itself.
 */
import axios from 'axios'
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { apiError, type SessionState } from '../session'
import { aopReportHref, aopWikiZipHref } from '../aop/api'
import AnnotationDrawer, { type ItemKind } from './AnnotationDrawer'
import AopEditPanel, { type AuthoredEntity } from './aop/AopEditPanel'
import ExportMenu from './ExportMenu'
import ProjectExportButton from './ProjectExportButton'
import ProjectMethods from './ProjectMethods'
import { VisibilityBadge, VisibilityControl, type ProjectVisibility } from './ProjectAopControls'
import SidePanel from './SidePanel'

const MUTED = '#6b7178'
const RULE = '#e4e5e0'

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
             start_mode: string | null; visibility: ProjectVisibility; owner_id: string | null }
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
type Act = 'run' | 'reassess' | 'review' | 'annotate' | 'visualise' | 'edit' | 'share'

/** Only used to word a tooltip; whether to enable is `row.actions`. */
const CAP: Record<string, string> = {
  run: 'assess', reassess: 'assess', review: 'validate', annotate: 'validate',
  visualise: 'read', edit: 'assess', export: 'export', share: 'administer',
}

const ORIGIN_LABEL = { aopwiki: 'AOP-Wiki', ponder: 'Ponder custom', legacy: 'Legacy custom' }

export function originOf(row: SummaryRow): keyof typeof ORIGIN_LABEL {
  if (row.origin === 'aopwiki') return 'aopwiki'
  return /^(custom-ke:|custom:|user:)/.test(row.ponder_id) ? 'legacy' : 'ponder'
}

const chip = { display: 'inline-block', padding: '1px 7px', borderRadius: 10,
  border: `1px solid ${RULE}`, background: '#fbfbfa', fontSize: 11.5 } as const

export default function ProjectConsole({ projectId, session, onBack, onSettings, onNewKer,
  onAssembleAop, onOpenAop, onOpenEvaluation, onJob, onOpenMethod, beforeStart }: {
  projectId?: string
  session: SessionState
  onBack: () => void
  onSettings: (projectId: string) => void
  onNewKer: () => void
  onAssembleAop: () => void
  /** Open an AOP evaluation in the AOP workspace. */
  onOpenAop: (aopEvalId: string) => void
  onOpenEvaluation: (evalId: string) => void
  onJob: (jobId: string) => void
  /** Open a method in the console's Methods tab. */
  onOpenMethod?: (publicId: string) => void
  /** Gate for starting a model run: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [data, setData] = useState<Summary | null>(null)
  const [error, setError] = useState('')
  const [annotating, setAnnotating] = useState<{ kind: Kind; row: SummaryRow } | null>(null)
  const [editing, setEditing] = useState<AuthoredEntity | null>(null)

  const load = useCallback(() => {
    if (!projectId) return
    axios.get(`/api/projects/${encodeURIComponent(projectId)}/summary`)
      .then((r) => { setData(r.data); setError('') })
      .catch((e) => setError(apiError(e, 'This project could not be opened.')))
  }, [projectId])

  useEffect(() => { load() }, [load])
  // Keep the request header (X-Ponder-Project) on the project being looked at.
  useEffect(() => {
    if (projectId && session.projects.some((p) => p.id === projectId)
        && session.activeProject?.id !== projectId) session.setProject(projectId)
  }, [projectId, session])

  const back = (
    <button onClick={onBack} style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6,
      background: 'transparent', border: '1px solid #c9ccc6', cursor: 'pointer' }}>← Projects</button>
  )
  if (!data) {
    return <div style={{ padding: 24 }}>{back}
      <p role={error ? 'alert' : undefined}>{error || 'Loading…'}</p></div>
  }

  const { project, capabilities } = data
  const member = data.rights !== null
  const demo = project.visibility === 'public' && !member
  const may = (c: string) => capabilities.includes(c)
  const sharing = data.sharing_enabled !== false

  async function patch(path: string, level: string) {
    try { await axios.patch(path, { visibility: level }); load() } catch (e) { setError(apiError(e)) }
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
    const ev = evalOf(kind, row)
    switch (name) {
      case 'run': return kind === 'aop' ? onOpenAop(row.id) : onNewKer()
      case 'reassess':
        if (kind === 'aop') return onOpenAop(row.id)   // the workspace re-derives it
        return (beforeStart ?? ((go) => go()))(async () => {
          try {
            const r = await axios.post(`/api/evaluation/${encodeURIComponent(row.id)}/reassess`)
            onJob(String(r.data?.job_id))
          } catch (e) { setError(apiError(e)) }
        })
      case 'review': case 'visualise':
        return kind === 'aop' ? onOpenAop(row.id) : ev ? onOpenEvaluation(ev) : undefined
      case 'annotate': return setAnnotating({ kind, row })
      case 'edit': return startEdit(kind, row)
      case 'share': {
        const path = shareTarget(kind, row)
        if (path) await patch(path, row.visibility === 'platform' ? 'private' : 'platform')
      }
    }
  }

  /** Why a button is off, or undefined when it is on. */
  function reason(name: string, kind: Kind, row: SummaryRow): string | undefined {
    if (row.actions.includes(name)) {
      if (name !== 'share') return undefined
      if (row.visibility === 'public') return 'A tool administrator changes a public item.'
      return shareTarget(kind, row) ? undefined : 'Shared through the KER assessments it comes from.'
    }
    if (!may(CAP[name])) return `Needs ${CAP[name]} rights in this project.`
    if (name === 'edit') return 'Only Ponder custom items can be edited here.'
    return 'Not available yet: run an assessment first.'
  }

  const btn = (name: Act, label: string, kind: Kind, row: SummaryRow) => {
    const why = reason(name, kind, row)
    return (
      <button key={name} disabled={!!why} title={why} onClick={() => void act(name, kind, row)}
        style={{ fontSize: 11.5, marginRight: 4 }}>{label}</button>
    )
  }

  function exportCell(kind: Kind, row: SummaryRow): ReactNode {
    const why = reason('export', kind, row)
    const ev = evalOf(kind, row)
    const items = kind === 'aop'
      ? [{ id: 'md', href: aopReportHref(row.id, 'md'), download: `AOP-${row.ponder_id}-report.md`,
           title: 'Report (Markdown)', note: 'Every block in reading order.' },
         { id: 'html', href: aopReportHref(row.id, 'html'), blank: true,
           title: 'Report (HTML, print to PDF)', note: 'Laid out for reading and printing.' },
         { id: 'zip', href: aopWikiZipHref(row.id), download: `ponder-aop-${row.ponder_id}.zip`,
           title: 'Submission proposal (.zip)', note: 'Page, AOP-Wiki XML and provenance.' }]
      : ev ? [{ id: 'md', href: `/api/evaluation/${encodeURIComponent(ev)}/report`,
                download: `${row.ponder_id}-report.md`, title: 'Report (Markdown)', note: 'The assessment as text.' },
              { id: 'html', href: `/api/evaluation/${encodeURIComponent(ev)}/report.html`, blank: true,
                title: 'Report (HTML, print to PDF)', note: 'Laid out for reading and printing.' }]
      : []
    if (why || items.length === 0) {
      return <button disabled title={why || 'Nothing to export yet.'}
        style={{ fontSize: 11.5, marginRight: 4 }}>Export</button>
    }
    return <ExportMenu items={items} />
  }

  const table = (title: string, kind: Kind, rows: SummaryRow[]) => (
    <section style={{ marginTop: 24 }} aria-label={title}>
      <h3 style={{ fontSize: 15, margin: '0 0 6px' }}>{title} ({rows.length})</h3>
      {rows.length === 0 ? <p style={{ fontSize: 13, color: MUTED }}>None in this project yet.</p> : (
        <table style={{ width: '100%', fontSize: 12.5, borderCollapse: 'collapse' }}>
          <thead><tr style={{ textAlign: 'left', color: MUTED }}>
            <th>Id</th><th>Title</th><th>Origin</th><th>Sharing</th><th>Rating</th>
            <th>Last run</th><th>Blockers</th><th>Actions</th>
          </tr></thead>
          <tbody>
            {rows.map((row) => (
              <tr key={`${row.id}:${row.ponder_id}`} data-testid={`row-${kind}`}
                style={{ borderTop: `1px solid ${RULE}`, verticalAlign: 'top' }}>
                <td><span data-testid="ponder-id" style={{ ...chip, fontFamily: 'ui-monospace, monospace' }}>
                  {row.ponder_id}</span></td>
                <td>{row.title}</td>
                <td><span data-testid="origin-badge" style={chip}>{ORIGIN_LABEL[originOf(row)]}</span></td>
                <td><span data-testid="level-badge" data-level={row.visibility} style={chip}>
                  {row.visibility[0].toUpperCase() + row.visibility.slice(1)}</span></td>
                <td>{row.rating ? <span data-testid="rating-pill" style={chip}>{row.rating}</span> : '—'}</td>
                <td>{row.last_run ? new Date(row.last_run).toLocaleDateString() : '—'}</td>
                <td>{row.blockers.join(' ')}</td>
                <td style={{ whiteSpace: 'nowrap' }}>
                  {kind !== 'ke' && (row.actions.includes('run')
                    ? btn('run', 'Run assessment', kind, row) : btn('reassess', 'Reassess', kind, row))}
                  {kind !== 'ke' && btn('review', 'Review', kind, row)}
                  {btn('annotate', 'Annotate', kind, row)}
                  {btn('visualise', 'Visualise', kind, row)}
                  {row.origin === 'ponder' && btn('edit', 'Edit info', kind, row)}
                  {exportCell(kind, row)}
                  {sharing && btn('share', row.visibility === 'platform' ? 'Make private' : 'Share on platform', kind, row)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )

  const assessTip = may('assess') ? undefined : 'Needs assessment rights in this project.'
  return (
    <div style={{ padding: 24 }}>
      {back}
      {error && <div role="alert" style={{ color: '#8d3621', margin: '8px 0' }}>{error}</div>}
      {demo && (
        <div role="note" data-testid="demo-banner" style={{ background: '#f8eabe', padding: '8px 12px',
          borderRadius: 6, margin: '12px 0', fontSize: 13 }}>
          This is a public demo project. It is read-only and anonymised.
        </div>
      )}
      <header style={{ margin: '14px 0' }}>
        <h2 style={{ margin: 0 }}>{project.name}</h2>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', marginTop: 6, fontSize: 12.5 }}>
          {project.public_id && <span style={{ ...chip, fontFamily: 'ui-monospace, monospace' }}>{project.public_id}</span>}
          {data.is_owner && <span style={chip}>You own this project</span>}
          {data.rights && <span style={chip}>Your role: {data.rights.replace('_', ' ')}</span>}
          {project.start_mode && <span style={chip}>Started as {project.start_mode.toUpperCase()} project</span>}
          <VisibilityBadge level={project.visibility} />
          {(data.is_owner || session.isAdmin) && (
            <button onClick={() => onSettings(project.id)}>Project settings</button>
          )}
        </div>
        {project.description && <p style={{ fontSize: 13, color: MUTED }}>{project.description}</p>}
        {may('administer') && sharing && (
          <div style={{ margin: '10px 0' }}>
            <VisibilityControl scope="project" level={project.visibility} isAdmin={session.isAdmin}
              onChange={(level) => void patch(`/api/projects/${encodeURIComponent(project.id)}/visibility`, level)} />
          </div>
        )}
        {member && (
          <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
            <button disabled={!may('assess')} title={assessTip} onClick={onNewKer}>New KER assessment</button>
            <button disabled={!may('assess')} title={assessTip} onClick={onAssembleAop}>Assemble an AOP</button>
            <ProjectExportButton projectId={project.id} name={project.name}
              disabledReason={may('export') ? undefined : 'Needs export rights in this project.'} />
          </div>
        )}
      </header>

      {table('AOPs', 'aop', data.aops)}
      {table('KERs', 'ker', data.kers)}
      {table('KEs', 'ke', data.kes)}
      <ProjectMethods projectId={project.id} onOpenMethod={onOpenMethod} />

      {annotating && (
        <AnnotationDrawer projectId={project.id} kind={annotating.kind as ItemKind}
          ponderId={annotating.row.ponder_id} evalId={annotating.row.id}
          title={annotating.row.title || annotating.row.ponder_id}
          canOverride={annotating.row.actions.includes('override')}
          onClose={() => setAnnotating(null)} onChanged={load} />
      )}
      {editing && (
        <AopEditPanel entity={editing} panel={SidePanel} author={session.user?.name}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); load() }} />
      )}
    </div>
  )
}
