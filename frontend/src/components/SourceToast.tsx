/** The message a start leaves behind: an alert when blocked, a note when the fallback is used. */
import { useEffect, useState } from 'react'
import { onSourceMessage, type SourceMessage } from '../sources'

export default function SourceToast() {
  const [msg, setMsg] = useState<SourceMessage | null>(null)
  useEffect(() => onSourceMessage(setMsg), [])
  useEffect(() => {
    if (!msg || msg.kind === 'block') return
    const t = window.setTimeout(() => setMsg(null), 12000)
    return () => window.clearTimeout(t)
  }, [msg])
  if (!msg) return null
  const block = msg.kind === 'block'
  return (
    <div role={block ? 'alert' : 'status'} style={{
      position: 'fixed', top: 56, left: '50%', transform: 'translateX(-50%)', zIndex: 1200,
      maxWidth: 560, padding: '8px 12px', borderRadius: 6, fontSize: 13,
      display: 'flex', gap: 12, alignItems: 'flex-start',
      background: block ? '#f3d0c3' : '#e3eef4', color: block ? '#8d3621' : '#24475c',
      border: `1px solid ${block ? '#d9a08c' : '#b7d0de'}`, boxShadow: '0 4px 14px rgba(0,0,0,.18)',
    }}>
      <span style={{ flex: 1 }}>{msg.text}</span>
      <button onClick={() => setMsg(null)} aria-label="Dismiss"
              style={{ background: 'transparent', border: 'none', cursor: 'pointer', color: 'inherit', fontSize: 14 }}>
        x
      </button>
    </div>
  )
}
