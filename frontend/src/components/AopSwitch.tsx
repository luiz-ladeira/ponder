import { useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { hashFor, navigate, useHashRoute } from '../useHashRoute'
import { registerAopSwitch, otherProject, type AopSwitchAsk } from '../aopLinks'
import type { SessionState } from '../session'

/**
 * Opening an AOP that lives in another project asks before switching to it.
 * It is asked in two cases: an AOP link in a KE or KER workspace (the link
 * hands its click over, so Cancel leaves the screen as it was) and an address
 * that names such an AOP (a reload, a bookmark, Back; Cancel goes to the AOPs tab).
 */
export default function AopSwitch({ session }: { session: SessionState }) {
  const [route, , params] = useHashRoute()
  const id = route === 'aop' ? params[0] : undefined
  const [ask, setAsk] = useState<(AopSwitchAsk & { fromAddress: boolean }) | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)

  useEffect(() => registerAopSwitch((a) => setAsk({ ...a, fromAddress: false })), [])

  useEffect(() => {
    if (!id) return
    let live = true   // a late reply for the AOP the reader has left must not ask about it
    Promise.resolve(axios.get('/api/aops')).then((r) => {
      const row = (Array.isArray(r?.data) ? r.data : []).find((a: { id: string }) => a.id === id)
      const project = row && otherProject(row)
      if (live && project) setAsk({ id, project, fromAddress: true })
    }).catch(() => { /* the workspace reports a record it cannot read */ })
    // Leaving the address (Back, a link) drops an ask it raised: Cancel must not move a screen it no longer owns.
    return () => { live = false; setAsk((a) => (a?.fromAddress ? null : a)) }
  }, [id, session.user?.id, session.activeProject?.id])   // asked again after sign-in or a project change

  useEffect(() => {
    const d = dialog.current
    if (ask && d && !d.open) d.showModal()
    if (!ask && d?.open) d.close()
  }, [ask])

  const cancel = () => {
    if (ask?.fromAddress) window.location.replace(hashFor('console', ['aop']))
    setAsk(null)
  }
  const confirm = () => {
    if (!ask) return
    session.setProject(ask.project)
    if (!ask.fromAddress) navigate('aop', [ask.id])
    setAsk(null)
  }

  const name = ask && (session.projects.find((p) => p.id === ask.project)?.name ?? ask.project)

  return (
    <dialog ref={dialog} aria-label="Switch project" aria-describedby="aop-switch-question" onClose={cancel}
            style={{ border: '1px solid #c9ccc6', borderRadius: 8, padding: 20, maxWidth: 420, margin: 'auto' }}>
      {ask && (
        <>
          <p id="aop-switch-question" style={{ margin: '0 0 16px', fontSize: 14 }}>This AOP is in project {name}. Switch to it?</p>
          <div style={{ display: 'flex', gap: 8, justifyContent: 'flex-end' }}>
            <button onClick={cancel}>Cancel</button>
            <button onClick={confirm}>Switch to {name}</button>
          </div>
        </>
      )}
    </dialog>
  )
}
