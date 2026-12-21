/**
 * The project-level visibility choice, shared by the new-project form and the
 * project edit dialog so both say the same thing. Two radios, each with its
 * meaning written out, and the Evidence bank notice beneath them. `public` is
 * an administrator's setting and is shown as `platform` here.
 */
import EvidenceBankNotice from './EvidenceBankNotice'
import { type ProjectVisibility } from './ProjectAopControls'

const MUTED = '#6b7178'

export const PROJECT_LEVEL_COPY: { value: 'private' | 'platform'; label: string; text: string }[] = [
  { value: 'private', label: 'Private',
    text: 'Only project members can open this project, its assessments and what they contain. '
      + 'Members see everything in it, according to their rights.' },
  { value: 'platform', label: 'Platform',
    text: 'Every approved user can read the project and its assessments. '
      + 'Only members can change anything.' },
]

export default function VisibilityChoice({ value, onChange, idPrefix }: {
  value: ProjectVisibility
  onChange: (v: 'private' | 'platform') => void
  idPrefix: string
}) {
  const current = value === 'public' ? 'platform' : value
  return (
    <fieldset style={{ border: 'none', padding: 0, margin: '12px 0 4px' }}>
      <legend style={{ fontSize: 12, fontWeight: 600, color: MUTED, padding: 0 }}>
        Who can see it
      </legend>
      {PROJECT_LEVEL_COPY.map((o) => (
        <div key={o.value} style={{ display: 'flex', gap: 8, margin: '8px 0' }}>
          <input type="radio" id={`${idPrefix}-${o.value}`} name={`${idPrefix}-visibility`}
            value={o.value} checked={current === o.value}
            aria-describedby={`${idPrefix}-${o.value}-desc`}
            onChange={() => onChange(o.value)} style={{ marginTop: 3 }} />
          <div>
            <label htmlFor={`${idPrefix}-${o.value}`} style={{ fontSize: 13, fontWeight: 600 }}>
              {o.label}
            </label>
            <span id={`${idPrefix}-${o.value}-desc`}
              style={{ display: 'block', fontSize: 12.5, color: MUTED, lineHeight: 1.5 }}>
              {o.text}
            </span>
          </div>
        </div>
      ))}
      <div style={{ marginTop: 10 }}><EvidenceBankNotice /></div>
    </fieldset>
  )
}
