import { FEATURES, UNBUILT } from '../features'
import { useDialog } from './useDialog'

/**
 * What is built and what is not, answerable inside the running application
 * rather than only from the repository.
 *
 * Administrators only — not because the list is sensitive, but because it is
 * addressed to whoever decides what gets built next. An assessor reading
 * "blocked" against a surface they were about to use learns something useful;
 * an assessor reading fourteen of them learns only that the tool is
 * unfinished.
 *
 * The accounts entry used to say the admin console was out of scope and that
 * the database had no tenancy column. Both were true when written and neither is
 * now, which is the failure mode of a status screen: it has to be corrected
 * when the thing it describes changes, or it quietly becomes the least
 * trustworthy page in the app.
 */
export default function PlatformPanel({ onClose }: { onClose: () => void }) {
  const built = Object.keys(FEATURES).length - UNBUILT.length
  // UX-08: Escape, focus in, focus trapped, focus returned (see useDialog).
  const dialog = useDialog<HTMLDivElement>({ onDismiss: onClose })
  return (
    <div ref={dialog.ref} onKeyDown={dialog.onKeyDown} tabIndex={-1}
         role="dialog" aria-modal="true" aria-labelledby="platform-panel-title"
         style={{
      position: 'fixed', inset: 0, zIndex: 1000, background: 'rgba(0,0,0,0.5)',
      display: 'flex', alignItems: 'flex-start', justifyContent: 'center',
      padding: '2rem 1rem', overflowY: 'auto', outline: 'none',
    }} onClick={onClose}>
      <div style={{
        background: 'white', borderRadius: 12, padding: '1.75rem',
        maxWidth: 720, width: '100%', position: 'relative',
      }} onClick={(e) => e.stopPropagation()}>
        <button onClick={onClose} style={{
          position: 'absolute', top: 16, right: 16, background: '#f6f7f4', border: 'none',
          borderRadius: 6, padding: '4px 12px', cursor: 'pointer', fontSize: 13, color: '#4b5157',
        }}>✕ Close</button>
        <h2 id="platform-panel-title" style={{ fontSize: '1.15rem', fontWeight: 700, marginBottom: 4 }}>Platform: build status</h2>
        <p style={{ fontSize: 12.5, color: '#4b5157', lineHeight: 1.6, marginBottom: 8 }}>
          Every surface still waiting on a backend contract or a decision.
          <strong style={{ color: '#3f464c' }}> {built} of {Object.keys(FEATURES).length} are built</strong>,
          including accounts, per-user projects and the admin console.
        </p>
        <p style={{ fontSize: 12, color: '#4b5157', lineHeight: 1.6, marginBottom: 14 }}>
          <strong>shell</strong>: the screen exists but is not yet wired to a verified backend.{' '}
          <strong>blocked</strong>: it cannot be built until a backend contract or a decision arrives.
        </p>
        {(
          <div style={{ display: 'grid', gap: 6 }}>
            {UNBUILT.map(([key, f]) => (
              <div key={key} style={{
                display: 'flex', gap: 10, alignItems: 'baseline', fontSize: 12,
                borderBottom: '1px solid #f6f7f4', paddingBottom: 5,
              }}>
                <span style={{
                  fontSize: 10.5, fontWeight: 700, color: f.state === 'blocked' ? '#8d3621' : '#3f464c',
                  background: f.state === 'blocked' ? '#f3d0c3' : '#f6f7f4',
                  borderRadius: 4, padding: '1px 6px', minWidth: 54, textAlign: 'center',
                }}>{f.state}</span>
                <span style={{ color: '#6b7178', minWidth: 96, fontFamily: 'ui-monospace, monospace', fontSize: 11 }}>{f.item}</span>
                <span style={{ color: '#2b3136' }}>{f.what}</span>
              </div>
            ))}
            <p style={{ fontSize: 11, color: '#6b7178', marginTop: 4 }}>
              {UNBUILT.length} of {Object.keys(FEATURES).length} surfaces are still placeholders.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
