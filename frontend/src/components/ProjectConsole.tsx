/**
 * The project console: one project's own page, at #/project/<id>.
 * A placeholder: the summary, members and sharing arrive in a later step,
 * which replaces the body of this component and keeps its props.
 */
export default function ProjectConsole({ projectId, projectName, onBack }: {
  projectId?: string
  projectName?: string
  onBack: () => void
}) {
  return (
    <div style={{ padding: 24 }}>
      <button onClick={onBack} style={{ fontSize: 12, padding: '4px 10px', borderRadius: 6,
        background: 'transparent', border: '1px solid #c9ccc6', cursor: 'pointer' }}>
        ← Projects
      </button>
      <h2 style={{ margin: '16px 0 4px' }}>{projectName || projectId || 'Project'}</h2>
      <p style={{ color: '#6b7076', fontSize: 13 }}>The project summary is coming soon.</p>
    </div>
  )
}
