/**
 * Where an entry came from, shown beside the Edit button in the left panel of the
 * KER, KE and AOP workspaces: a link to the AOP-Wiki page, or the plain words
 * 'User created entry' for something authored here, which has no wiki page.
 */
export interface EntryOriginProps {
  /** The entry's AOP-Wiki page, built with the helpers in links.ts; empty or null for an entry authored here. */
  wikiUrl?: string | null
}

export default function EntryOrigin({ wikiUrl }: EntryOriginProps) {
  const base = { display: 'inline-block', marginTop: 6, fontSize: 11, color: '#3f464c' } as const
  if (wikiUrl) {
    return (
      <a href={wikiUrl} target="_blank" rel="noreferrer"
         style={{ ...base, textDecoration: 'none', border: '1px solid #d7d9d3', borderRadius: 6, padding: '2px 8px', minHeight: 24, boxSizing: 'border-box', background: '#f0f1ee' }}>
        Open AOP-Wiki version ↗
      </a>
    )
  }
  return <span style={{ ...base, padding: '3px 0' }}>User created entry</span>
}
