/**
 * Edit dialog for an AOP or key-event assessment.
 *
 * An administrator chooses the projects that hold it. A project owner or the
 * person who made it may delete it; the delete takes only this item, never the
 * KERs, key events or AOPs around it.
 */
import axios from 'axios'
import { useState } from 'react'
import { apiError } from '../session'
import AdminEditModal, { ProjectChecklist } from './AdminEditModal'
import { DELETE_TEXT } from './ItemControls'

export default function ItemProjectsModal({ kind, itemId, title, current, projects, canDelete, onClose, onChanged }: {
  kind: 'aop_eval' | 'ke_eval'
  itemId: string
  title: string
  current: string[]
  /** Offered for choosing; empty for a caller who may not move the item. */
  projects: { id: string; name: string }[]
  canDelete?: boolean
  onClose: () => void
  onChanged: () => void
}) {
  const [chosen, setChosen] = useState<string[]>(current)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const dirty = JSON.stringify([...chosen].sort()) !== JSON.stringify([...current].sort())
  const text = DELETE_TEXT[kind]

  async function save() {
    if (chosen.length === 0) { setError('An assessment must stay available in at least one project.'); return }
    setSaving(true); setError('')
    try {
      await axios.patch(`/api/admin/items/${kind}/${encodeURIComponent(itemId)}/projects`,
                        { project_ids: chosen })
      onChanged()
    } catch (e) { setError(apiError(e, 'The change was refused.')); setSaving(false) }
  }

  async function remove() {
    setSaving(true); setError('')
    try {
      await axios.delete(`/api/items/${kind}/${encodeURIComponent(itemId)}`)
      onChanged()
    } catch (e) { setError(apiError(e, 'The delete was refused.')); setSaving(false) }
  }

  return (
    <AdminEditModal title={title}
                    subtitle={projects.length ? 'Choose the projects this assessment is available in.' : undefined}
                    error={error} saving={saving} dirty={dirty} onCancel={onClose} onSave={() => void save()}
                    removeLabel={canDelete ? `Delete this ${text.noun}` : undefined}
                    removeConsequence={canDelete ? `Deletes this ${text.noun} only. ${text.leaves}` : undefined}
                    onRemove={canDelete ? () => void remove() : undefined}>
      {projects.length > 0 && (
        <ProjectChecklist
          options={projects.map((p) => ({ id: p.id, label: p.name }))}
          value={chosen}
          onToggle={(id) => setChosen((c) => c.includes(id) ? c.filter((x) => x !== id) : [...c, id])}
          note="It stays ONE assessment seen from each project, not a copy." />
      )}
    </AdminEditModal>
  )
}
