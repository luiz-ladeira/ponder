import type { CSSProperties } from 'react'

/**
 * The one style of the controls on the right of the top bar (Platform, About,
 * the account button), in the app header and the console header alike.
 * Same box, same line height and the same centring, so they stand at one
 * height whether they are a button or a link. 28 px keeps the 24 px minimum
 * target and grows with the text at 200% zoom.
 */
export const HEADER_BUTTON: CSSProperties = {
  display: 'inline-flex', alignItems: 'center', boxSizing: 'border-box',
  minHeight: 28, fontSize: 12, lineHeight: '16px', padding: '4px 10px',
  borderRadius: 6, background: 'transparent', border: '1px solid #3f464c',
  color: '#c9ccc6', cursor: 'pointer', whiteSpace: 'nowrap', textDecoration: 'none',
}
