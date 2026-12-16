/**
 * Screen 1 of the AOP workspace: the two ways in.
 *
 * **Load from AOP-Wiki** is the original path — an identifier, a
 * structure-only preview that costs nothing, and only then a control that
 * spends anything. The preview is the point: an AOP with twenty-two key events
 * and thirty relationships is a different proposition from one with five, and
 * nobody should discover that after starting.
 *
 * **Build a new AOP** is the second path, and it is a route of its own rather
 * than a mode of the first. The two produce different objects: one is a read
 * of a published pathway that can be compared against its authored page, the
 * other is a pathway composed here that cannot. Folding the second into a
 * toggle on the first would hide that difference at the moment it is chosen.
 */
import { useEffect, useState } from 'react'
import { apiError } from '../../session'
import {
  createAopEvaluation, fetchAopPreview, listAopEvaluations, type ExistingAopVersion,
} from '../../aop/api'
import { type AopEvaluationSummary, type AopPreview } from '../../aop/types'
import { buildLanes, kerGeometry, unplacedEvents } from '../../aop/lanes'
import { aopWikiAopUrl } from '../../links'
import AopAuthor from './AopAuthor'
import { LevelOriginMark, OriginMark, WikiLink } from './pills'
import { ProjectSelector, type ProjectOption } from '../ProjectAopControls'

export default function AopEntry({ onOpen, canAssess, projects = [],
  projectId = '', onProjectChange }: {
  /** An AOP evaluation to open — either just created or picked from the list. */
  onOpen: (aopEvalId: string) => void
  /** Whether this user may start a run; the backend refuses it regardless. */
  canAssess: boolean
  /** The projects this user may put an AOP in (NU-10). */
  projects?: ProjectOption[]
  /** The project a new AOP will belong to. */
  projectId?: string
  onProjectChange?: (id: string) => void
}) {
  const [aopId, setAopId] = useState('')
  const [preview, setPreview] = useState<AopPreview | null>(null)
  const [loading, setLoading] = useState(false)
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [stored, setStored] = useState<AopEvaluationSummary[]>([])
  const [authoring, setAuthoring] = useState(false)
  // Versions of this AOP the caller already has, offered instead of a silent no-op.
  const [existing, setExisting] = useState<ExistingAopVersion[] | null>(null)

  useEffect(() => {
    listAopEvaluations().then(setStored).catch(() => setStored([]))
  }, [])

  const loadPreview = async () => {
    const id = aopId.trim()
    if (!id) return
    setLoading(true); setError(null); setPreview(null); setExisting(null)
    try {
      setPreview(await fetchAopPreview(id))
    } catch (e) {
      setError(apiError(e, `AOP ${id} could not be read from the pinned snapshot.`))
    } finally {
      setLoading(false)
    }
  }

  const start = async (forceNew = false) => {
    if (!preview) return
    setStarting(true); setError(null)
    try {
      const out = await createAopEvaluation(preview.aop_id, { forceNew })
      if (out.kind === 'existing') {
        // Repeat assembly: say so and offer the versions, rather than opening
        // nothing. This used to re-render the screen unchanged with no message.
        setExisting(out.versions)
      } else {
        setExisting(null)
        onOpen(out.record.id)
      }
    } catch (e) {
      setError(apiError(e, 'The AOP evaluation could not be created.'))
    } finally {
      setStarting(false)
    }
  }

  const inputStyle = {
    flex: 1, padding: '0.6rem 1rem', borderRadius: 6,
    border: '1px solid #c9ccc6', fontSize: 15,
  }
  const card = {
    border: '1px solid #e4e5e0', borderRadius: 8, padding: '1rem', marginBottom: 16,
  }

  const lanes = preview ? buildLanes(preview.key_events) : []
  const unplaced = preview ? unplacedEvents(preview.key_events) : []

  if (authoring) {
    return <AopAuthor onOpen={onOpen} onCancel={() => setAuthoring(false)} canAssess={canAssess} />
  }

  return (
    <div style={{ maxWidth: 760, margin: '3rem auto', padding: '0 1rem' }}>
      <h2 style={{ marginBottom: 6, fontSize: '1.5rem' }}>Assemble an Adverse Outcome Pathway</h2>
      <p style={{ fontSize: 13, color: '#6b7178', lineHeight: 1.65, marginBottom: 20 }}>
        Each key event relationship is still assessed on its own, by the same engine and against the
        same rubrics. This screen puts them in their pathway: the relationships of one AOP, placed on
        the biological levels they span, with an AOP-level account derived from the assessments once
        they are in.
      </p>

      <div style={{ ...card, borderColor: '#d7d9d3' }}>
        <div style={{
          fontSize: 11, letterSpacing: '0.06em', fontWeight: 700, color: '#6b7178',
          textTransform: 'uppercase', marginBottom: 4,
        }}>Load from AOP-Wiki</div>
        <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.6, margin: '0 0 10px' }}>
          A published pathway, read from the pinned snapshot. Its key events and relationships keep
          their AOP-Wiki identifiers, so the result can be compared with the authored page.
        </p>
      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        <label htmlFor="aop-id-input" style={{ ...({} as React.CSSProperties), display: 'none' }}>
          AOP-Wiki identifier
        </label>
        <input
          id="aop-id-input"
          value={aopId}
          onChange={(e) => { setAopId(e.target.value); setPreview(null); setError(null); setExisting(null) }}
          onKeyDown={(e) => { if (e.key === 'Enter') void loadPreview() }}
          placeholder="AOP-Wiki ID (e.g. 3)"
          aria-label="AOP-Wiki identifier"
          style={inputStyle}
        />
        <button
          onClick={() => void loadPreview()}
          disabled={loading || !aopId.trim()}
          style={{
            padding: '0.6rem 1.4rem', borderRadius: 6, background: '#1f2328', color: 'white',
            border: 'none', cursor: 'pointer', fontSize: 15,
          }}
        >{loading ? '…' : 'Preview'}</button>
      </div>

      {error && (
        <div role="alert" style={{
          background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 6,
          padding: '10px 14px', color: '#8d3621', fontSize: 13, marginBottom: 12,
        }}>{error}</div>
      )}

      {preview && (
        <div style={{ ...card, background: '#f0f1ee', borderColor: '#d7d9d3' }}>
          <div style={{
            fontSize: 12, color: '#2b3136', marginBottom: 6, textTransform: 'uppercase',
            letterSpacing: '0.05em', fontWeight: 600,
          }}>Confirm AOP {preview.aop_id}</div>
          <div style={{ fontSize: 15, fontWeight: 700, color: '#1f2328', marginBottom: 8 }}>
            {preview.title}
          </div>

          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 10 }}>
            {[preview.status?.oecd_status, preview.status?.saaop_status,
              preview.status?.wiki_development_status]
              .filter((s): s is string => !!s && !!s.trim())
              .map((s) => (
                <span key={s} style={{
                  fontSize: 11, padding: '2px 8px', borderRadius: 999, background: '#fcfcfb',
                  border: '1px solid #d7d9d3', color: '#4b5157',
                }}>{s}</span>
              ))}
          </div>

          {preview.abstract && (
            <p style={{ fontSize: 12.5, color: '#4b5157', lineHeight: 1.65, marginBottom: 12 }}>
              {preview.abstract}
            </p>
          )}

          {/* Topology: MIE → KE → AO as lanes, so the shape of the pathway is
              visible before anything is spent. */}
          <div style={{ marginBottom: 12 }}>
            <div style={{ fontSize: 12, fontWeight: 700, color: '#3f464c', marginBottom: 6 }}>
              {preview.key_events.length} key events across {lanes.length} biological level
              {lanes.length === 1 ? '' : 's'}
            </div>
            {lanes.map((lane) => (
              <div key={lane.level} style={{ display: 'flex', gap: 8, marginBottom: 4, alignItems: 'baseline' }}>
                <span style={{ fontSize: 11, color: '#6b7178', width: 94, flexShrink: 0 }}>{lane.level}</span>
                <span style={{ fontSize: 12, color: '#2b3136' }}>
                  {lane.events.map((ke) => (
                    <span key={ke.id} style={{ marginRight: 10, whiteSpace: 'nowrap' }}>
                      <strong style={{ fontSize: 10.5, color: '#6b7178' }}>{ke.role}</strong>{' '}
                      {ke.short_name || ke.title}{' '}
                      <LevelOriginMark origin={ke.level_origin} level={ke.level} />
                    </span>
                  ))}
                </span>
              </div>
            ))}
            {unplaced.length > 0 && (
              <div style={{ fontSize: 11.5, color: '#7d6212', marginTop: 4 }}>
                {unplaced.length} key event{unplaced.length === 1 ? ' carries' : 's carry'} no
                biological level in the snapshot; you can place {unplaced.length === 1 ? 'it' : 'them'} once
                the evaluation is open.
              </div>
            )}
          </div>

          {/* The enumerated relationships: what a full run would cost. */}
          <details>
            <summary style={{ fontSize: 12.5, fontWeight: 600, color: '#3f464c', cursor: 'pointer' }}>
              {preview.ker_links.length} key event relationship
              {preview.ker_links.length === 1 ? '' : 's'}
              {preview.ker_links.some((l) => l.adjacency === 'non-adjacent')
                && `, ${preview.ker_links.filter((l) => l.adjacency === 'non-adjacent').length} indirect`}
            </summary>
            <ol style={{ margin: '8px 0 0 18px', padding: 0 }}>
              {preview.ker_links.map((l) => {
                const g = kerGeometry(l, preview.key_events)
                return (
                  <li key={l.ker_id} style={{ fontSize: 12, color: '#4b5157', lineHeight: 1.6 }}>
                    <span style={{ fontFamily: 'ui-monospace, monospace' }}>KER {l.ker_id}</span>
                    {l.title ? ` — ${l.title}` : ''}
                    {l.adjacency === 'non-adjacent' && (
                      <span style={{ color: '#7d6212' }}> · indirect</span>
                    )}
                    {g.crossesLevels && (
                      <span style={{ color: '#7d6212' }}>
                        {' '}· crosses {g.levelSpan} level{g.levelSpan === 1 ? '' : 's'}
                      </span>
                    )}
                  </li>
                )
              })}
            </ol>
          </details>

          {existing && (
            <div role="status" style={{
              marginTop: 14, border: '1px solid #e4e5e0', borderRadius: 8,
              padding: '1rem', background: '#fcfcfb',
            }}>
              <p style={{ marginBottom: 4, fontWeight: 600 }}>
                {existing.length} existing assembl{existing.length === 1 ? 'y' : 'ies'} of this AOP
              </p>
              <p style={{ marginTop: 0, marginBottom: 12, fontSize: 12.5, color: '#6b7178', lineHeight: 1.55 }}>
                Open one, or assemble explicitly as a new version. A new version starts
                from the AOP-Wiki structure; it does not copy the levels placed on an earlier one.
              </p>
              {existing.map((v) => (
                <div key={v.id} style={{
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8,
                }}>
                  <span style={{ fontSize: 13, color: '#4b5157' }}>
                    v{v.version} · {new Date(v.created_at).toLocaleDateString()}
                  </span>
                  <button
                    onClick={() => onOpen(v.id)}
                    style={{
                      fontSize: 13, padding: '0.3rem 0.8rem', borderRadius: 4, background: '#3f464c',
                      color: 'white', border: 'none', cursor: 'pointer',
                    }}
                  >Open</button>
                </div>
              ))}
              <button
                onClick={() => void start(true)}
                disabled={starting || !canAssess}
                title={canAssess ? undefined : 'Starting a run needs assessment rights in this project'}
                style={{
                  marginTop: 8, width: '100%', padding: '0.5rem', borderRadius: 6,
                  background: '#f6f7f4', border: '1px solid #c9ccc6',
                  cursor: canAssess ? 'pointer' : 'not-allowed', fontSize: 14,
                }}
              >Assemble as a new version</button>
            </div>
          )}

          <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
            <button
              onClick={() => void start()}
              disabled={starting || !canAssess}
              title={canAssess ? undefined : 'Starting a run needs assessment rights in this project'}
              style={{
                flex: 1, padding: '0.6rem 1rem', borderRadius: 6,
                background: canAssess ? '#1f2328' : '#9aa0a6', color: 'white', border: 'none',
                cursor: canAssess ? 'pointer' : 'not-allowed', fontSize: 14, fontWeight: 600,
              }}
            >{starting ? 'Creating…' : 'Start this AOP'}</button>
            <button
              onClick={() => { setPreview(null); setError(null) }}
              style={{
                padding: '0.6rem 1rem', borderRadius: 6, background: '#f6f7f4',
                border: '1px solid #c9ccc6', cursor: 'pointer', fontSize: 14,
              }}
            >Change AOP</button>
          </div>
          <p style={{ fontSize: 11.5, color: '#6b7178', margin: '10px 0 0', lineHeight: 1.6 }}>
            Starting creates the AOP with every relationship unassessed. Each one is then run on its
            own, from the pathway screen or from the list on the left.
          </p>
        </div>
      )}

      </div>

      {/* The second route. Its own panel, its own heading and its own action:
          an authored pathway is a different object from a read of a published
          one, and the difference is stated where it is chosen. */}
      <div style={{ ...card, borderColor: '#d7d9d3' }}>
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4,
        }}>
          <span style={{
            fontSize: 11, letterSpacing: '0.06em', fontWeight: 700, color: '#6b7178',
            textTransform: 'uppercase',
          }}>Build a new AOP</span>
          <OriginMark origin="user" />
        </div>
        <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.6, margin: '0 0 10px' }}>
          A pathway composed here. Each key event is still reconciled against AOP-Wiki as it is
          entered, so an event that already exists is adopted rather than duplicated. A
          relationship with a key event authored here has no AOP-Wiki page: it cannot be
          round-tripped to AOP-Wiki XML and is excluded from the benchmark. It is assessed by the
          same engine, against the same rubrics.
        </p>
        {projects.length > 0 && (
          <div style={{ margin: '8px 0 12px' }}>
            <ProjectSelector projects={projects} value={projectId}
              onChange={(id) => onProjectChange?.(id)} />
          </div>
        )}
        <button
          onClick={() => setAuthoring(true)}
          style={{
            padding: '0.5rem 1rem', borderRadius: 6, background: '#3f464c', color: 'white',
            border: 'none', cursor: 'pointer', fontSize: 13.5, fontWeight: 600,
          }}
        >Start a new AOP</button>
      </div>

      {stored.length > 0 && (
        <div style={card}>
          {/* NU-10, the wording fix. This list is every AOP the API returns
              for this account, which is every AOP in every project they are a
              member of — not the active project's. Calling it "in this
              project" told a member of three projects that the other two held
              nothing. */}
          <strong style={{ fontSize: 14 }}>
            AOPs in the projects you can open
          </strong>
          <div style={{ marginTop: 8 }}>
            {stored.map((s) => (
              <div key={s.id} style={{
                display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                gap: 12, padding: '6px 0', borderTop: '1px solid #f0f1ee',
              }}>
                <span style={{ fontSize: 12.5, color: '#4b5157', minWidth: 0 }}>
                  <span style={{ fontFamily: 'ui-monospace, monospace' }}>AOP {s.aop_id}</span>
                  {' · '}{s.title}
                  <span style={{ color: '#6b7178' }}>
                    {' '}· {s.n_done}/{s.n_kers} relationships assessed
                  </span>
                  {' '}
                  <WikiLink
                    href={aopWikiAopUrl(s.aop_id)}
                    label="AOP-Wiki"
                    kind="aop"
                  />
                </span>
                <button
                  onClick={() => onOpen(s.id)}
                  style={{
                    fontSize: 13, padding: '0.3rem 0.8rem', borderRadius: 4, background: '#3f464c',
                    color: 'white', border: 'none', cursor: 'pointer', flexShrink: 0,
                  }}
                >Open</button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
