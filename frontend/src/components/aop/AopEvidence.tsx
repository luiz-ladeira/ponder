/**
 * The AOP's evidence: every statement behind its assessments, grouped by
 * relationship. Accepting or rejecting one posts to the assessment that owns it,
 * so the verdict lands where the KER workspace reads it too. A statement
 * extracted for the AOP itself (owner 'aop') has no such assessment and is
 * shown read-only.
 */
import { useCallback, useEffect, useState, type ComponentProps } from 'react'
import axios from 'axios'
import { apiError } from '../../session'
import { fetchAopStatements } from '../../aop/api'
import { type AopStatement } from '../../aop/types'
import StatementCard from '../StatementCard'

type CardStatement = ComponentProps<typeof StatementCard>['statement']

const AOP_OWN = 'aop'

export default function AopEvidence({ aopEvalId, canValidate, onValidated }: {
  aopEvalId: string
  canValidate: boolean
  /** Lets the workspace re-read the anchors its evidence panel shows. */
  onValidated?: () => void
}) {
  const [rows, setRows] = useState<AopStatement[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    try {
      setRows(await fetchAopStatements(aopEvalId))
      setError(null)
    } catch (e) {
      setError(apiError(e, 'The statements could not be read.'))
    }
  }, [aopEvalId])

  useEffect(() => { setRows(null); void load() }, [load])

  const validate = async (
    id: string, action: 'accepted' | 'rejected' | 'pending', reasonCode?: string,
  ) => {
    const owner = rows?.find((r) => r.id === id)?.evaluation_id
    if (!owner) return
    setRows((prev) => prev && prev.map((r) => (r.id === id ? { ...r, status: action } : r)))
    try {
      await axios.post(`/api/evaluation/${owner}/validate`, {
        statement_id: id, action,
        ...(action === 'rejected' ? { reason_code: reasonCode } : {}),
      })
      onValidated?.()
    } catch (e) {
      setError(apiError(e, 'The decision could not be saved.'))
    }
    await load()
  }

  // Groups in the order the relationships first appear; the AOP's own last.
  const groups = new Map<string, AopStatement[]>()
  for (const r of rows ?? []) {
    const key = r.owner === AOP_OWN ? AOP_OWN : String(r.ker_id ?? '')
    groups.set(key, [...(groups.get(key) ?? []), r])
  }
  const keys = [...groups.keys()].sort((a, b) => (a === AOP_OWN ? 1 : b === AOP_OWN ? -1 : 0))

  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem', maxWidth: 860 }}>
      <h2 style={{ fontSize: '1.15rem', margin: '0 0 4px' }}>Evidence</h2>
      <p style={{ fontSize: 12, color: '#6b7178', margin: '0 0 14px', lineHeight: 1.6 }}>
        {rows ? `${rows.length} statements` : 'Statements'} behind the AOP assessment, by relationship.
        A decision made here is the decision in that relationship's own workspace.
      </p>
      {error && (
        <div role="alert" style={{
          margin: '0 0 10px', padding: '8px 12px', background: '#f3d0c3',
          border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 12.5,
        }}>{error}</div>
      )}
      {!rows && !error && <p style={{ fontSize: 13, color: '#6b7178' }}>Loading the evidence…</p>}
      {rows && rows.length === 0 && (
        <p style={{ fontSize: 12.5, color: '#6b7178' }}>
          No statements yet. They appear once relationships of this AOP have been assessed.
        </p>
      )}
      {keys.map((key) => (
        <section key={key} data-testid={`evidence-group-${key}`} style={{ marginBottom: 18 }}>
          <h3 style={{ fontSize: 13, margin: '0 0 6px' }}>
            {key === AOP_OWN ? 'Extracted for the AOP essentiality account' : `KER ${key}`}
          </h3>
          {key === AOP_OWN && (
            <p style={{ fontSize: 11.5, color: '#6b7178', margin: '0 0 8px' }}>
              These belong to no relationship assessment, so they are shown here to read only.
            </p>
          )}
          {groups.get(key)!.map((r) => (
            <StatementCard
              key={r.id}
              statement={r as unknown as CardStatement}
              onValidate={canValidate && r.owner !== AOP_OWN ? validate : undefined}
              currentEvaluationId={r.evaluation_id ?? undefined}
            />
          ))}
        </section>
      ))}
    </div>
  )
}
