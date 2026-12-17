/**
 * Edit dialog for a project, opened from its card in the console.
 *
 * It edits what the server already lets the owner or a tool administrator
 * change: name, description, what the project started as, who may read it
 * (`PATCH /projects/{id}` and `/visibility`) and who owns it (`transfer-owner`).
 * A tool administrator may also delete it, through the dialog's two-step
 * remove. Membership and rights stay in the card's member table.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError, type Project } from '../session'
import AdminEditModal from './AdminEditModal'
import { LEVEL_LABEL, type ProjectVisibility } from './ProjectAopControls'

const MUTED = '#6b7178'
const box: React.CSSProperties = {
  display: 'block', width: '100%', boxSizing: 'border-box', fontSize: 13,
  padding: '7px 9px', borderRadius: 8, border: '1px solid #c9ccc6', background: 'white',
}
const label: React.CSSProperties = {
  display: 'block', fontSize: 12, fontWeight: 600, color: MUTED, margin: '12px 0 4px',
}

export default function ProjectEditModal({ project, isAdmin, onClose, onChanged }: {
  project: Project
  isAdmin: boolean
  onClose: () => void
  onChanged: () => void
}) {
  const id = encodeURIComponent(project.id)
  const [name, setName] = useState(project.name)
  const [description, setDescription] = useState(project.description || '')
  const [startMode, setStartMode] = useState('')
  const [visibility, setVisibility] = useState<ProjectVisibility>('private')
  const [first, setFirst] = useState({ startMode: '', visibility: 'private' })
  const [newOwner, setNewOwner] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  // The list the card was drawn from does not carry these two; the summary does.
  useEffect(() => {
    let live = true
    axios.get(`/api/projects/${id}/summary`).then((r) => {
      if (!live) return
      const p = r.data?.project ?? {}
      setStartMode(p.start_mode || ''); setVisibility(p.visibility || 'private')
      setFirst({ startMode: p.start_mode || '', visibility: p.visibility || 'private' })
    }).catch(() => undefined)
    return () => { live = false }
  }, [id])

  const dirty = name !== project.name || description !== (project.description || '')
    || startMode !== first.startMode || visibility !== first.visibility || !!newOwner
  const candidates = (project.members || []).filter(
    (m) => m.rights === 'full' && m.user_id !== project.owner_id)

  async function save() {
    if (!name.trim()) { setError('A project needs a name.'); return }
    setSaving(true); setError('')
    try {
      if (name !== project.name || description !== (project.description || '')
          || startMode !== first.startMode) {
        await axios.patch(`/api/projects/${id}`, {
          name, description,
          ...(startMode !== first.startMode ? { start_mode: startMode } : {}),
        })
      }
      if (visibility !== first.visibility) {
        await axios.patch(`/api/projects/${id}/visibility`, { visibility })
      }
      if (newOwner) {
        await axios.post(`/api/projects/${id}/transfer-owner`, { user_id: newOwner })
      }
      onChanged()
    } catch (e) { setError(apiError(e, 'The change was refused.')); setSaving(false) }
  }

  async function remove() {
    setSaving(true); setError('')
    try {
      await axios.delete(`/api/admin/projects/${id}`)
      onChanged()
    } catch (e) { setError(apiError(e, 'The delete was refused.')); setSaving(false) }
  }

  return (
    <AdminEditModal title={`Edit ${project.name}`} error={error} saving={saving} dirty={dirty}
      onCancel={onClose} onSave={() => void save()}
      removeLabel={isAdmin ? 'Delete this project' : undefined}
      removeConsequence={isAdmin
        ? 'Deleting this project removes:\n'
          + '- the project itself, its member list and every member\'s access to it;\n'
          + '- every private AOP, KER and KE assessment that only this project holds, with its '
          + 'reports and notes.\n'
          + 'It keeps:\n'
          + '- shared items and items that follow the project\'s setting, which move to the '
          + 'Legacy project;\n'
          + '- items that another project also holds, which only lose their link to this one;\n'
          + '- the statement bank.\n'
          + 'This cannot be undone.' : undefined}
      removeAck={isAdmin
        ? 'I understand the consequences and confirm the deletion of this project.' : undefined}
      onRemove={isAdmin ? () => void remove() : undefined}>
      <label htmlFor="pe-name" style={{ ...label, marginTop: 0 }}>Name</label>
      <input id="pe-name" style={box} value={name} onChange={(e) => setName(e.target.value)} />
      <label htmlFor="pe-desc" style={label}>Description</label>
      <textarea id="pe-desc" style={box} rows={3} value={description}
                onChange={(e) => setDescription(e.target.value)} />
      <label htmlFor="pe-start" style={label}>Started as</label>
      <select id="pe-start" style={box} value={startMode}
              onChange={(e) => setStartMode(e.target.value)}>
        <option value="">Not set</option>
        <option value="ker">KER project</option>
        <option value="aop">AOP project</option>
      </select>
      <label htmlFor="pe-vis" style={label}>Who can see it</label>
      <select id="pe-vis" style={box} value={visibility === 'public' ? 'platform' : visibility}
              onChange={(e) => setVisibility(e.target.value as ProjectVisibility)}>
        {(['private', 'platform'] as ProjectVisibility[]).map((l) => (
          <option key={l} value={l}>{LEVEL_LABEL[l]}</option>
        ))}
      </select>
      <label htmlFor="pe-owner" style={label}>Transfer ownership</label>
      <select id="pe-owner" style={box} value={newOwner}
              onChange={(e) => setNewOwner(e.target.value)}>
        <option value="">Keep the current owner</option>
        {candidates.map((m) => <option key={m.user_id} value={m.user_id}>{m.name}</option>)}
      </select>
      <div style={{ fontSize: 11.5, color: MUTED, marginTop: 5 }}>
        The new owner must already be a full-access member.
      </div>
    </AdminEditModal>
  )
}
