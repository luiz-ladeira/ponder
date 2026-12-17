/**
 * "Add a method": a method typed by hand, in the Methods tab.
 *
 * What is typed here is the user's own statement. It is labelled "user-entered" and
 * "not reviewed" wherever it appears, it is private until the author says otherwise,
 * and sharing it with the whole platform needs a consent to the contribution licence.
 * The server checks everything again; this form only helps the author get it right.
 */
import axios from 'axios'
import { useEffect, useId, useState } from 'react'
import { apiError } from '../session'
import {
  CONTRIBUTION_LICENCE, SOURCE_KIND_OPTIONS, VALIDATION_OPTIONS, VISIBILITY_LABEL,
  type MethodRow,
} from './methodsData'

const MUTED = '#6b7178'
const control: React.CSSProperties = {
  fontSize: 13, padding: '7px 9px', borderRadius: 8, border: '1px solid #c9ccc6',
  background: 'white', boxSizing: 'border-box', width: '100%',
}
const button: React.CSSProperties = {
  fontSize: 12.5, padding: '5px 11px', borderRadius: 7, border: '1px solid #c9ccc6',
  background: 'white', color: '#3f464c', cursor: 'pointer',
}

interface Project { id: string; name: string; rights?: string }
interface KeRow { ke_id: string; title: string; level: string }

type Visibility = 'private' | 'projects' | 'platform'

function Labelled({ label, hint, children }: {
  label: string; hint?: string
  children: (id: string) => React.ReactNode
}) {
  const id = useId()
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 3, flex: '1 1 220px', minWidth: 0 }}>
      <label htmlFor={id} style={{ fontSize: 12, color: MUTED, fontWeight: 600 }}>{label}</label>
      {children(id)}
      {hint && <span style={{ fontSize: 11.5, color: MUTED }}>{hint}</span>}
    </div>
  )
}

/** The badges that say what a method is and who may see it. */
export function OriginBadges({ method }: { method: MethodRow }) {
  const user = method.origin === 'user_entered'
  const style: React.CSSProperties = {
    display: 'inline-block', padding: '1px 7px', borderRadius: 10, fontSize: 11.5,
    border: '1px solid #e4e5e0', background: '#fbfbfa', marginRight: 4,
  }
  return (
    <span data-testid="origin-badges">
      <span data-testid="visibility-badge" style={style}>
        {VISIBILITY_LABEL[method.visibility || 'catalogue'] || method.visibility}
      </span>
      {user && <span data-testid="user-badge" style={{ ...style, background: '#f8eabe' }}>User-entered</span>}
      {user && (
        <span data-testid="review-badge" style={style}>
          {method.share_state === 'approved' ? 'Reviewed' : 'Not reviewed'}
        </span>
      )}
    </span>
  )
}

export default function CustomMethodForm({ existing, ownKeIds, onSaved, onCancel }: {
  /** The method being edited; empty when adding a new one. */
  existing?: MethodRow
  /** Key events the method is already linked to, when editing. */
  ownKeIds?: string[]
  onSaved: (publicId: string) => void
  onCancel: () => void
}) {
  const editing = Boolean(existing)
  const [projects, setProjects] = useState<Project[]>([])
  const [kes, setKes] = useState<KeRow[]>([])
  const [project, setProject] = useState('')
  const [keFilter, setKeFilter] = useState('')
  const [picked, setPicked] = useState<string[]>(ownKeIds ?? [])
  const [f, setF] = useState({
    title: existing?.title ?? '', description: existing?.description ?? '',
    measurement_principle: existing?.measurement_principle ?? '',
    analyte: existing?.analyte ?? '', sample_matrix: existing?.sample_matrix ?? '',
    test_system: existing?.test_system ?? '',
    limit_of_detection: existing?.limit_of_detection ?? '',
    limit_of_quantification: existing?.limit_of_quantification ?? '',
    controls: existing?.controls ?? '',
    source_kind: existing?.source_kind ?? '', source_doi: existing?.source_doi ?? '',
    source_url: existing?.source_url ?? '', source_basis: existing?.source_basis ?? '',
    validation_state: existing?.validation_state || 'unknown',
  })
  const [visibility, setVisibility] = useState<Visibility>(
    (existing?.visibility as Visibility) && existing?.visibility !== 'catalogue'
      ? (existing?.visibility as Visibility) : 'private')
  const [shareWith, setShareWith] = useState<string[]>([])
  const [consent, setConsent] = useState(Boolean(existing?.licence_consent))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    axios.get('/api/projects')
      .then((r) => {
        const list: Project[] = r.data?.projects ?? []
        setProjects(list)
        setProject((p) => p || list[0]?.id || '')
      })
      .catch(() => setProjects([]))
    axios.get('/api/kes')
      .then((r) => setKes(Array.isArray(r.data) ? r.data : []))
      .catch(() => setKes([]))
  }, [])

  const set = (key: keyof typeof f, value: string) => setF((old) => ({ ...old, [key]: value }))
  const toggle = (list: string[], id: string) =>
    list.includes(id) ? list.filter((x) => x !== id) : [...list, id]
  const shown = kes.filter((k) => !keFilter.trim()
    || `${k.ke_id} ${k.title}`.toLowerCase().includes(keFilter.trim().toLowerCase()))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (!f.title.trim()) return setError('A method needs a name.')
    if (picked.length === 0) return setError('Pick at least one key event the method measures.')
    if (!f.source_kind) return setError('Say where the method comes from, or choose "None stated".')
    if (f.source_kind !== 'none' && !(f.source_doi.trim() || f.source_url.trim() || f.source_basis.trim())) {
      return setError('Give a DOI, a link or a short basis for the method, or choose "None stated".')
    }
    if (visibility === 'projects' && shareWith.length === 0 && existing?.visibility !== 'projects') {
      return setError('Pick the projects to share the method with.')
    }
    if (visibility === 'platform' && !consent) {
      return setError(`Tick the consent line to share with the whole platform under ${CONTRIBUTION_LICENCE}.`)
    }
    if (!editing && !project) return setError('You need a project to enter a method in.')
    const body = { ...f, ke_ids: picked }
    setBusy(true)
    try {
      let publicId = existing?.public_id ?? ''
      let id = existing?.id ?? ''
      if (editing) {
        await axios.patch(`/api/catalogue/custom-methods/${encodeURIComponent(id)}`, body)
      } else {
        const r = await axios.post(
          `/api/catalogue/projects/${encodeURIComponent(project)}/custom-methods`, body)
        publicId = r.data?.method?.public_id ?? ''
        id = r.data?.method?.id ?? ''
      }
      const kept = editing && existing?.visibility === visibility
        && (visibility !== 'projects' || shareWith.length === 0)
      if (id && !kept && (editing || visibility !== 'private')) {
        await axios.post(`/api/catalogue/custom-methods/${encodeURIComponent(id)}/visibility`,
          { visibility, project_ids: visibility === 'projects' ? shareWith : [], consent })
      }
      onSaved(publicId)
    } catch (err) {
      setError(apiError(err, 'The method could not be saved.'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} aria-label={editing ? 'Edit a method' : 'Add a method'} noValidate
          style={{ border: '1px solid #e4e5e0', borderRadius: 10, padding: 14, margin: '10px 0 18px',
                   background: '#fbfbfa' }}>
      <h3 style={{ margin: '0 0 4px', fontSize: 15 }}>{editing ? 'Edit your method' : 'Add a method'}</h3>
      <p style={{ margin: '0 0 12px', fontSize: 12.5, color: MUTED, lineHeight: 1.5 }}>
        What you type is your own statement. It is shown as user-entered and not reviewed
        until a curator checks it, and it is private until you share it.
      </p>
      {error && <div role="alert" style={{ color: '#8d3621', margin: '0 0 10px', fontSize: 13 }}>{error}</div>}

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
        {!editing && (
          <Labelled label="Project to enter it in">
            {(id) => (
              <select id={id} style={control} value={project} onChange={(e) => setProject(e.target.value)}>
                {projects.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
              </select>
            )}
          </Labelled>
        )}
        <Labelled label="Name of the method">
          {(id) => <input id={id} style={control} value={f.title} maxLength={300}
                          onChange={(e) => set('title', e.target.value)} />}
        </Labelled>
        <Labelled label="Description and principle">
          {(id) => <textarea id={id} style={control} rows={2} value={f.description}
                             onChange={(e) => set('description', e.target.value)} />}
        </Labelled>
        <Labelled label="Measurement principle">
          {(id) => <input id={id} style={control} value={f.measurement_principle}
                          onChange={(e) => set('measurement_principle', e.target.value)} />}
        </Labelled>
        <Labelled label="Analyte">
          {(id) => <input id={id} style={control} value={f.analyte}
                          onChange={(e) => set('analyte', e.target.value)} />}
        </Labelled>
        <Labelled label="Sample matrix">
          {(id) => <input id={id} style={control} value={f.sample_matrix}
                          onChange={(e) => set('sample_matrix', e.target.value)} />}
        </Labelled>
        <Labelled label="Test system" hint="Species, cell line or tissue.">
          {(id) => <input id={id} style={control} value={f.test_system}
                          onChange={(e) => set('test_system', e.target.value)} />}
        </Labelled>
        <Labelled label="Limit of detection" hint="As text, with the unit.">
          {(id) => <input id={id} style={control} value={f.limit_of_detection}
                          onChange={(e) => set('limit_of_detection', e.target.value)} />}
        </Labelled>
        <Labelled label="Limit of quantification" hint="As text, with the unit.">
          {(id) => <input id={id} style={control} value={f.limit_of_quantification}
                          onChange={(e) => set('limit_of_quantification', e.target.value)} />}
        </Labelled>
        <Labelled label="Controls">
          {(id) => <input id={id} style={control} value={f.controls}
                          onChange={(e) => set('controls', e.target.value)} />}
        </Labelled>
        <Labelled label="Validation state">
          {(id) => (
            <select id={id} style={control} value={f.validation_state}
                    onChange={(e) => set('validation_state', e.target.value)}>
              {VALIDATION_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          )}
        </Labelled>
      </div>

      <fieldset style={{ margin: '12px 0 0', border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px' }}>
        <legend style={{ fontSize: 12.5, fontWeight: 600 }}>Source of the method</legend>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
          <Labelled label="Source kind">
            {(id) => (
              <select id={id} style={control} value={f.source_kind}
                      onChange={(e) => set('source_kind', e.target.value)}>
                <option value="">Choose…</option>
                {SOURCE_KIND_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            )}
          </Labelled>
          <Labelled label="DOI">
            {(id) => <input id={id} style={control} value={f.source_doi} placeholder="10.xxxx/yyyy"
                            onChange={(e) => set('source_doi', e.target.value)} />}
          </Labelled>
          <Labelled label="Link">
            {(id) => <input id={id} style={control} value={f.source_url} placeholder="https://"
                            onChange={(e) => set('source_url', e.target.value)} />}
          </Labelled>
          <Labelled label="Basis" hint="For example the SOP number or the vendor's protocol name.">
            {(id) => <input id={id} style={control} value={f.source_basis}
                            onChange={(e) => set('source_basis', e.target.value)} />}
          </Labelled>
        </div>
      </fieldset>

      <fieldset style={{ margin: '12px 0 0', border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px' }}>
        <legend style={{ fontSize: 12.5, fontWeight: 600 }}>Key events it measures</legend>
        <input aria-label="Filter key events" style={{ ...control, marginBottom: 6 }} value={keFilter}
               placeholder="Filter by id or title" onChange={(e) => setKeFilter(e.target.value)} />
        <div style={{ maxHeight: 150, overflowY: 'auto', fontSize: 13 }}>
          {kes.length === 0 && (
            <p style={{ margin: 0, color: MUTED }}>
              No key event is available yet. A key event is listed after a project you belong
              to has assessed it.
            </p>
          )}
          {shown.map((k) => (
            <label key={k.ke_id} style={{ display: 'flex', gap: 6, alignItems: 'center', padding: '2px 0' }}>
              <input type="checkbox" checked={picked.includes(k.ke_id)}
                     onChange={() => setPicked((p) => toggle(p, k.ke_id))} />
              KE {k.ke_id}{k.title ? ` · ${k.title}` : ''}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset style={{ margin: '12px 0 0', border: '1px solid #e4e5e0', borderRadius: 8, padding: '8px 12px' }}>
        <legend style={{ fontSize: 12.5, fontWeight: 600 }}>Who can see it</legend>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
          <input type="radio" name="visibility" checked={visibility === 'private'}
                 onChange={() => setVisibility('private')} />
          Private: only you
        </label>
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
          <input type="radio" name="visibility" checked={visibility === 'projects'}
                 onChange={() => setVisibility('projects')} />
          Share with projects
        </label>
        {visibility === 'projects' && (
          <div role="group" aria-label="Projects to share with" style={{ margin: '4px 0 4px 22px', fontSize: 13 }}>
            {projects.map((p) => (
              <label key={p.id} style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                <input type="checkbox" checked={shareWith.includes(p.id)}
                       onChange={() => setShareWith((s) => toggle(s, p.id))} />
                {p.name}
              </label>
            ))}
          </div>
        )}
        <label style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 13 }}>
          <input type="radio" name="visibility" checked={visibility === 'platform'}
                 onChange={() => setVisibility('platform')} />
          Whole platform: every approved user and project can see it
        </label>
        {visibility === 'platform' && (
          <label style={{ display: 'flex', gap: 6, alignItems: 'flex-start', margin: '4px 0 4px 22px',
                          fontSize: 12.5, lineHeight: 1.5 }}>
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            I agree that the text of this method is shared under {CONTRIBUTION_LICENCE}, and that
            other users will see it as user-entered and not reviewed.
          </label>
        )}
      </fieldset>

      <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
        <button type="submit" style={{ ...button, background: '#3f464c', color: 'white' }} disabled={busy}>
          {busy ? 'Saving…' : editing ? 'Save changes' : 'Add method'}
        </button>
        <button type="button" style={button} onClick={onCancel}>Cancel</button>
      </div>
    </form>
  )
}
