/**
 * The AOP workspace: the shell the AOP's six screens live in.
 *
 * Overview, pathway, overall assessment, AOP page, evidence and export. A
 * relationship or a key event is read and assessed in its own workspace, so
 * this shell opens those and embeds neither. The address is the state: every
 * move writes it, so a reload, a link and the Back button show the same screen.
 */
import { useCallback, useEffect, useState } from 'react'
import EvidencePanel, { AnchorsProvider, useAnchors } from '../EvidencePanel'
import JobProgress from '../JobProgress'
import { useNarrow } from '../DatabasePanel'
import { apiError, type Capability, type Rights } from '../../session'
import { navigate } from '../../useHashRoute'
import { fetchAopRecord } from '../../aop/api'
import { type AopEvaluationRecord } from '../../aop/types'
import AopEntry from './AopEntry'
import AopPathway from './AopPathway'
import AopAssessment from './AopAssessment'
import AopOverview from './AopOverview'
import AopPageView from './AopPageView'
import AopEvidence from './AopEvidence'
import AopExport from './AopExport'
import AopRail, { AOP_SCREENS, type AopScreen } from './AopRail'
import ItemProjectsModal from '../ItemProjectsModal'

/** The two screens whose prose rests on evidence, so the evidence panel docks beside them. */
const DOCKED: AopScreen[] = ['assessment', 'page']

const alertStyle: React.CSSProperties = {
  padding: '8px 12px', background: '#f3d0c3', border: '1px solid #e8b89a',
  borderRadius: 8, color: '#8d3621', fontSize: 12.5,
}

export default function AopWorkspace({ params, may, onLeave, leaveLabel, navWidth, beforeStart }: {
  /** The address after `#/aop`: `<aop evaluation id>`, then `<screen>`. */
  params: string[]
  rights?: Rights | null
  may: (capability: Capability) => boolean
  /** Back to where the AOP was opened from. */
  onLeave: () => void
  leaveLabel?: string
  navWidth: number
  /** Gate for starting a model run: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  // The open AOP is the one in the address. The caller keys this component on the id.
  const aopEvalId = params[0] || null
  const [record, setRecord] = useState<AopEvaluationRecord | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const screen = AOP_SCREENS.find((s) => s.key === params[1])?.key ?? 'overview'
  const [jobId, setJobId] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const [evidenceWidth, setEvidenceWidth] = useState(340)

  const canAssess = may('assess')
  const canExport = may('export')
  const gate = beforeStart ?? ((go: () => void) => go())

  const reload = useCallback(async (id: string) => {
    try {
      setRecord(await fetchAopRecord(id))
      setLoadError(null)
    } catch (e) {
      setRecord(null)
      setLoadError(apiError(e, 'This AOP evaluation could not be read.'))
    }
  }, [])

  useEffect(() => {
    if (!aopEvalId) { setRecord(null); return }
    void reload(aopEvalId)
  }, [aopEvalId, reload])

  // Rail + 340px evidence panel left the page 130px at 768px and nothing at 375px, so below
  // 1024px the evidence is read on its own screen (Evidence in the rail) instead of docked.
  const compact = useNarrow('(max-width: 1023px)')
  const docked = !!aopEvalId && !!record && DOCKED.includes(screen) && !jobId
  const [anchors, reloadAnchors] = useAnchors(docked ? `/api/aop/${encodeURIComponent(aopEvalId!)}/anchors` : null)

  const goScreen = (s: AopScreen) => { setJobId(null); navigate('aop', [aopEvalId!, s]) }

  // A relationship is read in its own workspace once it has an assessment, and
  // started there as a new assessment, attached to this AOP, until then.
  const evaluateKer = (kerId: string) =>
    gate(() => navigate('ker', ['new', kerId, aopEvalId!]))
  const openKer = (kerId: string) => {
    const link = record?.ker_links.find((l) => l.ker_id === kerId)
    const evalId = link?.evaluation_id ?? link?.existing_evaluation_id
    if (evalId) navigate('ker', [evalId])
    else evaluateKer(kerId)
  }

  // ---- nothing open yet ----
  if (!aopEvalId || (!record && loadError)) {
    return (
      <div style={{ flex: 1, minWidth: 0, height: '100%', overflowY: 'auto', background: 'white' }}>
        {loadError && <div role="alert" style={{ ...alertStyle, margin: '1rem 1.5rem 0' }}>{loadError}</div>}
        <AopEntry onOpen={(id) => navigate('aop', [id])} canAssess={canAssess} />
      </div>
    )
  }

  const screenBody = !record ? (
    <p style={{ padding: '2rem 1.5rem', fontSize: 13, color: '#6b7178' }}>Loading the AOP…</p>
  ) : screen === 'overview' ? (
    <AopOverview record={record} canEdit={canAssess} onChanged={() => void reload(aopEvalId)}
      beforeStart={gate} />
  ) : screen === 'pathway' ? (
    <AopPathway
      record={record}
      onRecordChange={setRecord}
      onOpenKer={openKer}
      onEvaluateKer={evaluateKer}
      canAssess={canAssess}
    />
  ) : screen === 'assessment' ? (
    <AopAssessment
      record={record}
      onJobStarted={setJobId}
      beforeStart={gate}
      onOpenKer={openKer}
      canAssess={canAssess}
    />
  ) : screen === 'page' ? (
    <AopPageView aopEvalId={aopEvalId} />
  ) : screen === 'evidence' ? (
    <AopEvidence aopEvalId={aopEvalId} canValidate={may('validate')} onValidated={reloadAnchors} />
  ) : (
    <AopExport record={record} canExport={canExport} />
  )

  return (
    <>
      <AopRail
        record={record}
        screen={screen}
        onScreen={goScreen}
        width={navWidth}
        onLeave={onLeave}
        leaveLabel={leaveLabel}
        onEdit={record ? () => setEditing(true) : undefined}
      />
      {editing && record && (
        <ItemProjectsModal kind="aop_eval" itemId={record.id || aopEvalId}
          title={`AOP ${record.aop_id} \u00B7 version ${record.version}`}
          subtitle={record.short_name || record.title}
          onClose={() => setEditing(false)} onChanged={() => setEditing(false)}
          onDeleted={() => { setEditing(false); navigate('console', ['aop']) }} />
      )}

      <div style={{
        flex: 1, minWidth: 0, height: '100%', overflow: 'hidden', background: 'white',
        display: 'flex', flexDirection: 'column',
      }}>
        {loadError && record && (
          <div role="alert" style={{ ...alertStyle, margin: '10px 1.5rem 0' }}>{loadError}</div>
        )}
        <div style={{ flex: 1, minHeight: 0, overflowY: 'auto' }}>
          {/* A derive or extract run in flight: the same tracker and log as any run. */}
          {jobId ? (
            <JobProgress
              jobId={jobId}
              attempt={1}
              onDone={() => { setJobId(null); void reload(aopEvalId); reloadAnchors() }}
              onCancelled={() => { setJobId(null); void reload(aopEvalId) }}
            />
          ) : (
            <AnchorsProvider value={anchors}>{screenBody}</AnchorsProvider>
          )}
        </div>
      </div>

      {docked && !compact && (
        <AnchorsProvider value={anchors}>
          <EvidencePanel
            data={anchors}
            evalId={null}
            width={evidenceWidth}
            onWidthChange={setEvidenceWidth}
            onValidated={reloadAnchors}
          />
        </AnchorsProvider>
      )}
    </>
  )
}
