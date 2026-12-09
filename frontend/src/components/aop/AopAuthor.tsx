/**
 * Build an AOP here, rather than reading one from AOP-Wiki.
 *
 * The second of the two routes into the workspace, and deliberately a
 * separate screen: loading AOP 17 and composing a pathway nobody has
 * published are different pieces of work, and a mode toggle inside one form
 * makes the second look like a variation of the first.
 *
 * Three rules are enforced here rather than trusted, because each of them is
 * the difference between a pathway that can be checked and one that cannot:
 *
 *  - Every manually entered key event is reconciled against AOP-Wiki before
 *    it can be used. The mechanism is the one CustomKerBuilder already uses —
 *    `/api/ke/search` on typing, each candidate with its own adopt action —
 *    and the reason is the same: re-typing an event that already exists
 *    creates a second entity whose relationships can never be exported
 *    against the authored page, compared with the wiki's own assessment, or
 *    matched by the evidence bank to the same event assessed earlier.
 *    Adopting is a click and nothing else adopts; declining keeps what the
 *    author wrote AND records that a match was offered, because "no match
 *    exists" and "a match was offered and refused" are different claims.
 *  - Adjacency is chosen, never defaulted. The AOP-Wiki XSD makes it
 *    mandatory with no default, and defaulting it to `adjacent` would assert
 *    a topology nobody stated.
 *  - A relationship with a key event authored here has no AOP-Wiki
 *    counterpart. That is said on this screen, before anything is spent, and
 *    not discovered at export time.
 */
import { useEffect, useState } from 'react'
import { apiError } from '../../session'
import { authorAop, putAopStructure, searchKeyEvents } from '../../aop/api'
import {
  BIOLOGICAL_LEVELS, WIKI_INELIGIBLE_NOTICE, kerIsWikiEligible,
  type Adjacency, type AopEvaluationRecord, type AuthoredKerLink,
  type AuthoredKeyEvent, type BiologicalLevel, type EntityOrigin, type KeRole,
  type KeSearchCandidate,
} from '../../aop/types'
import { aopWikiKeUrl } from '../../links'
import { OriginMark, WikiLink, srOnly } from './pills'

const ROLES: { value: KeRole; label: string; explain: string }[] = [
  { value: 'MIE', label: 'MIE — molecular initiating event',
    explain: 'The molecular interaction the pathway starts at.' },
  { value: 'KE', label: 'KE — key event',
    explain: 'An intermediate measurable change.' },
  { value: 'AO', label: 'AO — adverse outcome',
    explain: 'The regulatory endpoint the pathway ends at.' },
]

interface KeyEventDraft {
  title: string
  short_name: string
  role: KeRole | ''
  level: BiologicalLevel | ''
  origin: EntityOrigin
  aopwiki_ke_id: string | null
  custom_justification: string
  /** True once AOP-Wiki candidates were shown and the author declined them. */
  match_offered: boolean
}

const EMPTY_DRAFT: KeyEventDraft = {
  title: '', short_name: '', role: '', level: '', origin: 'aopwiki',
  aopwiki_ke_id: null, custom_justification: '', match_offered: false,
}

/** What is still missing before this key event may be added, in plain words. */
export function keyEventBlockers(d: KeyEventDraft): string[] {
  const missing: string[] = []
  if (!d.title.trim()) missing.push('a title')
  if (!d.role) missing.push('a role (MIE, KE or AO)')
  if (!d.level) missing.push('a biological level')
  if (d.origin === 'user' && !d.custom_justification.trim()) {
    missing.push('a reason for defining this key event here rather than adopting an AOP-Wiki one')
  }
  if (d.origin === 'aopwiki' && !d.aopwiki_ke_id) {
    missing.push('an adopted AOP-Wiki key event, or the decision to define this one here')
  }
  return missing
}

const field: React.CSSProperties = {
  width: '100%', padding: '0.45rem 0.7rem', borderRadius: 6,
  border: '1px solid #c9ccc6', fontSize: 13, boxSizing: 'border-box',
}
const card: React.CSSProperties = {
  border: '1px solid #e4e5e0', borderRadius: 8, padding: '1rem', marginBottom: 16,
}
const legend: React.CSSProperties = {
  fontSize: 11, letterSpacing: '0.06em', fontWeight: 700, color: '#6b7178',
  textTransform: 'uppercase', marginBottom: 6,
}

function primary(enabled: boolean): React.CSSProperties {
  return {
    padding: '0.5rem 1rem', borderRadius: 6, fontSize: 13.5, fontWeight: 600,
    background: enabled ? '#1f2328' : '#f6f7f4', color: enabled ? 'white' : '#9aa0a6',
    border: 'none', cursor: enabled ? 'pointer' : 'not-allowed',
  }
}

export default function AopAuthor({ onOpen, onCancel, canAssess }: {
  /** The authored AOP evaluation, ready to open in the workspace. */
  onOpen: (aopEvalId: string) => void
  onCancel: () => void
  canAssess: boolean
}) {
  const [title, setTitle] = useState('')
  const [shortName, setShortName] = useState('')
  const [abstract, setAbstract] = useState('')
  const [background, setBackground] = useState('')
  const [record, setRecord] = useState<AopEvaluationRecord | null>(null)
  const [keyEvents, setKeyEvents] = useState<AuthoredKeyEvent[]>([])
  const [kerLinks, setKerLinks] = useState<AuthoredKerLink[]>([])
  const [creating, setCreating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const create = async () => {
    if (!title.trim()) return
    setCreating(true); setError(null)
    try {
      const r = await authorAop({
        title: title.trim(),
        short_name: shortName.trim() || undefined,
        abstract: abstract.trim() || undefined,
        background: background.trim() || undefined,
      })
      setRecord(r)
    } catch (e) {
      setError(apiError(e, 'The AOP could not be created.'))
    } finally {
      setCreating(false)
    }
  }

  /**
   * Write the structure whole.
   *
   * A relationship names two key events, so a part-applied structure is one
   * that can point at an endpoint which is not there. The screen's state is
   * only replaced by what comes back, so a refused write does not leave the
   * page showing something the server does not hold.
   */
  const save = async (kes: AuthoredKeyEvent[], links: AuthoredKerLink[]) => {
    if (!record) return
    setSaving(true); setError(null)
    try {
      const updated = await putAopStructure(record.id, {
        key_events: kes, ker_links: links,
      })
      setRecord(updated)
      setKeyEvents(kes)
      setKerLinks(links)
    } catch (e) {
      setError(apiError(e, 'The structure could not be saved.'))
    } finally {
      setSaving(false)
    }
  }

  if (!record) {
    return (
      <div style={{ maxWidth: 760, margin: '3rem auto', padding: '0 1rem' }}>
        <h2 style={{ marginBottom: 6, fontSize: '1.5rem' }}>Build a new Adverse Outcome Pathway</h2>
        <p style={{ fontSize: 13, color: '#6b7178', lineHeight: 1.65, marginBottom: 18 }}>
          A pathway composed here, not read from AOP-Wiki. Its key events are still reconciled
          against the wiki one at a time, so an event that already exists is adopted rather than
          duplicated, and each relationship is assessed by the same engine against the same
          rubrics as any other.
        </p>

        {error && <Alert>{error}</Alert>}

        <div style={card}>
          <div style={legend}>The AOP</div>
          <label style={{ display: 'block', marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Title</span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. Inhibition of X leads to Y"
              style={{ ...field, marginTop: 3 }}
            />
          </label>
          <label style={{ display: 'block', marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Short name (optional)</span>
            <input
              value={shortName}
              onChange={(e) => setShortName(e.target.value)}
              style={{ ...field, marginTop: 3 }}
            />
          </label>
          <label style={{ display: 'block', marginBottom: 10 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Abstract (optional)</span>
            <textarea
              value={abstract}
              onChange={(e) => setAbstract(e.target.value)}
              rows={3}
              style={{ ...field, marginTop: 3, fontFamily: 'inherit', resize: 'vertical' }}
            />
          </label>
          <label style={{ display: 'block', marginBottom: 12 }}>
            <span style={{ fontSize: 12, color: '#3f464c' }}>Background (optional)</span>
            <textarea
              value={background}
              onChange={(e) => setBackground(e.target.value)}
              rows={3}
              style={{ ...field, marginTop: 3, fontFamily: 'inherit', resize: 'vertical' }}
            />
          </label>
          <div style={{ display: 'flex', gap: 8 }}>
            <button
              onClick={() => void create()}
              disabled={!title.trim() || creating}
              style={primary(!!title.trim() && !creating)}
            >{creating ? 'Creating…' : 'Create and add key events'}</button>
            <button
              onClick={onCancel}
              style={{
                padding: '0.5rem 1rem', borderRadius: 6, background: '#f6f7f4',
                border: '1px solid #c9ccc6', cursor: 'pointer', fontSize: 13.5,
              }}
            >Back</button>
          </div>
        </div>
      </div>
    )
  }

  const ineligible = kerLinks.filter((l) => !kerIsWikiEligible(l, keyEvents))

  return (
    <div style={{ maxWidth: 860, margin: '2rem auto', padding: '0 1rem 3rem' }}>
      <h2 style={{ marginBottom: 2, fontSize: '1.35rem' }}>{record.title}</h2>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}>
        <span style={{
          fontSize: 11.5, fontFamily: 'ui-monospace, monospace', color: '#6b7178',
        }}>{record.aop_id}</span>
        <OriginMark origin="user" />
      </div>

      {error && <Alert>{error}</Alert>}
      {saving && <p style={{ fontSize: 12, color: '#6b7178' }}>saving structure…</p>}

      <KeyEventSection
        keyEvents={keyEvents}
        onAdd={(ke) => void save([...keyEvents, ke], kerLinks)}
        onRemove={(id) => void save(
          keyEvents.filter((k) => k.id !== id),
          kerLinks.filter((l) => l.upstream_ke_id !== id && l.downstream_ke_id !== id),
        )}
      />

      <RelationshipSection
        keyEvents={keyEvents}
        kerLinks={kerLinks}
        onAdd={(l) => void save(keyEvents, [...kerLinks, l])}
        onRemove={(i) => void save(keyEvents, kerLinks.filter((_, j) => j !== i))}
      />

      {ineligible.length > 0 && (
        <div data-testid="wiki-ineligible-notice" style={{
          fontSize: 12, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
          borderRadius: 6, padding: '9px 12px', marginBottom: 16, lineHeight: 1.6,
        }}>
          <strong>{ineligible.length} of {kerLinks.length} relationship
          {kerLinks.length === 1 ? '' : 's'} cannot round-trip to AOP-Wiki.</strong>{' '}
          {WIKI_INELIGIBLE_NOTICE}
        </div>
      )}

      <button
        onClick={() => onOpen(record.id)}
        disabled={keyEvents.length === 0 || kerLinks.length === 0}
        title={canAssess ? undefined : 'Assessing a relationship needs assessment rights'}
        style={primary(keyEvents.length > 0 && kerLinks.length > 0)}
      >Open this AOP in the workspace</button>
      {(keyEvents.length === 0 || kerLinks.length === 0) && (
        <p style={{ fontSize: 11.5, color: '#6b7178', marginTop: 6 }}>
          An AOP needs at least one key event and one relationship before there is anything to
          place on the ladder or to assess.
        </p>
      )}
    </div>
  )
}

function Alert({ children }: { children: React.ReactNode }) {
  return (
    <div role="alert" style={{
      background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 6,
      padding: '10px 14px', color: '#8d3621', fontSize: 13, marginBottom: 12,
    }}>{children}</div>
  )
}

/* ───────────────────────────── key events ───────────────────────────────── */

function KeyEventSection({ keyEvents, onAdd, onRemove }: {
  keyEvents: AuthoredKeyEvent[]
  onAdd: (ke: AuthoredKeyEvent) => void
  onRemove: (id: string) => void
}) {
  return (
    <section style={card} aria-label="Key events">
      <div style={legend}>Key events ({keyEvents.length})</div>
      {keyEvents.length === 0 && (
        <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 10px' }}>
          None yet. Each one is placed on the same ladder the pathway screen draws, so this AOP
          lands in the stratified view with no special case.
        </p>
      )}
      {keyEvents.map((ke) => (
        <div
          key={ke.id}
          data-testid={`authored-ke-${ke.id}`}
          style={{
            display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
            gap: 10, borderTop: '1px solid #f0f1ee', padding: '7px 0',
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
              <strong style={{ fontSize: 10.5, color: '#6b7178' }}>{ke.role}</strong>
              <span style={{ fontSize: 12.5, color: '#2b3136' }}>{ke.title}</span>
              <OriginMark origin={ke.origin} />
              <WikiLink
                href={aopWikiKeUrl(ke.aopwiki_ke_id, ke.origin)}
                label={`AOP-Wiki KE ${ke.aopwiki_ke_id}`}
                kind="key_event"
              />
            </div>
            <div style={{ fontSize: 11, color: '#6b7178', marginTop: 2 }}>
              {ke.level}
              {ke.match_offered && ' · an AOP-Wiki match was offered and declined'}
            </div>
            {ke.custom_justification && (
              <div style={{ fontSize: 11, color: '#4b5157', marginTop: 2, lineHeight: 1.5 }}>
                {ke.custom_justification}
              </div>
            )}
          </div>
          <button
            onClick={() => onRemove(ke.id)}
            style={{
              flexShrink: 0, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#8d3621',
              cursor: 'pointer',
            }}
          >Remove</button>
        </div>
      ))}
      <KeyEventEditor existing={keyEvents} onAdd={onAdd} />
    </section>
  )
}

/**
 * One key event, reconciled against AOP-Wiki before it can be added.
 *
 * Typing a title searches the wiki. Adopting a candidate is an explicit click
 * per candidate and is the only thing that replaces what was typed. Declining
 * is also explicit, and is recorded on the key event as `match_offered`.
 */
function KeyEventEditor({ existing, onAdd }: {
  existing: AuthoredKeyEvent[]
  onAdd: (ke: AuthoredKeyEvent) => void
}) {
  const [draft, setDraft] = useState<KeyEventDraft>({ ...EMPTY_DRAFT })
  const [candidates, setCandidates] = useState<KeSearchCandidate[] | null>(null)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState<string | null>(null)

  const adopted = !!draft.aopwiki_ke_id
  const declined = draft.origin === 'user'

  // Search as the title is typed, once it is long enough to mean something.
  // Stops once the author has adopted a candidate or declined them all:
  // neither decision should be re-litigated on the next keystroke.
  useEffect(() => {
    const q = draft.title.trim()
    if (q.length < 3 || adopted || declined) { setCandidates(null); return }
    let cancelled = false
    const timer = setTimeout(() => {
      setSearching(true); setSearchError(null)
      searchKeyEvents(q)
        .then((rows) => { if (!cancelled) setCandidates(rows) })
        .catch((e) => {
          if (!cancelled) setSearchError(apiError(e, 'AOP-Wiki could not be searched.'))
        })
        .finally(() => { if (!cancelled) setSearching(false) })
    }, 350)
    return () => { cancelled = true; clearTimeout(timer) }
  }, [draft.title, adopted, declined])

  const blockers = keyEventBlockers(draft)
  const ready = blockers.length === 0

  const add = () => {
    if (!ready) return
    const id = draft.aopwiki_ke_id
      || `user:ke-${existing.length + 1}-${draft.title.trim().toLowerCase()
        .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 40)}`
    onAdd({
      id,
      title: draft.title.trim(),
      short_name: draft.short_name.trim() || undefined,
      level: draft.level as BiologicalLevel,
      role: draft.role as KeRole,
      aopwiki_ke_id: draft.aopwiki_ke_id,
      origin: draft.origin,
      custom_justification: draft.custom_justification.trim() || null,
      match_offered: draft.match_offered,
    })
    setDraft({ ...EMPTY_DRAFT })
    setCandidates(null)
  }

  return (
    <div style={{
      borderTop: '1px solid #e4e5e0', marginTop: 10, paddingTop: 10,
    }}>
      <div style={legend}>Add a key event</div>

      <label style={{ display: 'block', marginBottom: 8 }}>
        <span style={{ fontSize: 12, color: '#3f464c' }}>Key event title</span>
        <input
          value={draft.title}
          onChange={(e) => setDraft({ ...draft, title: e.target.value })}
          placeholder="e.g. Mitochondrial dysfunction"
          style={{ ...field, marginTop: 3 }}
        />
      </label>

      {searching && (
        <div style={{ fontSize: 11.5, color: '#6b7178', marginBottom: 6 }}>Searching AOP-Wiki…</div>
      )}
      {searchError && (
        <div style={{
          fontSize: 11.5, color: '#2b3136', background: '#f8eabe', border: '1px solid #e0b73f',
          borderRadius: 6, padding: '6px 9px', marginBottom: 6, lineHeight: 1.5,
        }}>{searchError}</div>
      )}

      {adopted && (
        <div data-testid="adopted-ke" style={{
          background: '#f0f1ee', border: '1px solid #d7d9d3', borderRadius: 6,
          padding: '8px 10px', marginBottom: 8,
        }}>
          <div style={{ fontSize: 12.5, color: '#2b3136' }}>
            Adopted AOP-Wiki key event {draft.aopwiki_ke_id}
          </div>
          <button
            onClick={() => setDraft({
              ...draft, aopwiki_ke_id: null, origin: 'aopwiki', match_offered: false,
            })}
            style={{
              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#1f2328',
              cursor: 'pointer',
            }}
          >Choose a different key event</button>
        </div>
      )}

      {!adopted && !declined && candidates && candidates.length > 0 && (
        <div data-testid="ke-candidates" style={{ marginBottom: 8 }}>
          <div style={{ fontSize: 11.5, color: '#4b5157', marginBottom: 4, lineHeight: 1.5 }}>
            {candidates.length} existing key event{candidates.length === 1 ? '' : 's'} in AOP-Wiki
            may be the same event. Adopting one keeps this pathway comparable with the wiki;
            nothing is adopted until you click.
          </div>
          {candidates.map((c) => (
            <div key={c.guid} style={{
              display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
              gap: 10, borderTop: '1px solid #f6f7f4', padding: '6px 0',
            }}>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontSize: 12.5, color: '#2b3136' }}>{c.title}</div>
                <div style={{ fontSize: 11, color: '#6b7178', marginTop: 1 }}>
                  {c.aop_wiki_id ? `KE ${c.aop_wiki_id}` : 'no numeric id in snapshot'}
                  {c.biological_organization_level ? ` · ${c.biological_organization_level}` : ''}
                </div>
                <div style={{ fontSize: 11, color: '#9aa0a6', fontStyle: 'italic', marginTop: 1 }}>
                  {c.match_reason}
                </div>
              </div>
              <button
                disabled={!c.aop_wiki_id}
                title={c.aop_wiki_id
                  ? undefined
                  : 'This snapshot carries no numeric identifier for the event, so it cannot '
                    + 'be adopted.'}
                onClick={() => setDraft({
                  ...draft,
                  title: c.title,
                  short_name: c.short_name || '',
                  aopwiki_ke_id: c.aop_wiki_id,
                  origin: 'aopwiki',
                  custom_justification: '',
                  match_offered: false,
                  level: levelFromWiki(c.biological_organization_level) || draft.level,
                })}
                style={{
                  flexShrink: 0, fontSize: 11.5, padding: '3px 9px', borderRadius: 5,
                  background: c.aop_wiki_id ? '#3f464c' : '#f6f7f4', border: 'none',
                  color: c.aop_wiki_id ? 'white' : '#9aa0a6',
                  cursor: c.aop_wiki_id ? 'pointer' : 'not-allowed',
                }}
              >Use this one</button>
            </div>
          ))}
          <button
            onClick={() => setDraft({ ...draft, origin: 'user', match_offered: true })}
            style={{
              marginTop: 8, fontSize: 11.5, padding: '3px 9px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#3f464c',
              cursor: 'pointer',
            }}
          >None of these is the same event — define it here</button>
        </div>
      )}

      {!adopted && !declined && candidates && candidates.length === 0 && (
        <div style={{ fontSize: 11.5, color: '#3f464c', marginBottom: 8 }}>
          No existing AOP-Wiki key event matches this text.{' '}
          <button
            onClick={() => setDraft({ ...draft, origin: 'user', match_offered: false })}
            style={{
              fontSize: 11.5, padding: '2px 8px', borderRadius: 5, background: 'white',
              border: '1px solid #d7d9d3', color: '#3f464c', cursor: 'pointer',
            }}
          >Define it here</button>
        </div>
      )}

      {declined && (
        <div data-testid="custom-ke-justification" style={{ marginBottom: 8 }}>
          <div style={{ fontSize: 11.5, color: '#7d6212', marginBottom: 4, lineHeight: 1.55 }}>
            {draft.match_offered
              ? 'An AOP-Wiki match was offered and declined. That is recorded with this key '
                + 'event, so the decision stays visible in the reports and exports.'
              : 'This key event is being defined here.'}
          </div>
          <textarea
            value={draft.custom_justification}
            onChange={(e) => setDraft({ ...draft, custom_justification: e.target.value })}
            placeholder="Why no existing AOP-Wiki key event was used — this is recorded with the AOP."
            aria-label="Why this key event is defined here"
            rows={2}
            style={{ ...field, fontFamily: 'inherit', resize: 'vertical' }}
          />
          <button
            onClick={() => setDraft({
              ...draft, origin: 'aopwiki', custom_justification: '', match_offered: false,
            })}
            style={{
              marginTop: 6, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#3f464c',
              cursor: 'pointer',
            }}
          >Search AOP-Wiki again instead</button>
        </div>
      )}

      <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
        <label style={{ fontSize: 12, color: '#3f464c' }}>
          Role
          <select
            value={draft.role}
            onChange={(e) => setDraft({ ...draft, role: e.target.value as KeRole | '' })}
            aria-label="Role"
            style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
          >
            <option value="">choose a role…</option>
            {ROLES.map((r) => (
              <option key={r.value} value={r.value} title={r.explain}>{r.label}</option>
            ))}
          </select>
        </label>
        <label style={{ fontSize: 12, color: '#3f464c' }}>
          Biological level
          <select
            value={draft.level}
            onChange={(e) => setDraft({
              ...draft, level: e.target.value as BiologicalLevel | '',
            })}
            aria-label="Biological level"
            style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
          >
            <option value="">choose a level…</option>
            {BIOLOGICAL_LEVELS.map((l) => <option key={l} value={l}>{l}</option>)}
          </select>
        </label>
      </div>

      <button onClick={add} disabled={!ready} style={primary(ready)}>Add key event</button>
      {!ready && (
        <p data-testid="ke-blockers" style={{
          fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.6,
        }}>
          This key event still needs {blockers.join('; ')}.
        </p>
      )}
    </div>
  )
}

/** The wiki's level word, when it is one of the ladder's. */
function levelFromWiki(value: string | null): BiologicalLevel | '' {
  const v = (value || '').trim()
  const hit = (BIOLOGICAL_LEVELS as readonly string[]).find(
    (l) => l.toLowerCase() === v.toLowerCase(),
  )
  return (hit as BiologicalLevel) || ''
}

/* ──────────────────────────── relationships ─────────────────────────────── */

function RelationshipSection({ keyEvents, kerLinks, onAdd, onRemove }: {
  keyEvents: AuthoredKeyEvent[]
  kerLinks: AuthoredKerLink[]
  onAdd: (link: AuthoredKerLink) => void
  onRemove: (index: number) => void
}) {
  const [upstream, setUpstream] = useState('')
  const [downstream, setDownstream] = useState('')
  const [adjacency, setAdjacency] = useState<Adjacency | ''>('')
  const [title, setTitle] = useState('')

  const byId = new Map(keyEvents.map((ke) => [ke.id, ke]))
  const distinct = !!upstream && !!downstream && upstream !== downstream
  const ready = distinct && !!adjacency

  const pendingEligible = ready && kerIsWikiEligible(
    { upstream_ke_id: upstream, downstream_ke_id: downstream }, keyEvents,
  )

  const add = () => {
    if (!ready) return
    const up = byId.get(upstream)
    const down = byId.get(downstream)
    const bothWiki = up?.origin === 'aopwiki' && down?.origin === 'aopwiki'
    onAdd({
      upstream_ke_id: upstream,
      downstream_ke_id: downstream,
      adjacency: adjacency as Adjacency,
      title: title.trim() || undefined,
      // A relationship drawn here is authored here even when both of its key
      // events are the wiki's: the wiki may not relate them, and claiming it
      // does is a claim about AOP-Wiki, not about this pathway.
      origin: 'user',
      custom_justification: bothWiki
        ? 'Drawn in this AOP between two AOP-Wiki key events.'
        : 'Drawn in this AOP; at least one endpoint is authored here.',
    })
    setUpstream(''); setDownstream(''); setAdjacency(''); setTitle('')
  }

  return (
    <section style={card} aria-label="Relationships">
      <div style={legend}>Relationships ({kerLinks.length})</div>
      {kerLinks.length === 0 && (
        <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 10px' }}>
          None yet. A relationship is what gets assessed; the key events above are its endpoints.
        </p>
      )}
      {kerLinks.map((l, i) => (
        <div
          key={`${l.upstream_ke_id}->${l.downstream_ke_id}-${i}`}
          data-testid={`authored-ker-${i}`}
          style={{
            display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between',
            gap: 10, borderTop: '1px solid #f0f1ee', padding: '7px 0',
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: 12.5, color: '#2b3136' }}>
              {byId.get(l.upstream_ke_id)?.title || l.upstream_ke_id}
              {' → '}
              {byId.get(l.downstream_ke_id)?.title || l.downstream_ke_id}
            </div>
            <div style={{
              display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap', marginTop: 2,
            }}>
              <span style={{ fontSize: 11, color: '#6b7178' }}>{l.adjacency}</span>
              <OriginMark origin={l.origin} />
              {!kerIsWikiEligible(l, keyEvents) && (
                <span style={{ fontSize: 10.5, color: '#7d6212' }}>
                  no AOP-Wiki round-trip, excluded from the benchmark
                </span>
              )}
            </div>
          </div>
          <button
            onClick={() => onRemove(i)}
            style={{
              flexShrink: 0, fontSize: 11.5, padding: '2px 8px', borderRadius: 5,
              background: 'white', border: '1px solid #d7d9d3', color: '#8d3621',
              cursor: 'pointer',
            }}
          >Remove</button>
        </div>
      ))}

      <div style={{ borderTop: '1px solid #e4e5e0', marginTop: 10, paddingTop: 10 }}>
        <div style={legend}>Draw a relationship</div>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 8 }}>
          <label style={{ fontSize: 12, color: '#3f464c' }}>
            Upstream key event
            <select
              value={upstream}
              onChange={(e) => setUpstream(e.target.value)}
              aria-label="Upstream key event"
              style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
            >
              <option value="">choose…</option>
              {keyEvents.map((ke) => (
                <option key={ke.id} value={ke.id}>{ke.title}</option>
              ))}
            </select>
          </label>
          <label style={{ fontSize: 12, color: '#3f464c' }}>
            Downstream key event
            <select
              value={downstream}
              onChange={(e) => setDownstream(e.target.value)}
              aria-label="Downstream key event"
              style={{ ...field, width: 'auto', marginTop: 3, marginLeft: 6 }}
            >
              <option value="">choose…</option>
              {keyEvents.map((ke) => (
                <option key={ke.id} value={ke.id}>{ke.title}</option>
              ))}
            </select>
          </label>
        </div>

        {/* Adjacency is stated, never defaulted: the AOP-Wiki XSD makes it
            mandatory with no default, and an indirect linkage carries no
            weight-of-evidence rating, so guessing it would decide that too. */}
        <fieldset style={{
          border: '1px solid #e4e5e0', borderRadius: 6, padding: '8px 10px', marginBottom: 8,
        }}>
          <legend style={{ fontSize: 11.5, color: '#3f464c', padding: '0 4px' }}>
            Adjacency — choose one, it is not defaulted
          </legend>
          {([
            ['adjacent', 'Adjacent — these two key events are consecutive in the pathway.'],
            ['non-adjacent',
              'Non-adjacent — the pathway passes through key events between them. An indirect '
              + 'linkage carries no weight-of-evidence rating.'],
          ] as [Adjacency, string][]).map(([value, explain]) => (
            <label key={value} style={{
              display: 'flex', alignItems: 'flex-start', gap: 6, fontSize: 12,
              color: '#3f464c', marginTop: 4, lineHeight: 1.5,
            }}>
              <input
                type="radio"
                name="adjacency"
                value={value}
                checked={adjacency === value}
                onChange={() => setAdjacency(value)}
              />
              <span>{explain}</span>
            </label>
          ))}
        </fieldset>

        <label style={{ display: 'block', marginBottom: 8 }}>
          <span style={srOnly}>Relationship title</span>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Relationship title (optional)"
            style={field}
          />
        </label>

        {ready && !pendingEligible && (
          <p data-testid="pending-ker-ineligible" style={{
            fontSize: 11.5, color: '#7d6212', background: '#fbeec2',
            border: '1px solid #f0cf6a', borderRadius: 6, padding: '6px 9px',
            margin: '0 0 8px', lineHeight: 1.55,
          }}>{WIKI_INELIGIBLE_NOTICE}</p>
        )}

        <button onClick={add} disabled={!ready} style={primary(ready)}>Add relationship</button>
        {!ready && (
          <p style={{ fontSize: 11.5, color: '#6b7178', margin: '6px 0 0', lineHeight: 1.6 }}>
            {!distinct
              ? 'Choose two different key events.'
              : 'Choose whether this relationship is adjacent or non-adjacent.'}
          </p>
        )}
      </div>
    </section>
  )
}
