/** Downloads one zip with every report the project holds, in folders AOPs, KERs and KEs. */
import axios from 'axios'
import { useState } from 'react'

export default function ProjectExportButton({ projectId, name, disabledReason, style }: {
  projectId: string
  name: string
  /** When set, the button is off and this is why. */
  disabledReason?: string
  style?: React.CSSProperties
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function run() {
    setBusy(true); setError('')
    try {
      const r = await axios.get(`/api/projects/${encodeURIComponent(projectId)}/export.zip`,
                                { responseType: 'blob' })
      const url = URL.createObjectURL(r.data as Blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${name.replace(/[^A-Za-z0-9._-]+/g, '_') || 'project'}_export.zip`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      const status = (e as { response?: { status?: number } })?.response?.status
      setError(status === 403 ? 'You may not export this project.'
        : status === 404 ? 'Export is not available here. The server may need an update or a restart.'
        : 'The export failed. Try again in a moment.')
    } finally { setBusy(false) }
  }

  return (
    <>
      <button type="button" style={style} disabled={busy || !!disabledReason}
              title={disabledReason || 'Download every report in this project as one zip, in folders AOPs, KERs and KEs'}
              onClick={() => void run()}>
        {busy ? 'Preparing the zip…' : 'Export project (.zip)'}
      </button>
      {error && <span role="alert" style={{ color: '#8d3621', fontSize: 12.5 }}>{error}</span>}
    </>
  )
}
