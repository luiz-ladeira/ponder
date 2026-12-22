import { useEffect, useRef, useState } from 'react'
import Footer from './Footer'
import SkipLink from './SkipLink'
import { CONTACT_EMAIL } from '../appInfo'
import { EXPLORER_CSS, EXPLORER_DATA_URL, mountExplorer } from '../explorer/engine'

/**
 * The AOP-Wiki explorer as a page of the app.
 *
 * Deliberately header-less: the explorer draws its OWN header (Ponder mark as a
 * link home, title, release line, counts, Network/Clusters switch and the
 * About / Explorer / Contact / Sign in nav). An earlier version also rendered the landing
 * page's header above it, which stacked two bars and pushed the canvas down.
 *
 * The footbar is Ponder's own, laid statically at the end rather than pinned, so
 * it does not float over the control panel.
 *
 * The wrapper is exactly one viewport tall with overflow hidden: the canvas takes
 * whatever the header and footbar leave, and the only scrollable region is the
 * right-hand control panel.
 */
const CSS = `
.px-wrap{display:flex;flex-direction:column;height:100vh;overflow:hidden;background:#fff;color:#1f2328}
.px-state{flex:1;display:flex;align-items:center;justify-content:center;
  color:#6b7178;font-size:13px;padding:60px 20px;text-align:center;line-height:1.6}
`

export default function ExplorerPage() {
  const host = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<'loading' | 'ready' | 'error'>('loading')
  const [detail, setDetail] = useState('')

  useEffect(() => {
    let dead = false
    let unmount: (() => void) | undefined
    fetch(EXPLORER_DATA_URL)
      .then((r) => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json() })
      .then((data) => {
        if (dead || !host.current) return
        unmount = mountExplorer(host.current, data, {
          homeHref: '#/landing',
          contactEmail: CONTACT_EMAIL,
          // The page is for visitors who are not signed in (App sends anyone else to the
          // console), so the way into the product is the landing page's sign-in.
          signInHref: '#/landing',
          signInLabel: 'Sign in',
        })
        setState('ready')
      })
      .catch((e) => { if (!dead) { setDetail(String(e.message || e)); setState('error') } })
    return () => { dead = true; if (unmount) unmount() }
  }, [])

  return (
    <div className="px-wrap">
      <style>{CSS}</style>
      <style>{EXPLORER_CSS}</style>
      <SkipLink />

      <main id="main" tabIndex={-1} style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, outline: 'none' }}>
        {state === 'loading' && <div className="px-state" role="status">Loading the 2026-10-01 release…</div>}
        {state === 'error' && (
          <div className="px-state" role="alert">
            The explorer data could not be loaded ({detail}).<br />
            Expected <code>{EXPLORER_DATA_URL}</code> to be served from the public folder.
          </div>
        )}
        <div className="pex" ref={host} style={{ display: state === 'ready' ? 'flex' : 'none' }} />
      </main>

      <Footer position="static" />
    </div>
  )
}
