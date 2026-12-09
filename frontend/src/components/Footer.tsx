import type { CSSProperties } from 'react'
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
  const linkStyle: CSSProperties = { color: '#c9ccc6', textDecoration: 'none' }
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
      <span>{APP_NAME} v{APP_VERSION}</span>
      <span style={{ color: '#3f464c' }}>·</span>
      <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" style={linkStyle}>
        GitHub ↗
      </a>
      <span style={{ color: '#3f464c' }}>·</span>
      <a href={`mailto:${CONTACT_EMAIL}`} style={linkStyle}>
        Contact
      </a>
    </footer>
  )
}
