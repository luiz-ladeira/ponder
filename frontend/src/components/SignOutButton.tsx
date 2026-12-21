/**
 * Sign out, asking first only when the caller has an assessment running:
 * signing out ends it. With nothing running there is nothing to ask.
 */
import { useState, type CSSProperties } from 'react'
import { runningJobCount } from '../session'
import { ConfirmPanel } from './ConfirmAction'

export default function SignOutButton({ signOut, label = 'Sign out', style, title }: {
  signOut: () => Promise<unknown> | void
  label?: string
  style?: CSSProperties
  title?: string
}) {
  const [running, setRunning] = useState(0)
  if (running > 0) {
    return (
      <ConfirmPanel block
        question={`You have ${running === 1 ? 'an assessment' : `${running} assessments`} running.`}
        consequence="Signing out will abort it. Sign out anyway?"
        confirmLabel="Yes, sign out"
        onCancel={() => setRunning(0)}
        onConfirm={() => { setRunning(0); void signOut() }} />
    )
  }
  return (
    <button type="button" style={style} title={title}
      onClick={async () => {
        const n = await runningJobCount()
        if (n > 0) setRunning(n); else void signOut()
      }}>{label}</button>
  )
}
