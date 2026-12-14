/**
 * Projects, AOPs and the privacy controls on both (NU-10).
 *
 * The backend halves are NA-05 (what a project holds), NP-01 and NP-02 (the
 * levels and who they admit). This module is the interface over them, and it
 * is deliberately one module: a visibility control drawn in three screens
 * with three wordings is three different promises about the same setting.
 *
 * Two rules the components below are built around:
 *
 * * **A level is written out, never signalled by colour alone.** The badge
 *   carries the level and what it means for a reader; a coloured dot would
 *   mean nothing to half of a printed page and to anybody who cannot
 *   distinguish the two colours.
 * * **The Evidence bank notice travels with the control** (NP-04). A project
 *   marked private still contributes its statements to the shared bank, and
 *   the moment to say so is where somebody chooses the level and where they
 *   create the project, not in a page they will read afterwards.
 */
import { useState } from 'react'

const MUTED = '#6b7178'
const RULE = '#e9ebe6'

export type ProjectVisibility = 'private' | 'platform' | 'public'
export type ComponentVisibility = 'inherit' | ProjectVisibility

/** NP-04, in one sentence that every surface uses unchanged. */
export const BANK_NOTICE =
  'Statements extracted and validated in this project become shared evidence '
  + 'in the Evidence bank, visible to all users. The papers and mechanisms a '
  + 'private project reads therefore become visible through the bank.'

/** The labels NP-01 defines, as the server states them. */
export const LEVEL_LABEL: Record<ComponentVisibility, string> = {
  private: 'Private \u2014 members of this project only',
  platform: 'Platform \u2014 every approved user may read; only members may write',
  public: 'Public \u2014 readable without signing in',
  inherit: 'Inherit \u2014 whatever the project is set to',
}

export function BankNotice() {
  return (
    <p data-testid="bank-notice" style={{ fontSize: 11.5, color: MUTED,
      margin: '6px 0 0', maxWidth: 520 }}>{BANK_NOTICE}</p>
  )
}

export function VisibilityBadge({ level }: { level: ComponentVisibility }) {
  return (
    <span data-testid="visibility-badge" data-level={level} style={{
      display: 'inline-block', padding: '2px 8px', borderRadius: 10,
      border: `1px solid ${RULE}`, background: '#fbfbfa', fontSize: 11.5,
    }}>{LEVEL_LABEL[level]}</span>
  )
}

/**
 * The control itself.
 *
 * `public` is a tool administrator's to set (NP-06), so a non-administrator
 * sees the option disabled with the reason beside it rather than an option
 * that fails on save. A component set more openly than its project needs an
 * explicit confirmation (NP-05), and the confirmation is sent with the change
 * so the server records who gave it.
 */
export function VisibilityControl({ scope, level, parentLevel, isAdmin, onChange }: {
  scope: 'project' | 'component'
  level: ComponentVisibility
  parentLevel?: ProjectVisibility
  isAdmin?: boolean
  onChange: (level: ComponentVisibility, confirmMoreOpen: boolean) => void
}) {
  const levels: ComponentVisibility[] = scope === 'project'
    ? ['private', 'platform', 'public']
    : ['inherit', 'private', 'platform', 'public']
  const openness = { private: 0, platform: 1, public: 2 }
  const [pending, setPending] = useState<ComponentVisibility | null>(null)

  const moreOpen = (next: ComponentVisibility) =>
    scope === 'component' && next !== 'inherit' && parentLevel
      ? openness[next] > openness[parentLevel] : false

  function choose(next: ComponentVisibility) {
    if (moreOpen(next)) { setPending(next); return }
    onChange(next, false)
  }

  return (
    <div data-testid={`visibility-control-${scope}`}>
      <label style={{ fontSize: 12.5, fontWeight: 600 }}
        htmlFor={`visibility-${scope}`}>Who may read this</label>
      <select
        id={`visibility-${scope}`}
        value={level}
        onChange={(e) => choose(e.target.value as ComponentVisibility)}
        style={{ display: 'block', marginTop: 4, padding: '5px 8px',
          fontSize: 12.5, border: `1px solid ${RULE}`, borderRadius: 6 }}
      >
        {levels.map((l) => (
          <option key={l} value={l}
            disabled={l === 'public' && !isAdmin}>
            {LEVEL_LABEL[l]}{l === 'public' && !isAdmin
              ? ' \u2014 a tool administrator sets this' : ''}
          </option>
        ))}
      </select>
      <div style={{ marginTop: 6 }}><VisibilityBadge level={level} /></div>
      {pending && (
        <div data-testid="more-open-confirmation" style={{ marginTop: 6,
          fontSize: 12, background: '#f7f3ea', padding: 8, borderRadius: 6 }}>
          This would make one component more open ({LEVEL_LABEL[pending]}) than
          the project it sits in ({LEVEL_LABEL[parentLevel ?? 'private']}). That
          is allowed, and it is recorded against your name.
          <div style={{ marginTop: 6, display: 'flex', gap: 8 }}>
            <button onClick={() => { onChange(pending, true); setPending(null) }}>
              Confirm and record
            </button>
            <button onClick={() => setPending(null)}>Cancel</button>
          </div>
        </div>
      )}
      <BankNotice />
    </div>
  )
}

export interface ProjectOption { id: string; name: string }

/** The project a new AOP will belong to. Chosen, never defaulted silently. */
export function ProjectSelector({ projects, value, onChange, label }: {
  projects: ProjectOption[]
  value: string
  onChange: (id: string) => void
  label?: string
}) {
  return (
    <div data-testid="project-selector">
      <label htmlFor="aop-project" style={{ fontSize: 12.5, fontWeight: 600 }}>
        {label ?? 'Project this AOP belongs to'}
      </label>
      <select id="aop-project" value={value}
        onChange={(e) => onChange(e.target.value)}
        style={{ display: 'block', marginTop: 4, padding: '5px 8px',
          fontSize: 12.5, border: `1px solid ${RULE}`, borderRadius: 6 }}>
        <option value="">Choose a project…</option>
        {projects.map((p) => (
          <option key={p.id} value={p.id}>{p.name}</option>
        ))}
      </select>
      {!value && (
        <p style={{ fontSize: 11.5, color: MUTED, margin: '4px 0 0' }}>
          An AOP belongs to a project; it is who may open it afterwards.
        </p>
      )}
    </div>
  )
}

export interface AopChip { id: string; aop_id: string; title: string;
  n_done: number; n_kers: number; origin?: string }

/** What a project card says it holds. */
export function AopChips({ aops, onOpen }: {
  aops: AopChip[]
  onOpen?: (id: string) => void
}) {
  if (aops.length === 0) {
    return <span data-testid="aop-chips-empty" style={{ fontSize: 11.5,
      color: MUTED }}>No AOP in this project yet.</span>
  }
  return (
    <span data-testid="aop-chips">
      {aops.map((a) => (
        <button key={a.id} data-testid="aop-chip" onClick={() => onOpen?.(a.id)}
          title={a.title} style={{
            marginRight: 6, padding: '2px 8px', borderRadius: 10,
            border: `1px solid ${RULE}`, background: '#fbfbfa', fontSize: 11.5,
            cursor: onOpen ? 'pointer' : 'default',
          }}>
          {a.origin === 'user' ? 'Authored here' : `AOP ${a.aop_id}`}
          {' \u00b7 '}{a.n_done}/{a.n_kers} assessed
        </button>
      ))}
    </span>
  )
}

/** Move an AOP to another project. The move is explicit and names both ends. */
export function MoveToProject({ aop, projects, currentProjectId, onMove }: {
  aop: AopChip
  projects: ProjectOption[]
  currentProjectId: string
  onMove: (aopEvalId: string, toProjectId: string) => void
}) {
  const [target, setTarget] = useState('')
  const others = projects.filter((p) => p.id !== currentProjectId)
  return (
    <div data-testid="move-to-project" style={{ display: 'flex', gap: 8,
      alignItems: 'center' }}>
      <label htmlFor={`move-${aop.id}`} style={{ fontSize: 12 }}>
        Move to project
      </label>
      <select id={`move-${aop.id}`} value={target}
        onChange={(e) => setTarget(e.target.value)}
        style={{ fontSize: 12, padding: '4px 6px' }}>
        <option value="">Choose…</option>
        {others.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
      </select>
      <button disabled={!target} onClick={() => target && onMove(aop.id, target)}>
        Move
      </button>
      {others.length === 0 && (
        <span style={{ fontSize: 11.5, color: MUTED }}>
          You are a member of no other project.
        </span>
      )}
    </div>
  )
}
