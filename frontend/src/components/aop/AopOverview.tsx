/**
 * The AOP overview, the screen an AOP opens on: title, abstract and background
 * as the snapshot holds them, the development strategy the author writes, and
 * the pathway drawn as a diagram.
 *
 * The OECD status and project are stated here once, as a disclaimer about the
 * pathway structure the assessments rest on, and nowhere else in the app.
 */
import { useMemo, useState } from 'react'
import { apiError } from '../../session'
import { draftDevelopmentStrategy, saveOverview } from '../../aop/api'
import { buildPathwaySvg } from '../../aop/pathwaySvg'
import { type AopEvaluationRecord, type DevelopmentStrategyOrigin } from '../../aop/types'
import { isUserAuthoredAopId } from '../../links'

/** One text field of the overview; an empty one is left out. */
export function Block({ label, text }: { label: string; text?: string | null }) {
  const body = (text ?? '').trim()
  if (!body) return null
  return (
    <div style={{ marginBottom: 14 }}>
      <div style={{ fontSize: 11, color: '#6b7178', fontWeight: 600, marginBottom: 2 }}>{label}</div>
      <p style={{ fontSize: 12.5, color: '#2b3136', lineHeight: 1.75, margin: 0, whiteSpace: 'pre-wrap' }}>{body}</p>
    </div>
  )
}

/** The disclaimer sentence, or '' when the record carries neither status nor project. */
export function oecdDisclaimer(record: AopEvaluationRecord): string {
  if (record.origin === 'user' || isUserAuthoredAopId(record.aop_id)) return ''
  const status = (record.status?.oecd_status ?? '').trim()
  const project = (record.oecd_project ?? '').trim()
  if (!status && !project) return ''
  const tail = status && project ? `has OECD status ${status} under project ${project}`
    : status ? `has OECD status ${status}`
    : `is listed under OECD project ${project}`
  return `These assessments are based on the pathway structure of AOP ${record.aop_id}, which ${tail}.`
}

const NEEDS_ALL = 'Drafting needs every relationship assessed first.'

export default function AopOverview({ record, canEdit, onChanged, beforeStart }: {
  record: AopEvaluationRecord
  /** Whether the reader may change the AOP; the server refuses it regardless. */
  canEdit: boolean
  /** Re-read the record after a save. */
  onChanged: () => void
  /** Gate for a model call: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [text, setText] = useState(record.development_strategy ?? '')
  const [origin, setOrigin] = useState<DevelopmentStrategyOrigin>(record.development_strategy_origin ?? '')
  const [dirty, setDirty] = useState(false)
  const [busy, setBusy] = useState<'save' | 'draft' | null>(null)
  const [message, setMessage] = useState<{ kind: 'error' | 'ok'; text: string } | null>(null)

  const allAssessed = record.ker_links.length > 0 && record.ker_links.every((l) => l.status === 'done')
  const disclaimer = oecdDisclaimer(record)
  const svg = useMemo(() => buildPathwaySvg(record), [record])

  const save = async () => {
    setBusy('save'); setMessage(null)
    try {
      await saveOverview(record.id, { development_strategy: text })
      setDirty(false)
      setMessage({ kind: 'ok', text: 'Saved.' })
      onChanged()
    } catch (e) {
      setMessage({ kind: 'error', text: apiError(e, 'The development strategy could not be saved.') })
    } finally {
      setBusy(null)
    }
  }

  const draft = async () => {
    setBusy('draft'); setMessage(null)
    try {
      const out = await draftDevelopmentStrategy(record.id)
      setText(out.development_strategy)
      setOrigin(out.development_strategy_origin)
      setDirty(true)
    } catch (e) {
      // A 409 arrives with the server's own message.
      setMessage({ kind: 'error', text: apiError(e, 'The development strategy could not be drafted.') })
    } finally {
      setBusy(null)
    }
  }

  const button = (enabled: boolean): React.CSSProperties => ({
    fontSize: 12.5, padding: '6px 12px', borderRadius: 6, fontWeight: 600,
    border: '1px solid #c9ccc6', cursor: enabled ? 'pointer' : 'not-allowed',
    background: enabled ? '#1f2328' : '#eceee9', color: enabled ? 'white' : '#6b7178',
  })
  const canDraft = canEdit && allAssessed && !busy

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem', maxWidth: 860 }}>
      <h2 style={{ fontSize: '1.15rem', margin: '0 0 8px' }}>{record.title}</h2>

      {disclaimer && (
        <p data-testid="oecd-disclaimer" style={{
          fontSize: 12, color: '#4b5157', lineHeight: 1.6, margin: '0 0 12px', padding: '6px 10px',
          background: '#fcfcfb', border: '1px solid #e4e5e0', borderRadius: 6,
        }}>{disclaimer}</p>
      )}
      {record.snapshot_version && (
        <p style={{ fontSize: 11.5, color: '#6b7178', marginBottom: 12 }}>
          Read from snapshot <code>{record.snapshot_version}</code>. Every structural field on this
          page comes from that snapshot and from no other read of AOP-Wiki.
        </p>
      )}

      <Block label="Abstract" text={record.abstract} />
      <Block label="Background" text={record.background} />

      <section style={{ marginBottom: 18 }}>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginBottom: 4 }}>
          <label htmlFor="dev-strategy"
            style={{ fontSize: 11, color: '#6b7178', fontWeight: 600 }}>Development strategy</label>
          {origin === 'model_draft' && (
            <span data-testid="model-draft-label" style={{
              fontSize: 10.5, padding: '1px 7px', borderRadius: 999, background: '#fbeec2',
              color: '#7d6212', border: '1px solid #f0cf6a',
            }}>Model draft</span>
          )}
        </div>
        <textarea
          id="dev-strategy"
          aria-label="Development strategy"
          value={text}
          readOnly={!canEdit}
          rows={8}
          onChange={(e) => { setText(e.target.value); setOrigin('user'); setDirty(true) }}
          style={{
            width: '100%', boxSizing: 'border-box', fontSize: 12.5, lineHeight: 1.65, padding: '8px 10px',
            border: '1px solid #c9ccc6', borderRadius: 6, fontFamily: 'inherit', resize: 'vertical',
          }}
        />
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>
          <button type="button" onClick={() => void save()} disabled={!canEdit || !dirty || !!busy}
            style={button(canEdit && dirty && !busy)}>{busy === 'save' ? 'Saving…' : 'Save'}</button>
          <button type="button" disabled={!canDraft}
            aria-describedby={!allAssessed ? 'draft-needs-all' : undefined}
            onClick={() => (beforeStart ?? ((go) => go()))(() => void draft())}
            style={button(canDraft)}>{busy === 'draft' ? 'Drafting…' : 'Draft from KER assessments'}</button>
          {!allAssessed && (
            <span id="draft-needs-all" role="note" style={{ fontSize: 11.5, color: '#7d6212' }}>{NEEDS_ALL}</span>
          )}
        </div>
        {message && (
          <div role={message.kind === 'error' ? 'alert' : 'status'} style={{
            marginTop: 8, fontSize: 12.5, padding: '6px 10px', borderRadius: 6,
            ...(message.kind === 'error'
              ? { background: '#f3d0c3', border: '1px solid #e8b89a', color: '#8d3621' }
              : { color: '#35611f' }),
          }}>{message.text}</div>
        )}
      </section>

      <section aria-label="Graphical representation">
        <div style={{ fontSize: 11, color: '#6b7178', fontWeight: 600, marginBottom: 4 }}>
          Graphical representation
        </div>
        <div data-testid="pathway-diagram" style={{ overflowX: 'auto' }}
          dangerouslySetInnerHTML={{ __html: svg }} />
      </section>
    </div>
  )
}
