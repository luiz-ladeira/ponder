/**
 * Edit dialog for a project, opened from its card in the console.
 *
 * It edits what the server already lets the owner or a tool administrator
 * change: name, description, who may read it
 * (`PATCH /projects/{id}` and `/visibility`) and who owns it (`transfer-owner`).
 * A tool administrator may also delete it, through the dialog's two-step
 * remove. Membership and rights stay in the card's member table.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError, type Project } from '../session'
import AdminEditModal from './AdminEditModal'
import { type ProjectVisibility } from './ProjectAopControls'
import VisibilityChoice from './VisibilityChoice'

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
  const [visibility, setVisibility] = useState<ProjectVisibility>('private')
  const [first, setFirst] = useState({ visibility: 'private' })
  const [newOwner, setNewOwner] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  // The list the card was drawn from does not carry the visibility; the summary does.
  useEffect(() => {
    let live = true
    axios.get(`/api/projects/${id}/summary`).then((r) => {
      if (!live) return
      const p = r.data?.project ?? {}
      setVisibility(p.visibility || 'private')
      setFirst({ visibility: p.visibility || 'private' })
    }).catch(() => undefined)
    return () => { live = false }
  }, [id])

  const dirty = name !== project.name || description !== (project.description || '')
    || visibility !== first.visibility || !!newOwner
  const candidates = (project.members || []).filter(
    (m) => m.rights === 'full' && m.user_id !== project.owner_id)

  async function save() {
    if (!name.trim()) { setError('A project needs a name.'); return }
    setSaving(true); setError('')
    try {
      if (name !== project.name || description !== (project.description || '')) {
        await axios.patch(`/api/projects/${id}`, { name, description })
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
      <VisibilityChoice idPrefix="pe" value={visibility} onChange={setVisibility} />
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
