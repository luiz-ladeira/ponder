import type { CSSProperties } from 'react'
import { srOnly } from './ExportMenu'
import { APP_NAME, APP_VERSION, GITHUB_URL, CONTACT_EMAIL } from '../appInfo'

// App-wide footer: version, GitHub repo, and contact. Rendered on every view.
//
// No copyright or licensing statement appears here. Ponder's terms are not
// settled yet, and a placeholder notice in the UI would be a claim about
// them. Nothing is better than something provisional.
export default function Footer({ position = 'fixed' }: {
  /** The landing page lays the footer at the end of the page; the app pins it.
   *  Both variants were cut 20% in height: fixed 41->33 px, and static padding
   *  22->16 px, which takes 22+22+14.4 (12px text) from 58.4 to 46.4. */
  position?: 'fixed' | 'static'
} = {}) {
  // 24px hit area (WCAG 2.5.8) on a 12px line: the padding is cancelled by an
  // equal negative margin, so the footer keeps its height and the links their
  // place and look.
  const linkStyle: CSSProperties = {
    color: '#c9ccc6', textDecoration: 'none', display: 'inline-block',
    lineHeight: '14px', padding: '5px 4px', margin: '-5px -4px',
  }
  return (
    <footer style={{
      ...(position === 'fixed'
        ? { position: 'fixed' as const, bottom: 0, left: 0, right: 0, zIndex: 100,
            padding: '7px 20px', height: 33 }
        : { padding: '16px 20px' }),
      borderTop: '1px solid #2b3136', background: '#1f2328', color: '#8a9097',
      fontSize: 12, display: 'flex', alignItems: 'center',
      justifyContent: 'center', gap: 16, flexWrap: 'wrap',
    }}>
      {/* The footer is dark, so the page-wide dark ring would vanish here. */}
      <style>{`.pf-link:focus-visible{outline:2px solid #fff;outline-offset:2px;border-radius:2px}`}</style>
      <span>{APP_NAME} v{APP_VERSION}</span>
      <span style={{ color: '#3f464c' }}>·</span>
      <a className="pf-link" href={GITHUB_URL} target="_blank" rel="noopener noreferrer" style={linkStyle}>
        GitHub ↗
      </a>
      <span style={{ color: '#3f464c' }}>·</span>
      <a className="pf-link" href="/api/docs-page" target="_blank" rel="noreferrer" style={linkStyle}>
        Docs<span style={srOnly}> (opens in a new tab)</span>
      </a>
      <span style={{ color: '#3f464c' }}>·</span>
      <a className="pf-link" href={`mailto:${CONTACT_EMAIL}`} style={linkStyle}>
        Contact
      </a>
    </footer>
  )
}
