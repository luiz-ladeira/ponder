/**
 * The Edit card of a KER assessment, key event assessment or AOP.
 *
 * One card for every place an item is edited: the console's cards and the
 * workspace's left panel. Whoever may manage the item chooses who can see it and
 * may delete it; an administrator also chooses the projects that hold it. The
 * delete takes only this item, never the KERs, key events or AOPs around it.
 */
import axios from 'axios'
import { useEffect, useState } from 'react'
import { apiError } from '../session'
import AdminEditModal, { ProjectChecklist } from './AdminEditModal'
import { DELETE_TEXT, PROJECTS_PATH, VISIBILITY_PATH, type ItemKind } from './itemKinds'
import VisibilityChoice from './VisibilityChoice'

type Level = 'private' | 'platform'

export default function ItemProjectsModal({ kind, itemId, title, subtitle, current = [], projects = [],
  canDelete, onClose, onChanged, onDeleted }: {
  kind: ItemKind
  itemId: string
  title: string
  subtitle?: string
  /** The projects that hold the item now. */
  current?: string[]
  /** Offered for choosing; empty for a caller who may not move the item. */
  projects?: { id: string; name: string }[]
  /** Overrides what the server says the caller may do. */
  canDelete?: boolean
  onClose: () => void
  onChanged: () => void
  /** Called instead of `onChanged` after a delete, e.g. to leave the item's own page. */
  onDeleted?: () => void
}) {
  const [chosen, setChosen] = useState<string[]>(current)
  const [level, setLevel] = useState<Level | null>(null)
  const [startLevel, setStartLevel] = useState<Level | null>(null)
  const [manage, setManage] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const text = DELETE_TEXT[kind]
  const projectsDirty = JSON.stringify([...chosen].sort()) !== JSON.stringify([...current].sort())
  const levelDirty = level !== null && level !== startLevel
  const mayDelete = canDelete ?? manage

  // The server says whether the caller may manage this item and what its own level is.
  useEffect(() => {
    let live = true
    Promise.resolve(axios.get(`/api/items/${kind}/${encodeURIComponent(itemId)}`))
      .then((r) => {
        if (!live || !r?.data) return
        setManage(!!r.data.can_manage)
        const own: Level = r.data.visibility === 'private' ? 'private' : 'platform'
        setLevel(own); setStartLevel(own)
      })
      .catch(() => undefined)
    return () => { live = false }
  }, [kind, itemId])

  async function save() {
    if (projects.length && projectsDirty && chosen.length === 0) {
      setError('An assessment must stay available in at least one project.'); return
    }
    setSaving(true); setError('')
    try {
      if (projects.length && projectsDirty) {
        await axios.patch(PROJECTS_PATH[kind](itemId), { project_ids: chosen })
      }
      if (levelDirty) await axios.patch(VISIBILITY_PATH[kind](itemId), { visibility: level })
      onChanged()
    } catch (e) { setError(apiError(e, 'The change was refused.')); setSaving(false) }
  }

  async function remove() {
    setSaving(true); setError('')
    try {
      await axios.delete(`/api/items/${kind}/${encodeURIComponent(itemId)}`)
      ;(onDeleted ?? onChanged)()
    } catch (e) { setError(apiError(e, 'The delete was refused.')); setSaving(false) }
  }

  return (
    <AdminEditModal title={title}
                    subtitle={subtitle ?? (projects.length ? 'Choose the projects this assessment is available in.' : undefined)}
                    error={error} saving={saving}
                    dirty={(projects.length > 0 && projectsDirty) || levelDirty}
                    onCancel={onClose} onSave={() => void save()}
                    removeLabel={mayDelete ? `Delete this ${text.noun}` : undefined}
                    removeConsequence={mayDelete ? `Deletes this ${text.noun} only. ${text.leaves}` : undefined}
                    onRemove={mayDelete ? () => void remove() : undefined}>
      {manage && level && (
        <VisibilityChoice value={level} onChange={setLevel} idPrefix={`item-${kind}`} />
      )}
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
