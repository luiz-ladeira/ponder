/**
 * The AOP workspace — the shell the three AOP screens and the per-relationship
 * assessment live in.
 *
 * The constraint that shapes it: a key event relationship must still be
 * assessable exactly as it is today. So the relationship view here is the
 * ordinary EvaluationPanel, with the ordinary SECTIONS, the ordinary evidence
 * panel docked beside it and the ordinary live step tracker during a run —
 * none of them modified, none of them re-implemented. The AOP adds a rail, a
 * breadcrumb and three screens above them; it does not fork the KER path.
 */
import { useCallback, useEffect, useState } from 'react'
import EvaluationPanel, { SECTIONS, type Section } from '../EvaluationPanel'
import EvidencePanel, { AnchorsProvider, useAnchors } from '../EvidencePanel'
import NetworkGraph from '../NetworkGraph'
import JobProgress from '../JobProgress'
import { apiError, getActiveProject, type Capability, type Rights } from '../../session'
import { evaluateKer, fetchAopRecord } from '../../aop/api'
import { type AopEvaluationRecord } from '../../aop/types'
import { aopWikiAopUrl } from '../../links'
import { OriginMark, WikiLink } from './pills'
import AopEntry from './AopEntry'
import AopPathway from './AopPathway'
import AopAssessment from './AopAssessment'
import AopRail, { type AopScreen } from './AopRail'
import ItemControls from '../ItemControls'

/** The open AOP is remembered per project, so two projects never share one. */
export const aopOpenKey = (projectId: string = getActiveProject()) =>
  `ponder.aopEvalId.${projectId}`

export default function AopWorkspace({ rights, may, onLeave, navWidth, beforeStart }: {
  rights: Rights | null
  may: (capability: Capability) => boolean
  /** Back to the single-relationship app. */
  onLeave: () => void
  navWidth: number
  /** Gate for starting a model run: runs go() once a key is in place. */
  beforeStart?: (go: () => void) => void
}) {
  const [aopEvalId, setAopEvalId] = useState<string | null>(
    () => localStorage.getItem(aopOpenKey()) || null,
  )
  const [record, setRecord] = useState<AopEvaluationRecord | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [screen, setScreen] = useState<AopScreen>('pathway')
  const [selectedKerId, setSelectedKerId] = useState<string | null>(null)
  const [kerSection, setKerSection] = useState<Section>('tailored')
  const [jobId, setJobId] = useState<string | null>(null)
  const [showGraph, setShowGraph] = useState(false)

  const canAssess = may('assess')
  const canExport = may('export')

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
    localStorage.setItem(aopOpenKey(), aopEvalId)
    void reload(aopEvalId)
  }, [aopEvalId, reload])

  const selectedLink = record?.ker_links.find((l) => l.ker_id === selectedKerId) || null
  const selectedEvalId = selectedLink?.evaluation_id || null

  // The evidence panel docks on the two pages that carry narrative prose,
  // exactly as it does outside the AOP workspace.
  const showEvidence = !!selectedEvalId && (kerSection === 'topics' || kerSection === 'tailored')
  const [anchors, reloadAnchors] = useAnchors(showEvidence ? selectedEvalId : null)

  const openAop = (id: string) => { setAopEvalId(id); setSelectedKerId(null); setScreen('pathway') }

  const newAop = () => {
    localStorage.removeItem(aopOpenKey())
    setAopEvalId(null); setRecord(null); setSelectedKerId(null); setJobId(null)
  }

  const gate = beforeStart ?? ((go: () => void) => go())

  const runKer = async (kerId: string) => {
    if (!aopEvalId) return
    try {
      const jid = await evaluateKer(aopEvalId, kerId)
      if (jid) { setSelectedKerId(kerId); setJobId(jid) }
      else setLoadError('The assessment was accepted but no job id came back.')
    } catch (e) {
      setLoadError(apiError(e, `KER ${kerId} could not be started.`))
    }
  }

  // ---- screen 1: nothing open yet ----
  if (!aopEvalId || (!record && loadError)) {
    return (
      <div style={{ flex: 1, minWidth: 0, height: '100%', overflowY: 'auto', background: 'white' }}>
        {loadError && (
          <div role="alert" style={{
            margin: '1rem 1.5rem 0', padding: '8px 12px', background: '#f3d0c3',
            border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 12.5,
          }}>{loadError}</div>
        )}
        <AopEntry onOpen={openAop} canAssess={canAssess} />
      </div>
    )
  }

  return (
    <>
      <AopRail
        record={record}
        screen={screen}
        onScreen={setScreen}
        selectedKerId={selectedKerId}
        onSelectKer={(id) => { setSelectedKerId(id); setJobId(null) }}
        kerSections={SECTIONS}
        kerSection={kerSection}
        onKerSection={(k) => setKerSection(k as Section)}
        width={navWidth}
        onLeave={onLeave}
        onNewAop={newAop}
      />

      <div style={{
        flex: 1, minWidth: 0, height: '100%', overflow: 'hidden', background: 'white',
        display: 'flex', flexDirection: 'column',
      }}>
        {/* Breadcrumb: a relationship opened from here is read under its AOP. */}
        <nav aria-label="Breadcrumb" style={{
          flexShrink: 0, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap',
          padding: '8px 1.5rem', borderBottom: '1px solid #e4e5e0', fontSize: 11.5,
          color: '#6b7178', background: '#fcfcfb',
        }}>
          <button
            onClick={() => { setSelectedKerId(null); setJobId(null) }}
            style={{
              background: 'none', border: 'none', padding: 0, cursor: 'pointer',
              fontSize: 11.5, color: '#3f464c', textDecoration: selectedKerId ? 'underline' : 'none',
            }}
          >AOP {record?.aop_id} · {record?.short_name || record?.title || '…'}</button>
          {selectedKerId && (
            <>
              <span aria-hidden="true">›</span>
              <span style={{ color: '#2b3136' }}>
                KER {selectedKerId}{selectedLink?.title ? ` · ${selectedLink.title}` : ''}
              </span>
            </>
          )}
        </nav>
        {record && aopEvalId && (
          <ItemControls kind="aop_eval" id={record.id || aopEvalId} onDeleted={newAop} />
        )}

        {loadError && record && (
          <div role="alert" style={{
            margin: '10px 1.5rem 0', padding: '8px 12px', background: '#f3d0c3',
            border: '1px solid #e8b89a', borderRadius: 8, color: '#8d3621', fontSize: 12.5,
          }}>{loadError}</div>
        )}

        <div style={{ flex: 1, minHeight: 0, overflowY: 'auto' }}>
          {/* A run in flight, with the same tracker and the same log as a
              single-relationship run: it is the same job machinery. */}
          {jobId ? (
            <JobProgress
              jobId={jobId}
              attempt={1}
              onDone={() => {
                setJobId(null)
                if (aopEvalId) void reload(aopEvalId)
              }}
              onRetry={() => { if (selectedKerId) void runKer(selectedKerId) }}
            />
          ) : selectedKerId ? (
            selectedEvalId ? (
              <>
                <details
                  open={showGraph}
                  onToggle={(e) => setShowGraph((e.currentTarget as HTMLDetailsElement).open)}
                  style={{ padding: '10px 1.5rem 0' }}
                >
                  <summary style={{ fontSize: 12.5, fontWeight: 600, color: '#3f464c', cursor: 'pointer' }}>
                    Relationship graph
                  </summary>
                  {showGraph && (
                    <div style={{ height: 320, marginTop: 8 }}>
                      <NetworkGraph evalId={selectedEvalId} onEdgeClick={() => undefined} />
                    </div>
                  )}
                </details>
                <EvaluationPanel
                  evalId={selectedEvalId}
                  section={kerSection}
                  rights={rights}
                  may={may}
                />
              </>
            ) : (
              <div style={{ padding: '2rem 1.5rem', maxWidth: 620 }}>
                <h2 style={{ fontSize: '1.05rem', margin: '0 0 6px' }}>KER {selectedKerId}</h2>
                <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.65 }}>
                  {selectedLink?.title || 'This relationship'} has not been assessed yet, so there is
                  nothing to read. Assessing it runs the same engine, against the same rubrics, as
                  assessing it on its own.
                </p>
                <button
                  onClick={() => void runKer(selectedKerId)}
                  disabled={!canAssess}
                  title={canAssess ? undefined : 'Running an assessment needs assessment rights in this project'}
                  style={{
                    fontSize: 13, padding: '7px 14px', borderRadius: 6, fontWeight: 600,
                    background: canAssess ? '#1f2328' : '#9aa0a6', color: 'white', border: 'none',
                    cursor: canAssess ? 'pointer' : 'not-allowed',
                  }}
                >Assess this relationship</button>
              </div>
            )
          ) : !record ? (
            <p style={{ padding: '2rem 1.5rem', fontSize: 13, color: '#6b7178' }}>Loading the AOP…</p>
          ) : screen === 'overview' ? (
            <AopOverview record={record} />
          ) : screen === 'pathway' ? (
            <AopPathway
              record={record}
              onRecordChange={setRecord}
              onOpenKer={(kerId) => setSelectedKerId(kerId)}
              onEvaluateKer={(kerId) => gate(() => void runKer(kerId))}
              canAssess={canAssess}
            />
          ) : (
            <AopAssessment
              record={record}
              onJobStarted={setJobId}
              beforeStart={gate}
              onOpenKer={(kerId) => setSelectedKerId(kerId)}
              canAssess={canAssess}
              canExport={canExport}
            />
          )}
        </div>
      </div>

      {showEvidence && selectedEvalId && (
        <AnchorsProvider value={anchors}>
          <EvidencePanel
            data={anchors}
            evalId={selectedEvalId}
            width={340}
            onWidthChange={() => undefined}
            onValidated={reloadAnchors}
          />
        </AnchorsProvider>
      )}
    </>
  )
}

/** The AOP as AOP-Wiki records it: title, status, abstract, background. */
function AopOverview({ record }: { record: AopEvaluationRecord }) {
  const pills = [record.status?.oecd_status, record.status?.saaop_status,
                 record.status?.wiki_development_status]
    .filter((s): s is string => !!s && !!s.trim())
  return (
    <div style={{ padding: '1.25rem 1.5rem 2rem', maxWidth: 860 }}>
      <h2 style={{ fontSize: '1.15rem', margin: '0 0 6px' }}>{record.title}</h2>
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 12 }}>
        {pills.map((s) => (
          <span key={s} style={{
            fontSize: 11, padding: '2px 8px', borderRadius: 999, background: '#fcfcfb',
            border: '1px solid #d7d9d3', color: '#4b5157',
          }}>{s}</span>
        ))}
        {record.oecd_project && (
          <span style={{ fontSize: 11, color: '#6b7178' }}>OECD project {record.oecd_project}</span>
        )}
      </div>
      {record.snapshot_version && (
        <p style={{ fontSize: 11.5, color: '#6b7178', marginBottom: 12 }}>
          Read from snapshot <code>{record.snapshot_version}</code>. Every structural field on this
          page comes from that snapshot and from no other read of AOP-Wiki.
        </p>
      )}
      {record.abstract && (
        <Block label="Abstract" text={record.abstract} />
      )}
      {record.background && (
        <Block label="Background" text={record.background} />
      )}
      {/* Through the one link helper, and not inlined: a user-authored AOP has
          no /aops/{id} page, and the header was pointing at one. */}
      <div style={{
        display: 'inline-flex', alignItems: 'center', gap: 8, marginTop: 6,
        border: '1px solid #d7d9d3', borderRadius: 6, padding: '3px 9px', background: '#f0f1ee',
      }}>
        <OriginMark origin={record.origin ?? 'aopwiki'} />
        <WikiLink
          href={aopWikiAopUrl(record.aop_id)}
          label="Open in AOP-Wiki"
          kind="aop"
        />
      </div>
    </div>
  )
}

function Block({ label, text }: { label: string; text: string }) {
  return (
    <div style={{ marginBottom: 14 }}>
      <div style={{ fontSize: 11, color: '#6b7178', fontWeight: 600, marginBottom: 2 }}>{label}</div>
      <p style={{ fontSize: 12.5, color: '#2b3136', lineHeight: 1.75, margin: 0 }}>{text}</p>
    </div>
  )
}
