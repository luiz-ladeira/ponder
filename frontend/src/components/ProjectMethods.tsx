/**
 * The Methods section of a project's page: methods under the key events THIS
 * project has assessed, and nothing for any other key event (decision D2).
 *
 * A key event with no method on record is listed as such, so the gap is visible.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError } from '../session'
import { AttributionLines, AuthorityBadge } from './MethodsPanel'
import type { MethodLink, MethodRow } from './methodsData'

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
  const [error, setError] = useState('')

  useEffect(() => {
    axios.get(`/api/catalogue/projects/${encodeURIComponent(projectId)}/methods`)
      .then((r) => { setGroups(r.data?.key_events ?? []); setError('') })
      .catch((e) => setError(apiError(e, 'The methods could not be loaded.')))
  }, [projectId])

  return (
    <section style={{ marginTop: 24 }} aria-label="Methods">
      <h3 style={{ fontSize: 15, margin: '0 0 6px' }}>Methods for the key events assessed here</h3>
      {error && <p role="alert" style={{ color: '#8d3621', fontSize: 13 }}>{error}</p>}
      {groups && groups.length === 0 && (
        <p style={{ fontSize: 13, color: MUTED }}>
          No key event has been assessed in this project yet, so no methods are listed.
        </p>
      )}
      {(groups ?? []).map((g) => (
        <div key={g.ke_id} data-testid="project-ke-methods" style={{ margin: '10px 0' }}>
          <h4 style={{ fontSize: 13.5, margin: '0 0 4px' }}>
            KE {g.ke_id}{g.title ? ` · ${g.title}` : ''}{g.level ? ` (${g.level})` : ''}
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
                  <AuthorityBadge authority={m.authority} />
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
