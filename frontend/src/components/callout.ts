import type { CSSProperties } from 'react'

/**
 * The one style of a note or callout, and of a quoted passage. Neither carries a
 * thick line on one side: a note is a full 1px box on a tinted background, a quote
 * is italic on a light background. A tone only tints the box; the words still say
 * what the note is, so colour is never the only cue.
 */
export const NOTE: CSSProperties = {
  border: '1px solid #e4e5e0', background: '#f6f7f4', borderRadius: 8, padding: '10px 12px',
}

export const NOTE_TONE = {
  warn: { background: '#f8eabe', borderColor: '#f0cf6a' },
  bad: { background: '#f3d0c3', borderColor: '#eebcaa' },
  good: { background: '#d9e8cf', borderColor: '#8cba6e' },
} as const

export const QUOTE: CSSProperties = {
  fontStyle: 'italic', background: '#f6f7f4', borderRadius: 4, padding: '4px 8px',
}
