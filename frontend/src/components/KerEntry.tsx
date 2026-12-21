import { useEffect, useState } from 'react'
import CustomKerBuilder, { type CustomKerSpec } from './CustomKerBuilder'
import axios from 'axios'
import { preflightSources } from '../sources'

interface Props {
  /** The payload travels with the job id so a failed run can be retried as-is. */
  onJobStarted: (jobId: string, payload: Record<string, unknown>) => void
  onExisting: (evalId: string) => void
  /** A KER id to fill in and preview at once, as when an AOP sends the reader here to assess it. */
  prefilledKerId?: string
  /** The AOP assessment this run is for: the finished run is attached to it. */
  aopEvalId?: string
}

interface TopicMeta {
  key: string
  label: string
  handbook_section: string
  kind: string
  rated: boolean
  retrieval_query_hint: string
  depends_on: string[]
}

interface SearchStrategy {
  ker_id: string
  upstream_title: string
  downstream_title: string
  /** The base query. Every corpus pass is composed from it. */
  main_query: string
  mechanism_rationale: string
  /** topic_key -> the full composed query, as the run would send it. */
  topic_queries?: Record<string, string>
  /** topic_key -> just the clause ANDed on, so the passes can be recomposed
   *  live while the base query is being edited. */
  topic_hints?: Record<string, string>
  topic_labels?: Record<string, string>
}

interface KerPreview {
  ker_id: string
  upstream_ke: { id: string; title: string }
  downstream_ke: { id: string; title: string }
  relationship_title: string
  description: string
  aop_wiki_url: string
}

// Europe PMC PUB_TYPE controlled vocabulary values
const ARTICLE_TYPE_OPTIONS = [
  { value: 'Journal Article', label: 'Research articles', description: 'Articles presenting experimental results' },
  { value: 'Review', label: 'Review articles', description: 'Reviews covering published literature' },
  { value: 'Preprint', label: 'Preprints', description: 'Not peer-reviewed' },
  { value: 'Book Chapter', label: 'Books & documents', description: 'NCBI BookShelf (limited full-text availability)' },
]

export default function KerEntry({ onJobStarted, onExisting, prefilledKerId, aopEvalId }: Props) {
  const [kerId, setKerId] = useState(prefilledKerId ?? '')
  const [loading, setLoading] = useState(false)
  const [existing, setExisting] = useState<{ id: string; version: number; created_at: string }[] | null>(null)
  const [topics, setTopics] = useState<TopicMeta[]>([])
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [articleTypes, setArticleTypes] = useState<Set<string>>(new Set(['Journal Article']))
  const [dateWindowYears, setDateWindowYears] = useState<number | ''>( 15)
  const [useStatementBank, setUseStatementBank] = useState(true)

  // KER confirmation state
  const [kerPreview, setKerPreview] = useState<KerPreview | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewError, setPreviewError] = useState<string | null>(null)

  // Set once the reader has seen what is already stored and chosen to run
  // anyway. Until then the search strategy is not built: composing it is a
  // model call, and spending one to then be told "11 versions exist" is money
  // and a minute for nothing.
  const [newRunChosen, setNewRunChosen] = useState(false)
  // Two-step search-strategy state
  const [strategy, setStrategy] = useState<SearchStrategy | null>(null)
  // A manually entered relationship, once both endpoints are reconciled.
  const [customKer, setCustomKer] = useState<CustomKerSpec | null>(null)
  const [strategyLoading, setStrategyLoading] = useState(false)
  const [editedQuery, setEditedQuery] = useState('')

  useEffect(() => {
    axios.get('/api/topics').then((r) => {
      const t: TopicMeta[] = r.data.topics || []
      setTopics(t)
      setSelected(new Set(t.map((x) => x.key)))
    }).catch(() => { /* topics optional */ })
  }, [])

  const allSelected = topics.length > 0 && selected.size === topics.length

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(topics.map((t) => t.key)))
  }

  function toggle(key: string) {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(key)) {
        next.delete(key)
      } else {
        next.add(key)
        const t = topics.find((x) => x.key === key)
        t?.depends_on.forEach((d) => next.add(d))
      }
      return next
    })
  }

  async function fetchPreview() {
    if (!kerId.trim()) return
    setPreviewLoading(true)
    setPreviewError(null)
    setKerPreview(null)
    setExisting(null)
    try {
      const res = await axios.get(`/api/ker/${kerId.trim()}`)
      setKerPreview(res.data)
      setNewRunChosen(false)
      // What is already stored for this relationship, fetched here rather
      // than discovered by POST /evaluate after the strategy was built.
      try {
        const prior = await axios.get(`/api/evaluations/${kerId.trim()}`)
        const rows = prior.data?.evaluations || prior.data || []
        setExisting(Array.isArray(rows) && rows.length ? rows : null)
      } catch {
        setExisting(null)   // nothing stored, or the listing is unavailable
      }
    } catch (e: any) {
      const msg = e?.response?.data?.detail || `KER ${kerId.trim()} not found on AOP-Wiki.`
      setPreviewError(msg)
    } finally {
      setPreviewLoading(false)
    }
  }

  async function buildStrategy(custom: CustomKerSpec | null = null) {
    if (!custom && !kerId.trim()) return
    setCustomKer(custom)
    setStrategyLoading(true); setPreviewError(null)
    try {
      const topics_selected = allSelected ? [] : Array.from(selected)
      const article_types = articleTypes.size > 0 ? Array.from(articleTypes) : null
      const date_window_years = dateWindowYears === '' ? null : Number(dateWindowYears)
      const res = await axios.post('/api/search-strategy', {
        ker_id: custom ? '' : kerId.trim(), custom_ker: custom,
        topics_selected, article_types, date_window_years,
      })
      setStrategy(res.data)
      setEditedQuery(res.data.main_query || '')
    } catch (e: any) {
      setPreviewError(e?.response?.data?.detail || 'Failed to build the search strategy.')
    } finally {
      setStrategyLoading(false)
    }
  }

  // Arriving with a KER id (from the AOP workspace) shows its preview without a click.
  useEffect(() => { if (prefilledKerId) void fetchPreview() }, [])  // eslint-disable-line react-hooks/exhaustive-deps

  async function submit(forceNew = false) {
    if (!customKer && !kerId.trim()) return
    setLoading(true)
    try {
      const block = await preflightSources()
      if (block) { setPreviewError(block); return }
      const topics_selected = allSelected ? [] : Array.from(selected)
      const article_types = articleTypes.size > 0 ? Array.from(articleTypes) : null
      const date_window_years = dateWindowYears === '' ? null : Number(dateWindowYears)
      const payload = {
        ker_id: customKer ? '' : kerId.trim(),
        custom_ker: customKer,
        // `newRunChosen` carries the decision made in the existing-versions
        // panel. Without it the Confirm button posted force_new=false, the
        // backend answered "existing", and the screen bounced straight back to
        // the panel the reader had already clicked through — the run never
        // started and nothing said why.
        force_new: forceNew || newRunChosen || !!aopEvalId,
        topics_selected,
        article_types,
        date_window_years,
        use_statement_bank: useStatementBank,
        search_query: strategy ? editedQuery : null,
        ...(aopEvalId ? { aop_eval_id: aopEvalId } : {}),
      }
      const res = await axios.post('/api/evaluate', payload)
      if (res.data.status === 'existing') {
        setExisting(res.data.evaluations)
      } else {
        onJobStarted(res.data.job_id, payload)
      }
    } catch (e: any) {
      // Previously there was no catch at all: a refused start reset the
      // button and said nothing, which reads as "the click did nothing".
      setPreviewError(
        e?.response?.data?.detail
        || 'Could not start the assessment. The backend refused the request.',
      )
    } finally {
      setLoading(false)
    }
  }

  const inputStyle = { flex: 1, padding: '0.6rem 1rem', borderRadius: 6, border: '1px solid #c9ccc6', fontSize: 15 }
  const sectionStyle = { border: '1px solid #e4e5e0', borderRadius: 8, padding: '1rem', marginBottom: 16 }

  return (
    <div style={{ maxWidth: 640, margin: '4rem auto', padding: '0 1rem' }}>
      <h2 style={{ marginBottom: '1.5rem', fontSize: '1.5rem' }}>Assess a Key Event Relationship</h2>

      {/* KER ID input */}
      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        <input
          value={kerId}
          onChange={(e) => { setKerId(e.target.value); setKerPreview(null); setPreviewError(null); setStrategy(null) }}
          onKeyDown={(e) => e.key === 'Enter' && fetchPreview()}
          placeholder="KER ID (e.g. 123)"
          style={inputStyle}
        />
        <button
          onClick={fetchPreview}
          disabled={previewLoading || !kerId.trim()}
          style={{ padding: '0.6rem 1.4rem', borderRadius: 6, background: '#1f2328', color: 'white', border: 'none', cursor: 'pointer', fontSize: 15 }}
        >
          {previewLoading ? '…' : 'Assess'}
        </button>
      </div>

      {/* Preview error */}
      {previewError && (
        <div style={{ background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 6, padding: '10px 14px', color: '#8d3621', fontSize: 13, marginBottom: 12 }}>
          {previewError}
        </div>
      )}

      {existing && !newRunChosen && (
        <div style={{ marginTop: '1rem', border: '1px solid #e4e5e0', borderRadius: 8, padding: '1rem' }}>
          <p style={{ marginBottom: 4, fontWeight: 600 }}>
            {existing.length} existing assessment{existing.length === 1 ? '' : 's'} of this relationship
          </p>
          <p style={{ marginTop: 0, marginBottom: 12, fontSize: 12.5, color: '#6b7178', lineHeight: 1.55 }}>
            Open one, or start a new run — a new run is stored as its own
            version and leaves these untouched.
          </p>
          {existing.map((e) => (
            <div key={e.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <span style={{ fontSize: 13, color: '#4b5157' }}>v{e.version} · {new Date(e.created_at).toLocaleDateString()}</span>
              <button
                onClick={() => onExisting(e.id)}
                style={{ fontSize: 13, padding: '0.3rem 0.8rem', borderRadius: 4, background: '#3f464c', color: 'white', border: 'none', cursor: 'pointer' }}
              >
                Open
              </button>
            </div>
          ))}
          <button
            onClick={() => setNewRunChosen(true)}
            title="Set up a new run: you will see the search strategy before anything is spent"
            style={{ marginTop: 8, width: '100%', padding: '0.5rem', borderRadius: 6, background: '#f6f7f4', border: '1px solid #c9ccc6', cursor: 'pointer', fontSize: 14 }}
          >
            Run a new evaluation
          </button>
        </div>
      )}

      {/* KER confirmation card */}
      {kerPreview && (!existing || newRunChosen) && (
        <div style={{ border: '1px solid #d7d9d3', borderRadius: 10, padding: '1.2rem', marginBottom: 16, background: '#f0f1ee' }}>
          <div style={{ fontSize: 12, color: '#2b3136', marginBottom: 6, textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>
            Confirm KER
          </div>
          <div style={{ fontSize: 15, fontWeight: 700, color: '#1f2328', marginBottom: 8 }}>
            {kerPreview.upstream_ke.title}
            <span style={{ color: '#3f464c', margin: '0 8px' }}>→</span>
            {kerPreview.downstream_ke.title}
          </div>
          <a href={kerPreview.aop_wiki_url} target="_blank" rel="noreferrer" style={{ fontSize: 12, color: '#3f464c' }}>
            View on AOP-Wiki ↗
          </a>
          {!strategy ? (
            <div style={{ display: 'flex', gap: 8, marginTop: 14 }}>
              <button
                onClick={() => buildStrategy(null)}
                disabled={strategyLoading}
                style={{ flex: 1, padding: '0.6rem 1rem', borderRadius: 6, background: '#1f2328', color: 'white', border: 'none', cursor: 'pointer', fontSize: 14, fontWeight: 600 }}
              >
                {strategyLoading ? 'Building search strategy…' : 'Confirm & Build Search Strategy'}
              </button>
              <button
                onClick={() => { setKerPreview(null); setPreviewError(null); setStrategy(null) }}
                style={{ padding: '0.6rem 1rem', borderRadius: 6, background: '#f6f7f4', border: '1px solid #c9ccc6', cursor: 'pointer', fontSize: 14 }}
              >
                Change KER
              </button>
            </div>
          ) : (
            <div style={{ marginTop: 14, borderTop: '1px solid #d7d9d3', paddingTop: 12 }}>
              <div style={{ fontSize: 12, color: '#2b3136', marginBottom: 6, textTransform: 'uppercase', letterSpacing: '0.05em', fontWeight: 600 }}>
                Review & edit search strategy
              </div>
              <label style={{ fontSize: 12, color: '#4b5157', fontWeight: 600 }}>
                Base Europe PMC query — every pass is built from this
              </label>
              <textarea
                value={editedQuery}
                onChange={(e) => setEditedQuery(e.target.value)}
                rows={3}
                style={{ width: '100%', fontSize: 12, fontFamily: 'monospace', padding: 8, borderRadius: 6, border: '1px solid #c9ccc6', marginTop: 4, marginBottom: 8, boxSizing: 'border-box' }}
              />

              {/* The derived passes.
                  Recomposed from the edited base using the same clauses the
                  run ANDs on, so what is shown is what will be sent. Showing
                  only the base hid five of the six queries a run actually
                  makes, and an edit to the base silently changed all of
                  them. */}
              {strategy?.topic_hints && Object.keys(strategy.topic_hints).length > 0 && (
                <details style={{ marginBottom: 10 }}>
                  <summary style={{ fontSize: 12, color: '#4b5157', fontWeight: 600, cursor: 'pointer' }}>
                    {Object.keys(strategy.topic_hints).length} further pass
                    {Object.keys(strategy.topic_hints).length === 1 ? '' : 'es'} built from it
                  </summary>
                  <p style={{ fontSize: 11.5, color: '#6b7178', lineHeight: 1.55, margin: '8px 0' }}>
                    Each axis whose evidence the base query cannot reach gets
                    its own pass: the base, ANDed with that axis's clause.
                    These update as you edit above and are not separately
                    editable — editing the base is how you change them all.
                  </p>
                  {Object.entries(strategy.topic_hints).map(([key, hint]) => (
                    <div key={key} style={{ marginBottom: 8 }}>
                      <div style={{ fontSize: 11.5, color: '#3f464c', fontWeight: 600 }}>
                        {strategy.topic_labels?.[key] || key}
                      </div>
                      <code style={{
                        display: 'block', fontSize: 11, background: '#fcfcfb',
                        border: '1px solid #e4e5e0', borderRadius: 5,
                        padding: '6px 8px', whiteSpace: 'pre-wrap',
                        wordBreak: 'break-word', color: '#4b5157',
                      }}>
                        ({editedQuery}) AND {hint}
                      </code>
                    </div>
                  ))}
                </details>
              )}
              {strategy.mechanism_rationale && (
                <p style={{ fontSize: 11, color: '#6b7178', marginBottom: 8 }}>
                  <strong>Mechanism rationale:</strong> {strategy.mechanism_rationale}
                </p>
              )}
              <div style={{ display: 'flex', gap: 8 }}>
                <button
                  onClick={() => submit()}
                  disabled={loading || !editedQuery.trim()}
                  style={{ flex: 1, padding: '0.6rem 1rem', borderRadius: 6, background: '#1f2328', color: 'white', border: 'none', cursor: 'pointer', fontSize: 14, fontWeight: 600 }}
                >
                  {loading ? '…' : 'Confirm & Run Assessment'}
                </button>
                <button
                  onClick={() => setStrategy(null)}
                  style={{ padding: '0.6rem 1rem', borderRadius: 6, background: '#f6f7f4', border: '1px solid #c9ccc6', cursor: 'pointer', fontSize: 14 }}
                >
                  ← Back
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Manual key-event entry, reconciled against AOP-Wiki before use. */}
      <div style={sectionStyle}>
        <strong style={{ fontSize: 14 }}>Custom KER</strong>
        <p style={{ fontSize: 12.5, color: '#4b5157', lineHeight: 1.6, margin: '6px 0 10px' }}>
          A relationship may join an AOP-Wiki key event to one you define. Each endpoint is first
          searched against the AOP-Wiki key events in the loaded snapshot, and an existing event is
          offered for adoption: re-typing an event that already exists creates a second entity that
          cannot be exported against the authored page, compared with the wiki's own assessment, or
          matched by Evidence to the same event assessed earlier. Defining a custom event
          stays possible, with the reason recorded alongside the assessment.
        </p>
        <CustomKerBuilder
          onRun={(spec) => buildStrategy(spec)}
          onUseExisting={(id) => {
            setCustomKer(null)
            setKerId(id)
            setStrategy(null)
            setKerPreview(null)
            setPreviewError(null)
            window.scrollTo({ top: 0, behavior: 'smooth' })
          }}
          running={strategyLoading}
        />
      </div>

      {/* Topics to evaluate */}
      {topics.length > 0 && (
        <div style={sectionStyle}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 10 }}>
            <strong style={{ fontSize: 14 }}>Topics to evaluate</strong>
            <label style={{ fontSize: 13, color: '#3f464c', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <input type="checkbox" checked={allSelected} onChange={toggleAll} />
              Evaluate all topics
            </label>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
            {topics.map((t) => (
              <label key={t.key} style={{ fontSize: 13, color: '#4b5157', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <input type="checkbox" checked={selected.has(t.key)} onChange={() => toggle(t.key)} />
                <span>{t.label}</span>
                {/* Handbook section references are deliberately NOT shown in the UI.
                    `handbook_section` still comes from the registry payload and is never
                    hard-coded in the frontend, so provenance stays correct in the data. */}
              </label>
            ))}
          </div>
          <p style={{ fontSize: 11, color: '#9aa0a6', marginTop: 8 }}>
            Synthesis topics automatically include the modules they depend on.
          </p>
        </div>
      )}

      {/* Evidence filters */}
      <div style={sectionStyle}>
        <strong style={{ fontSize: 14 }}>Evidence filters</strong>

        <div style={{ marginTop: 10, marginBottom: 10 }}>
          <div style={{ fontSize: 13, color: '#4b5157', marginBottom: 6, fontWeight: 600 }}>Publication type (Europe PMC PUB_TYPE)</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
            {ARTICLE_TYPE_OPTIONS.map((opt) => (
              <label key={opt.value} style={{ fontSize: 13, color: '#4b5157', cursor: 'pointer', display: 'inline-flex', alignItems: 'flex-start', gap: 6 }}>
                <input
                  type="checkbox"
                  checked={articleTypes.has(opt.value)}
                  onChange={() => setArticleTypes(prev => {
                    const next = new Set(prev)
                    next.has(opt.value) ? next.delete(opt.value) : next.add(opt.value)
                    return next
                  })}
                  style={{ marginTop: 2 }}
                />
                <span>
                  {opt.label}
                  <span style={{ color: '#9aa0a6', fontSize: 11, display: 'block' }}>{opt.description}</span>
                </span>
              </label>
            ))}
          </div>
          <p style={{ fontSize: 11, color: '#9aa0a6', marginTop: 8, marginBottom: 0 }}>
            No selection = all types.
          </p>
        </div>

        {/* Date window */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 10, borderTop: '1px solid #f6f7f4', paddingTop: 10 }}>
          <label style={{ fontSize: 13, color: '#4b5157', whiteSpace: 'nowrap' }}>
            Publication date window (years back, blank = no limit)
          </label>
          <input
            type="number"
            min={1}
            max={100}
            value={dateWindowYears}
            onChange={(e) => setDateWindowYears(e.target.value === '' ? '' : Number(e.target.value))}
            placeholder="15"
            style={{ width: 72, padding: '4px 8px', borderRadius: 6, border: '1px solid #c9ccc6', fontSize: 13 }}
          />
        </div>

        {/* Statement bank reuse */}
        <div style={{ marginTop: 10, borderTop: '1px solid #f6f7f4', paddingTop: 10 }}>
          <label style={{ fontSize: 13, color: '#3f464c', cursor: 'pointer', display: 'inline-flex', alignItems: 'flex-start', gap: 6 }}>
            <input type="checkbox" checked={useStatementBank} onChange={(e) => setUseStatementBank(e.target.checked)} style={{ marginTop: 2 }} />
            <span>Reuse prior evidence from the statement bank
              <span style={{ display: 'block', fontSize: 11, color: '#9aa0a6' }}>Seed the assessment with grounded statements from mechanistically-similar KERs. Uncheck to assess only from freshly retrieved literature.</span>
            </span>
          </label>
        </div>
      </div>

    </div>
  )
}
