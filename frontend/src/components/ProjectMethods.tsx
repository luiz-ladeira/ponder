/**
 * The Methods section of a project's page: methods under the key events THIS
 * project has assessed, and nothing for any other key event (decision D2).
 *
 * A key event with no method on record is listed as such, so the gap is visible,
 * and the page says how far each key event is covered. A reviewer with curator
 * rights also sees the queue of drafts proposed from the papers (accept, edit,
 * reject); a member with full access can propose methods from an assessment's
 * papers. The export cuts quotes to each paper's licence.
 */
import { studyTypeLabel } from './studyTypes'
import axios from 'axios'
import { useCallback, useEffect, useState } from 'react'
import { apiError } from '../session'
import { OriginBadges } from './CustomMethodForm'
import { AttributionLines, AuthorityBadge } from './MethodsPanel'
import {
  CoverageLabel, CoverageSummary, ExportButtons, ProposalQueue, ProposeMethods,
} from './MethodsCuration'
import type { Coverage, MethodLink, MethodRow } from './methodsData'

const MUTED = '#6b7178'

interface Group {
  ke_id: string
  title: string
  level: string
  methods: (MethodRow & { link: MethodLink })[]
}

export default function ProjectMethods({ projectId, onOpenMethod }: {
  projectId: string
  /** Open a method in the console's Methods tab. */
  onOpenMethod?: (publicId: string) => void
}) {
  const [groups, setGroups] = useState<Group[] | null>(null)
  const [coverage, setCoverage] = useState<Coverage | null>(null)
  const [canCurate, setCanCurate] = useState(false)
  const [version, setVersion] = useState(0)
  const [error, setError] = useState('')
  const base = `/api/catalogue/projects/${encodeURIComponent(projectId)}`

  useEffect(() => {
    axios.get(`${base}/methods`)
      .then((r) => { setGroups(r.data?.key_events ?? []); setError('') })
      .catch((e) => setError(apiError(e, 'The methods could not be loaded.')))
    axios.get(`${base}/coverage`)
      .then((r) => setCoverage(r.data?.totals ? r.data : null))
      .catch(() => setCoverage(null))
  }, [base, version])

  const refresh = useCallback(() => setVersion((v) => v + 1), [])
  const stateOf = (keId: string) => coverage?.key_events.find((k) => k.ke_id === keId)?.state

  return (
    <section style={{ marginTop: 24 }} aria-label="Methods">
      <h3 style={{ fontSize: 15, margin: '0 0 6px' }}>Methods for the key events assessed here</h3>
      {error && <p role="alert" style={{ color: '#8d3621', fontSize: 13 }}>{error}</p>}
      <CoverageSummary data={coverage} />
      <ProposeMethods projectId={projectId} onDone={refresh} />
      <ProposalQueue projectId={projectId} version={version} onDecided={refresh}
                     onAccess={setCanCurate} />
      {groups && groups.length > 0 && <ExportButtons projectId={projectId} canSeeDrafts={canCurate} />}
      {groups && groups.length === 0 && (
        <p style={{ fontSize: 13, color: MUTED }}>
          No key event has been assessed in this project yet, so no methods are listed.
        </p>
      )}
      {(groups ?? []).map((g) => (
        <div key={g.ke_id} data-testid="project-ke-methods" style={{ margin: '10px 0' }}>
          <h4 style={{ fontSize: 13.5, margin: '0 0 4px' }}>
            KE {g.ke_id}{g.title ? ` · ${g.title}` : ''}{g.level ? ` (${g.level})` : ''}{' '}
            {stateOf(g.ke_id) && <CoverageLabel state={stateOf(g.ke_id)!} />}
          </h4>
          {g.methods.length === 0 ? (
            <p style={{ fontSize: 12.5, color: MUTED, margin: 0 }}>No method on record.</p>
          ) : (
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {g.methods.map((m) => (
                <li key={m.id} style={{ marginBottom: 4 }}>
                  {onOpenMethod ? (
                    <button type="button" onClick={() => onOpenMethod(m.public_id)}
                            style={{ border: 'none', background: 'none', padding: 0,
                                     color: '#1f4e79', textDecoration: 'underline',
                                     cursor: 'pointer', fontSize: 13 }}>{m.title}</button>
                  ) : m.title}
                  {' '}<code style={{ fontSize: 12 }}>{m.public_id}</code>{' '}
                  {m.study_type && <span style={{ color: MUTED }}>{studyTypeLabel(m.study_type)} </span>}
                  <AuthorityBadge authority={m.authority} />{' '}<OriginBadges method={m} />
                  {m.attribution && <AttributionLines attribution={m.attribution} />}
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </section>
  )
}
