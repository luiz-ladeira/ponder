import type { ReactNode } from 'react'

/**
 * Nav icons for the AOP-level rail.
 *
 * Hand-written 16x16 line glyphs on a 16-unit grid, stroked with `currentColor`
 * so each icon tints with its nav item's active state — which emoji cannot do,
 * and which is why these are not emoji like the header buttons. No icon-library
 * dependency. Each glyph was checked rendered at 35, 16 and 12 px.
 *
 * The balance is the product's own metaphor (ponderare — to weigh), so it is
 * drawn as a real scale: level beam, pivot knob, and cone pans large enough to
 * read as pans at 12 px rather than as curls on the beam ends.
 */
export type NavIconName =
  | 'overview' | 'assessment' | 'essentiality' | 'woe' | 'applicability' | 'export'
  | 'page' | 'database' | 'bank' | 'prompt' | 'settings'

const PATHS: Record<NavIconName, ReactNode> = {
  overview: (
    <><circle cx="2.9" cy="8" r="1.5"/><circle cx="8" cy="8" r="1.5"/><circle cx="13.1" cy="8" r="1.5"/><path d="M4.4 8h2.1"/><path d="M9.5 8h2.1"/></>
  ),   // AOP chain — MIE → KE → AO
  assessment: (
    <><path d="M4.2 2.4h5.1l3.1 3.1v8a.7.7 0 0 1-.7.7H4.2a.7.7 0 0 1-.7-.7V3.1a.7.7 0 0 1 .7-.7z"/><path d="M9.2 2.5v3.2h3.1"/><path d="M5.9 9.6l1.5 1.5 2.9-3.1"/></>
  ),   // document with a settled call
  essentiality: (
    <><circle cx="3.2" cy="8" r="1.8"/><circle cx="12.8" cy="8" r="1.8"/><path d="M5 8h6"/><path d="M6.5 5.6l3 4.8"/></>
  ),   // blocked link — knock-out / stop-exposure
  woe: (
    <><path d="M2.8 4.8H13.2"/><path d="M8 4.8V12.9"/><path d="M5.5 12.9H10.5"/><circle cx="8" cy="3.5" r="0.85"/><path d="M1.0 8.6L2.8 5.4L4.6 8.6c-.52.4-1.14.62-1.8.62s-1.28-.22-1.8-.62Z"/><path d="M11.4 8.6L13.2 5.4L15.0 8.6c-.52.4-1.14.62-1.8.62s-1.28-.22-1.8-.62Z"/></>
  ),   // balance — cone pans on a level beam (candidate E)
  applicability: (
    <><circle cx="8" cy="8" r="5.6"/><path d="M2.4 8h11.2"/><path d="M8 2.4c2.1 2.1 2.1 9.1 0 11.2-2.1-2.1-2.1-9.1 0-11.2z"/></>
  ),   // globe — taxon, sex, life stage
  export: (
    <><path d="M3.4 9.9v2.8a.7.7 0 0 0 .7.7h7.8a.7.7 0 0 0 .7-.7V9.9"/><path d="M8 9.6V2.9"/><path d="M5.4 5.5L8 2.9l2.6 2.6"/></>
  ),   // page out
  page: (
    <><path d="M4.2 2.4h5.1l3.1 3.1v8a.7.7 0 0 1-.7.7H4.2a.7.7 0 0 1-.7-.7V3.1a.7.7 0 0 1 .7-.7z"/><path d="M9.2 2.5v3.2h3.1"/><path d="M5.7 8.6h4.6"/><path d="M5.7 11h3.1"/></>
  ),   // the KER page itself — document with text
  database: (
    <><ellipse cx="8" cy="4.1" rx="4.6" ry="1.9"/><path d="M3.4 4.1v7.8c0 1.05 2.06 1.9 4.6 1.9s4.6-.85 4.6-1.9V4.1"/><path d="M3.4 8c0 1.05 2.06 1.9 4.6 1.9s4.6-.85 4.6-1.9"/></>
  ),   // stored evaluations
  bank: (
    <><path d="M8 2.4 2.8 5.1 8 7.8l5.2-2.7L8 2.4z"/><path d="M2.8 8.3 8 11l5.2-2.7"/><path d="M2.8 11 8 13.7l5.2-2.7"/></>
  ),   // stacked evidence — the statement bank
  prompt: (
    <><path d="M2.7 4.2a1.2 1.2 0 0 1 1.2-1.2h8.2a1.2 1.2 0 0 1 1.2 1.2v5.5a1.2 1.2 0 0 1-1.2 1.2H6.7l-2.8 2.3v-2.3a1.2 1.2 0 0 1-1.2-1.2V4.2z"/><path d="M5.5 5.9 7.1 7.2 5.5 8.5"/><path d="M8.6 8.7h2.5"/></>
  ),   // prompt text with a caret
  settings: (
    <><path d="M2.9 5.1h10.2"/><path d="M2.9 11.1h10.2"/><circle cx="6.1" cy="5.1" r="1.7"/><circle cx="10.1" cy="11.1" r="1.7"/></>
  ),   // sliders — session configuration
}

export default function NavIcon({ name, size = 16 }: { name: NavIconName; size?: number }) {
  return (
    <svg
      width={size} height={size} viewBox="0 0 16 16" aria-hidden="true" focusable="false"
      fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round"
      style={{ flexShrink: 0 }}
    >
      {PATHS[name]}
    </svg>
  )
}
