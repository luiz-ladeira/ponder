import { useState, useEffect, useRef } from 'react'
import axios from 'axios'
import { openStream } from '../session'

const SPEED_PRESETS: Record<string, { max_full_text: number; max_iter: number; max_stmts_per_key: number }> = {
  fast:     { max_full_text: 25, max_iter: 20, max_stmts_per_key: 10 },
  balanced: { max_full_text: 40, max_iter: 30, max_stmts_per_key: 12 },
  thorough: { max_full_text: 60, max_iter: 40, max_stmts_per_key: 15 },
}

type ModelOption = { id: string; label: string }

const CLAUDE_MODELS: ModelOption[] = [
  { id: "claude-sonnet-5-5", label: "Claude Sonnet 5.5 (recommended)" },
  { id: "claude-opus-5-5",   label: "Claude Opus 5.5 (slower, more thorough)" },
  { id: "claude-haiku-5-5",  label: "Claude Haiku 5.5 (fastest, lowest cost)" },
]

/** Provider UI metadata: model list, the heavy model kept out of the extraction
 *  stage, key label / placeholder and where to get a key. Claude is the only
 *  provider — the Gemini entry was removed with the provider itself. The map is
 *  kept (rather than inlined) so the model lists and the key metadata stay in one
 *  place and the shape survives if a second provider is ever added back. */
const PROVIDERS = {
  anthropic: {
    label: "Anthropic Claude",
    models: CLAUDE_MODELS,
    heavyModelId: "claude-opus-5-5",
    keyLabel: "Anthropic API Key",
    keyPlaceholder: "sk-ant-…",
    keyUrl: "https://platform.claude.com/settings/keys",
  },
} as const

type ProviderId = keyof typeof PROVIDERS

interface Status {
  llm_provider?: ProviderId
  anthropic_api_key_set?: boolean
  anthropic_model?: string
  extraction_model?: string
  verdict_model?: string
  ncbi_api_key_set: boolean
  ncbi_email_set?: boolean
  pmc_fallback_enabled?: boolean
  aopwiki_snapshot_exists: boolean
  aopwiki_snapshot_size_mb: number | null
  aopwiki_snapshot_mtime: string | null
  aopwiki_snapshot_release: string | null
  is_configured: boolean
  cap_max_articles?: number
  cap_max_full_text?: number
  cap_max_stmts_per_key?: number
  cap_max_iter?: number
  active_preset?: string | null
  recommended_caps?: {
    MAX_ARTICLES: number
    MAX_FULL_TEXT: number
    MAX_STMTS_PER_KEY: number
    MAX_ITER: number
  }
}

interface Props {
  status: Status
  onComplete: () => void
  /** When true the wizard is opened from Settings, not first run */
  isReopen?: boolean
  /** Rendered inside the app shell as a full page (no dark overlay, no card). */
  embedded?: boolean
}

type Step = 'keys' | 'aopwiki' | 'done'
const STEPS: Step[] = ['keys', 'aopwiki', 'done']

export default function SetupWizard({ status, onComplete, isReopen = false, embedded = false }: Props) {
  // Always start at 'keys' so users can review / change everything
  const [step, setStep] = useState<Step>('keys')
  const provider: ProviderId = 'anthropic'
  const [apiKey, setApiKey] = useState('')
  const [model, setModel] = useState(
    status.anthropic_model || PROVIDERS.anthropic.models[0].id,
  )
  const [extractionModel, setExtractionModel] = useState(status.extraction_model || '')
  const [verdictModel, setVerdictModel] = useState(status.verdict_model || '')
  const [ncbiKey, setNcbiKey] = useState('')
  const [ncbiEmail, setNcbiEmail] = useState('')
  const [pmcFallback, setPmcFallback] = useState(status.pmc_fallback_enabled ?? true)
  const [pmcTouched, setPmcTouched] = useState(false)
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const [downloadLines, setDownloadLines] = useState<string[]>([])
  const [downloadDone, setDownloadDone] = useState(status.aopwiki_snapshot_exists)
  const [downloadError, setDownloadError] = useState<string | null>(null)
  const [isDownloading, setIsDownloading] = useState(false)
  // Retrieval cap fields (blank = keep recommended default)
  const [capMaxArticles, setCapMaxArticles] = useState(status.cap_max_articles != null ? String(status.cap_max_articles) : '')
  const [capMaxFullText, setCapMaxFullText] = useState(status.cap_max_full_text != null ? String(status.cap_max_full_text) : '')
  const [capMaxStmts, setCapMaxStmts] = useState(status.cap_max_stmts_per_key != null ? String(status.cap_max_stmts_per_key) : '')
  const [capMaxIter, setCapMaxIter] = useState(status.cap_max_iter != null ? String(status.cap_max_iter) : '')
  const [preset, setPreset] = useState(status.active_preset || 'custom')

  const recs = status.recommended_caps

  async function saveKeys() {
    const keyAlreadySet = !!status.anthropic_api_key_set
    // Key field left blank → keep existing saved key
    if (!apiKey.trim() && !keyAlreadySet) {
      setSaveError(`${PROVIDERS[provider].keyLabel} is required.`)
      return
    }
    setSaving(true); setSaveError(null); setSaved(false)
    try {
      const payload: Record<string, string | number | boolean> = { llm_provider: provider }
      payload.anthropic_model = model
      payload.extraction_model = extractionModel
      payload.verdict_model = verdictModel
      if (apiKey.trim()) payload.anthropic_api_key = apiKey.trim()
      if (ncbiKey.trim()) payload.ncbi_api_key = ncbiKey.trim()
      if (ncbiEmail.trim()) payload.ncbi_email = ncbiEmail.trim()
      if (pmcTouched) payload.pmc_fallback = pmcFallback
      // Caps: send only non-blank values (blank = keep recommended)
      if (preset !== 'custom') payload.preset = preset
      if (capMaxArticles.trim()) payload.max_articles = parseInt(capMaxArticles, 10)
      if (capMaxFullText.trim()) payload.max_full_text = parseInt(capMaxFullText, 10)
      if (capMaxStmts.trim()) payload.max_stmts_per_key = parseInt(capMaxStmts, 10)
      if (capMaxIter.trim()) payload.max_iter = parseInt(capMaxIter, 10)
      await axios.post('/api/settings', payload)
      // In Settings the keys are the whole page: say it is saved and stay.
      if (embedded) { setSaved(true); setApiKey('') } else setStep('aopwiki')
    } catch (e: any) {
      setSaveError(e?.response?.data?.detail || 'Failed to save settings.')
    } finally {
      setSaving(false)
    }
  }

  async function startDownload() {
    setDownloadLines([]); setDownloadError(null); setIsDownloading(true)
    let res
    try {
      res = await axios.post('/api/aopwiki/download')
    } catch (e: any) {
      setDownloadError(e?.response?.data?.detail || 'Could not start the download.')
      setIsDownloading(false)
      return
    }
    // Via a ticket: EventSource cannot send the Authorization header.
    const es = await openStream(
      `/api/aopwiki/download/${res.data.job_id}/stream`)
    es.onmessage = (e) => {
      if (e.data.startsWith('[DONE]')) {
        const msg = e.data.replace('[DONE] ', '')
        if (msg.toLowerCase().includes('could not') || msg.toLowerCase().includes('error')) {
          setDownloadError(msg)
        } else {
          setDownloadDone(true)
        }
        setIsDownloading(false)
        es.close()
      } else {
        setDownloadLines((prev) => [...prev, e.data])
      }
    }
    es.onerror = () => { setDownloadError('Connection lost during download.'); setIsDownloading(false); es.close() }
  }

  return (
    <div style={embedded
      ? {}
      : {
        minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center',
        background: 'linear-gradient(135deg, #1f2328 0%, #2b3136 100%)',
      }}>
      <div style={embedded
        ? { width: '100%', maxWidth: 640 }
        : {
          background: 'white', borderRadius: 16, padding: '2.5rem',
          width: '100%', maxWidth: 520, boxShadow: '0 24px 64px rgba(0,0,0,0.3)',
        }}>
        {/* Header row. In the console the tab's own heading says this. */}
        {!embedded && <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '2rem' }}>
          <div>
            <h1 style={{ fontSize: '1.5rem', fontWeight: 800, color: '#1f2328', marginBottom: 4 }}>Ponder</h1>
            <p style={{ fontSize: 14, color: '#6b7178' }}>
              Causal relationship assessment helper for adverse outcome pathways
            </p>
          </div>
          {isReopen && (
            <button onClick={onComplete} style={{
              background: 'none', border: 'none', cursor: 'pointer',
              color: '#9aa0a6', fontSize: 20, lineHeight: 1, padding: '0 4px',
            }} title="Close settings">✕</button>
          )}
        </div>}

        {/* Clickable step indicators */}
        {!embedded && <StepIndicator step={step} onNavigate={setStep}
          keySet={!!status.anthropic_api_key_set} />}

        {step === 'keys' && (
          <KeysStep
            embedded={embedded} saved={saved}
            provider={provider}
            apiKey={apiKey} setApiKey={setApiKey}
            model={model} setModel={setModel}
            extractionModel={extractionModel} setExtractionModel={setExtractionModel}
            verdictModel={verdictModel} setVerdictModel={setVerdictModel}
            preset={preset} setPreset={setPreset}
            ncbiKey={ncbiKey} setNcbiKey={setNcbiKey}
            ncbiEmail={ncbiEmail} setNcbiEmail={setNcbiEmail} emailAlreadySet={!!status.ncbi_email_set}
            pmcFallback={pmcFallback} setPmcFallback={(v) => { setPmcFallback(v); setPmcTouched(true) }}
            saving={saving} error={saveError}
            keyAlreadySet={!!status.anthropic_api_key_set}
            onSave={saveKeys}
            capMaxArticles={capMaxArticles} setCapMaxArticles={setCapMaxArticles}
            capMaxFullText={capMaxFullText} setCapMaxFullText={setCapMaxFullText}
            capMaxStmts={capMaxStmts} setCapMaxStmts={setCapMaxStmts}
            capMaxIter={capMaxIter} setCapMaxIter={setCapMaxIter}
            recommendedCaps={recs}
          />
        )}
        {step === 'aopwiki' && (
          <AopWikiStep
            alreadyExists={downloadDone}
            existingSize={status.aopwiki_snapshot_size_mb}
            existingDate={status.aopwiki_snapshot_mtime}
            downloadLines={downloadLines}
            downloadError={downloadError}
            downloading={isDownloading}
            onDownload={startDownload}
            onBack={() => setStep('keys')}
            onContinue={() => setStep('done')}
          />
        )}
        {step === 'done' && (
          <DoneStep isReopen={isReopen} onBack={() => setStep('aopwiki')} onEnter={onComplete} />
        )}
      </div>
    </div>
  )
}

// ── Step indicator (clickable) ─────────────────────────────────────────────

function StepIndicator({
  step, onNavigate, keySet,
}: {
  step: Step
  onNavigate: (s: Step) => void
  keySet: boolean
}) {
  const steps: { key: Step; label: string }[] = [
    { key: 'keys', label: 'API Keys' },
    { key: 'aopwiki', label: 'AOP-Wiki' },
    { key: 'done', label: 'Ready' },
  ]
  const idx = STEPS.indexOf(step)

  function canNavigateTo(targetStep: Step) {
    // Can always go back; can go forward only if key is set
    const targetIdx = STEPS.indexOf(targetStep)
    if (targetIdx <= idx) return true
    if (targetStep === 'aopwiki' && keySet) return true
    return false
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', marginBottom: '2rem' }}>
      {steps.map((s, i) => {
        const isActive = s.key === step
        const isDone = i < idx
        const clickable = canNavigateTo(s.key) && !isActive
        return (
          <div key={s.key} style={{ display: 'flex', alignItems: 'center', flex: 1 }}>
            <button
              onClick={() => clickable && onNavigate(s.key)}
              style={{
                display: 'flex', alignItems: 'center', gap: 6,
                background: 'none', border: 'none', padding: 0,
                cursor: clickable ? 'pointer' : 'default',
                opacity: clickable || isActive ? 1 : 0.5,
              }}
              title={clickable ? `Go to ${s.label}` : undefined}
            >
              <div style={{
                width: 28, height: 28, borderRadius: '50%', flexShrink: 0,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                background: isDone || isActive ? '#1f2328' : '#e4e5e0',
                color: isDone || isActive ? 'white' : '#9aa0a6',
                fontSize: 12, fontWeight: 700,
                boxShadow: isActive ? '0 0 0 3px #d7d9d3' : 'none',
              }}>
                {isDone ? '✓' : i + 1}
              </div>
              <span style={{
                fontSize: 12,
                color: isActive ? '#1f2328' : isDone ? '#4b5157' : '#9aa0a6',
                fontWeight: isActive ? 700 : 400,
                textDecoration: clickable ? 'underline' : 'none',
                textUnderlineOffset: 2,
              }}>
                {s.label}
              </span>
            </button>
            {i < steps.length - 1 && (
              <div style={{ flex: 1, height: 1, background: i < idx ? '#1f2328' : '#e4e5e0', margin: '0 8px' }} />
            )}
          </div>
        )
      })}
    </div>
  )
}

// ── Keys step ─────────────────────────────────────────────────────────────

function Tooltip({ text }: { text: string }) {
  const [show, setShow] = useState(false)
  return (
    <span
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
      // Hover alone leaves the help unreachable by keyboard and unopenable on a
      // touch screen; focus and tap open it too.
      onFocus={() => setShow(true)}
      onBlur={() => setShow(false)}
      onClick={() => setShow((v) => !v)}
      tabIndex={0}
      role="button"
      aria-label="Help"
      title={text}
      style={{ position: 'relative', display: 'inline-block', marginLeft: 4, cursor: 'help', color: '#9aa0a6', fontSize: 12 }}
    >
      ?
      {show && (
        <span style={{
          position: 'absolute', bottom: '130%', left: '50%', transform: 'translateX(-50%)',
          background: '#2b3136', color: '#fcfcfb', padding: '6px 10px', borderRadius: 6,
          fontSize: 12, lineHeight: 1.45, fontWeight: 400,
          width: 'max-content', maxWidth: 240, whiteSpace: 'normal', textAlign: 'left',
          zIndex: 100, boxShadow: '0 4px 12px rgba(0,0,0,0.3)',
        }}>
          {text}
        </span>
      )}
    </span>
  )
}

function KeysStep({ embedded, saved, provider, apiKey, setApiKey, model, setModel,
  extractionModel, setExtractionModel, verdictModel, setVerdictModel, preset, setPreset, ncbiKey, setNcbiKey,
  ncbiEmail, setNcbiEmail, emailAlreadySet, pmcFallback, setPmcFallback,
  saving, error, keyAlreadySet, onSave,
  capMaxArticles, setCapMaxArticles, capMaxFullText, setCapMaxFullText,
  capMaxStmts, setCapMaxStmts, capMaxIter, setCapMaxIter,
  recommendedCaps }: {
  /** In Settings: the button only saves. */
  embedded: boolean
  saved: boolean
  provider: ProviderId
  apiKey: string; setApiKey: (v: string) => void
  model: string; setModel: (v: string) => void
  extractionModel: string; setExtractionModel: (v: string) => void
  verdictModel: string; setVerdictModel: (v: string) => void
  preset: string; setPreset: (v: string) => void
  ncbiKey: string; setNcbiKey: (v: string) => void
  ncbiEmail: string; setNcbiEmail: (v: string) => void; emailAlreadySet: boolean
  pmcFallback: boolean; setPmcFallback: (v: boolean) => void
  saving: boolean; error: string | null
  keyAlreadySet: boolean
  onSave: () => void
  capMaxArticles: string; setCapMaxArticles: (v: string) => void
  capMaxFullText: string; setCapMaxFullText: (v: string) => void
  capMaxStmts: string; setCapMaxStmts: (v: string) => void
  capMaxIter: string; setCapMaxIter: (v: string) => void
  recommendedCaps?: { MAX_ARTICLES: number; MAX_FULL_TEXT: number; MAX_STMTS_PER_KEY: number; MAX_ITER: number } | undefined
}) {
  // Focus the key field once, without scrolling the window (the top bar must stay in view).
  const keyInput = useRef<HTMLInputElement>(null)
  useEffect(() => { keyInput.current?.focus({ preventScroll: true }) }, [])
  return (
    <div>
      <h2 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: 4 }}>API Keys</h2>
      <p style={{ fontSize: 13, color: '#6b7178', marginBottom: '1.5rem' }}>
        These are the installation&apos;s keys, shared by everyone who has none of their own. They are stored encrypted in <code>data/settings.json</code> on this server and sent only to the respective APIs. A key you set for yourself from the account menu is kept separately, in the encrypted secrets store.
      </p>

      <label style={{ ...labelStyle, marginTop: '1rem' }}>
        {PROVIDERS[provider].keyLabel} <span style={{ color: '#8d3621' }}>*</span>
        <a href={PROVIDERS[provider].keyUrl} target="_blank" rel="noreferrer"
          style={{ fontSize: 11, color: '#3f464c', marginLeft: 8, fontWeight: 400 }}>
          Get key →
        </a>
      </label>
      <input
        type="password"
        value={apiKey}
        onChange={(e) => setApiKey(e.target.value)}
        onKeyDown={(e) => e.key === 'Enter' && onSave()}
        placeholder={keyAlreadySet ? '(saved — enter new key to replace)' : PROVIDERS[provider].keyPlaceholder}
        style={inputStyle}
        ref={keyInput}
      />

      <label style={{ ...labelStyle, marginTop: '1rem' }}>Model</label>
      <select value={model} onChange={(e) => setModel(e.target.value)}
        style={{ ...inputStyle, fontFamily: 'system-ui', cursor: 'pointer' }}>
        {PROVIDERS[provider].models.map(m => (
          <option key={m.id} value={m.id}>{m.label}</option>
        ))}
      </select>

      <label style={{ ...labelStyle, marginTop: '1rem' }}>Speed preset</label>
      <select value={preset} onChange={(e) => {
        const p = e.target.value
        setPreset(p)
        const b = SPEED_PRESETS[p]
        if (b) {
          setCapMaxFullText(String(b.max_full_text))
          setCapMaxIter(String(b.max_iter))
          setCapMaxStmts(String(b.max_stmts_per_key))
        }
      }} style={{ ...inputStyle, fontFamily: 'system-ui', cursor: 'pointer' }}>
        <option value='custom'>Custom (use the retrieval limits below)</option>
        <option value='fast'>Fast — full-text 25, iters 20, statements/axis 10</option>
        <option value='balanced'>Balanced — full-text 40, iters 30, statements/axis 12</option>
        <option value='thorough'>Thorough — full-text 60, iters 40, statements/axis 15</option>
      </select>
      <p style={{ fontSize: 11, color: '#9aa0a6', margin: '4px 0 0' }}>
        A preset fills the retrieval limits below (individually overridable) and sets the gather-shard count.
      </p>

      {/* Advanced per-stage model routing (latency). Blank = use the main model above. */}
      <details style={{ marginTop: '0.75rem' }}>
        <summary style={{ fontSize: 12, color: '#6b7178', cursor: 'pointer' }}>
          Advanced: per-stage models (faster runs)
        </summary>
        <p style={{ fontSize: 12, color: '#9aa0a6', margin: '6px 0' }}>
          Route the fast evidence-gathering and study-extraction stages to a smaller model
          and keep the reasoning (ratings + topics) on a larger one. Leave blank to use the
          main model for everything. The extraction stage never runs on the largest model.
        </p>
        <label style={{ ...labelStyle, marginTop: '0.5rem' }}>Extraction model (gather + study extraction)</label>
        <select value={extractionModel} onChange={(e) => setExtractionModel(e.target.value)}
          style={{ ...inputStyle, fontFamily: 'system-ui', cursor: 'pointer' }}>
          <option value=''>Same as main model</option>
          {PROVIDERS[provider].models.filter(m => m.id !== PROVIDERS[provider].heavyModelId).map(m => (
            <option key={m.id} value={m.id}>{m.label}</option>
          ))}
        </select>
        <label style={{ ...labelStyle, marginTop: '0.5rem' }}>Verdict model (ratings + prose topics)</label>
        <select value={verdictModel} onChange={(e) => setVerdictModel(e.target.value)}
          style={{ ...inputStyle, fontFamily: 'system-ui', cursor: 'pointer' }}>
          <option value=''>Same as main model</option>
          {PROVIDERS[provider].models.map(m => (
            <option key={m.id} value={m.id}>{m.label}</option>
          ))}
        </select>
      </details>

      <label style={{ ...labelStyle, marginTop: '1rem' }}>
        NCBI API Key{' '}
        <span style={{ color: '#9aa0a6', fontWeight: 400 }}>(optional - raises the Europe PMC rate limit and the NCBI PMC download rate from 3 to 10 requests per second)</span>
        <a href="https://www.ncbi.nlm.nih.gov/account/" target="_blank" rel="noreferrer"
          style={{ fontSize: 11, color: '#3f464c', marginLeft: 8, fontWeight: 400 }}>
          Get key →
        </a>
      </label>
      <input
        type="password"
        value={ncbiKey}
        onChange={(e) => setNcbiKey(e.target.value)}
        onKeyDown={(e) => e.key === 'Enter' && onSave()}
        placeholder="(optional)"
        style={inputStyle}
      />

      <label htmlFor="ncbi-email" style={{ ...labelStyle, marginTop: '1rem' }}>NCBI contact email (optional)</label>
      <input
        id="ncbi-email"
        type="email"
        value={ncbiEmail}
        onChange={(e) => setNcbiEmail(e.target.value)}
        onKeyDown={(e) => e.key === 'Enter' && onSave()}
        placeholder={emailAlreadySet ? '(saved - enter a new address to replace)' : '(optional)'}
        aria-describedby="ncbi-email-help"
        autoComplete="off"
        style={inputStyle}
      />
      <p id="ncbi-email-help" style={{ fontSize: 11, color: '#9aa0a6', margin: '4px 0 0' }}>
        NCBI asks automated clients to give a contact email so they can reach you before blocking a client that misbehaves. Leave it empty if you prefer; Ponder works without it. The email is sent to NCBI only, with paper download requests, and is never shown again after saving.
      </p>

      <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, fontWeight: 600, marginTop: '1rem' }}>
        <input type="checkbox" checked={pmcFallback} aria-describedby="pmc-fallback-help"
               onChange={(e) => setPmcFallback(e.target.checked)} />
        Download papers from NCBI PMC when Europe PMC full text is down
      </label>
      <p id="pmc-fallback-help" style={{ fontSize: 11, color: '#9aa0a6', margin: '4px 0 0' }}>
        Searches always use Europe PMC. This only changes where the text of papers that Europe PMC already lists as open access with an allowed licence is downloaded from, and every run records which source each paper came from.
      </p>

      {/* Retrieval limits section */}
      <div style={{ marginTop: '1.5rem', borderTop: '1px solid #e4e5e0', paddingTop: '1rem' }}>
        <h3 style={{ fontSize: '0.95rem', fontWeight: 700, color: '#1f2328', marginBottom: 4 }}>
          Retrieval limits
        </h3>
        <p style={{ fontSize: 12, color: '#6b7178', marginBottom: '0.75rem' }}>
          Higher values = more thorough but slower and higher API cost.
          Caps reset to the recommended values at the start of each session; edit any field to override for the current session.
        </p>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem' }}>
          <div>
            <label style={{ ...labelStyle, fontSize: 12 }}>
              Articles searched
              <Tooltip text="Maximum number of articles retrieved from Europe PMC for this KER. Allowed range: 1–500." />
            </label>
            <input
              type="number"
              value={capMaxArticles}
              onChange={(e) => setCapMaxArticles(e.target.value)}
              placeholder={recommendedCaps ? `recommended: ${recommendedCaps.MAX_ARTICLES}` : 'recommended'}
              style={{ ...inputStyle, fontFamily: 'system-ui', fontSize: 13 }}
              min={1} max={500}
            />
          </div>
          <div>
            <label style={{ ...labelStyle, fontSize: 12 }}>
              Full texts retrieved
              <Tooltip text="Top-N articles (by search rank) for which full-text XML is fetched and indexed. Allowed range: 1–500." />
            </label>
            <input
              type="number"
              value={capMaxFullText}
              onChange={(e) => setCapMaxFullText(e.target.value)}
              placeholder={recommendedCaps ? `recommended: ${recommendedCaps.MAX_FULL_TEXT}` : 'recommended'}
              style={{ ...inputStyle, fontFamily: 'system-ui', fontSize: 13 }}
              min={1} max={500}
            />
          </div>
          <div>
            <label style={{ ...labelStyle, fontSize: 12 }}>
              Statements per consideration
              <Tooltip text="Maximum grounded statements collected per tailored-BH consideration (biological plausibility, essentiality, empirical support). Allowed range: 1–100." />
            </label>
            <input
              type="number"
              value={capMaxStmts}
              onChange={(e) => setCapMaxStmts(e.target.value)}
              placeholder={recommendedCaps ? `recommended: ${recommendedCaps.MAX_STMTS_PER_KEY}` : 'recommended'}
              style={{ ...inputStyle, fontFamily: 'system-ui', fontSize: 13 }}
              min={1} max={60}
            />
          </div>
          <div>
            <label style={{ ...labelStyle, fontSize: 12 }}>
              Max assessment iterations
              <Tooltip text="Maximum LLM function-calling iterations in the evidence-gathering loop. Allowed range: 1–100." />
            </label>
            <input
              type="number"
              value={capMaxIter}
              onChange={(e) => setCapMaxIter(e.target.value)}
              placeholder={recommendedCaps ? `recommended: ${recommendedCaps.MAX_ITER}` : 'recommended'}
              style={{ ...inputStyle, fontFamily: 'system-ui', fontSize: 13 }}
              min={1} max={100}
            />
          </div>
        </div>
      </div>


      {error && (
        <div style={{ marginTop: 12, padding: '8px 12px', background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 6, color: '#8d3621', fontSize: 13 }}>
          {error}
        </div>
      )}

      {saved && (
        <div role="status" style={{ marginTop: 12, padding: '8px 12px', background: '#f0f1ee', border: '1px solid #c9ccc6', borderRadius: 6, color: '#3f464c', fontSize: 13 }}>
          Settings saved. They apply to the next assessment.
        </div>
      )}

      <button
        onClick={onSave}
        disabled={saving || (!apiKey.trim() && !keyAlreadySet)}
        style={{ ...btnPrimary, marginTop: '1.5rem', width: '100%' }}
      >
        {saving ? 'Saving…' : embedded ? 'Save' : 'Save & Continue →'}
      </button>
    </div>
  )
}

// ── AOP-Wiki step ─────────────────────────────────────────────────────────

interface SnapshotCurrency {
  exists: boolean
  local_release: string | null
  local_release_known: boolean
  latest_quarterly: string | null
  latest_url: string | null
  outdated: boolean
  error: string | null
}

function AopWikiStep({ alreadyExists, existingSize, existingDate, downloadLines,
  downloadError, downloading, onDownload, onBack, onContinue }: {
  alreadyExists: boolean; existingSize: number | null; existingDate: string | null
  downloadLines: string[]; downloadError: string | null; downloading: boolean
  onDownload: () => void; onBack: () => void; onContinue: () => void
}) {
  const [currency, setCurrency] = useState<SnapshotCurrency | null>(null)
  useEffect(() => {
    let cancelled = false
    if (alreadyExists && !downloading) {
      axios.get('/api/aopwiki/latest')
        .then((r) => { if (!cancelled) setCurrency(r.data) })
        .catch(() => { if (!cancelled) setCurrency(null) })
    }
    return () => { cancelled = true }
  }, [alreadyExists, downloading])
  const outdated = currency?.outdated === true

  return (
    <div>
      <h2 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: 4 }}>AOP-Wiki Snapshot</h2>
      <p style={{ fontSize: 13, color: '#6b7178', marginBottom: '1.5rem' }}>
        Used as a <strong>structure-only</strong> source (KE titles, descriptions, biological context).
        A local snapshot makes lookups fast and reproducible.
      </p>

      {alreadyExists && !downloading && (
        <div style={{ padding: '10px 14px', background: outdated ? '#f6f7f4' : '#f0f1ee', border: `1px solid ${outdated ? '#d7d9d3' : '#c9ccc6'}`, borderRadius: 8, marginBottom: outdated ? 8 : 16, fontSize: 13 }}>
          <strong style={{ color: outdated ? '#3f464c' : '#3f464c' }}>{outdated ? '⚠ Snapshot present' : '✓ Snapshot up to date'}</strong>
          {existingSize && <span style={{ color: '#6b7178' }}> · {existingSize} MB</span>}
          {currency?.local_release_known
            ? <span style={{ color: '#6b7178' }}> · release {currency.local_release}</span>
            : existingDate && <span style={{ color: '#9aa0a6' }}> · {new Date(existingDate).toLocaleDateString()}</span>}
        </div>
      )}

      {alreadyExists && !downloading && outdated && currency?.latest_quarterly && (
        <div style={{ padding: '10px 14px', background: '#f8eabe', border: '1px solid #e0b73f', borderRadius: 8, marginBottom: 16, fontSize: 13, color: '#2b3136' }}>
          A newer quarterly release <strong>{currency.latest_quarterly}</strong> is available{' '}
          {currency.local_release_known && currency.local_release
            ? <> (local is <strong>{currency.local_release}</strong>)</>
            : <> (local release could not be identified)</>}.{' '}
          Updating is <strong>recommended</strong> — the newest quarterly is the citable, reproducible source.
        </div>
      )}

      {alreadyExists && !downloading && currency?.error && (
        <div style={{ padding: '8px 14px', background: '#fcfcfb', border: '1px solid #e4e5e0', borderRadius: 8, marginBottom: 16, fontSize: 12, color: '#9aa0a6' }}>
          Could not check aopwiki.org for a newer release ({currency.error}).
        </div>
      )}

      {downloading && (
        <div style={{ fontFamily: 'monospace', fontSize: 12, background: '#2b3136', color: '#9aa0a6', padding: 12, borderRadius: 8, marginBottom: 16, maxHeight: 160, overflowY: 'auto' }}>
          {downloadLines.length === 0 && <div>Starting download…</div>}
          {downloadLines.map((l, i) => <div key={i}>{l}</div>)}
          <span>▌</span>
        </div>
      )}

      {downloadError && (
        <div style={{ padding: '10px 14px', background: '#f3d0c3', border: '1px solid #e8b89a', borderRadius: 8, marginBottom: 16, fontSize: 13, color: '#8d3621' }}>
          <strong>Download failed.</strong> {downloadError}
          <div style={{ marginTop: 8 }}>
            Place the XML manually at <code>data/aop-wiki-snapshot.xml</code> and continue.
          </div>
        </div>
      )}

      <div style={{ display: 'flex', gap: 8 }}>
        <button onClick={onBack} disabled={downloading} style={{ ...btnSecondary }}>← Back</button>
        <button onClick={onDownload} disabled={downloading} style={{ ...(outdated ? btnPrimary : btnSecondary), flex: 1 }}>
          {downloading ? 'Downloading…' : !alreadyExists ? '⬇ Download AOP-Wiki snapshot' : outdated ? '↻ Update to latest quarterly' : '↻ Re-download latest'}
        </button>
        <button onClick={onContinue} disabled={downloading} style={{ ...btnPrimary, flex: 1 }}>
          {alreadyExists ? 'Continue →' : 'Skip →'}
        </button>
      </div>
    </div>
  )
}

// ── Done step ─────────────────────────────────────────────────────────────

function DoneStep({ isReopen, onBack, onEnter }: { isReopen: boolean; onBack: () => void; onEnter: () => void }) {
  return (
    <div style={{ textAlign: 'center' }}>
      <div style={{ fontSize: 48, marginBottom: 16 }}>✓</div>
      <h2 style={{ fontSize: '1.2rem', fontWeight: 700, marginBottom: 8 }}>
        {isReopen ? 'Settings saved' : 'All set!'}
      </h2>
      <p style={{ fontSize: 14, color: '#6b7178', marginBottom: '2rem' }}>
        {isReopen
          ? 'Your changes have been applied.'
          : 'Enter a KER ID to start your first causality assessment.'}
      </p>
      <div style={{ display: 'flex', gap: 8, justifyContent: 'center' }}>
        <button onClick={onBack} style={btnSecondary}>← Back</button>
        <button onClick={onEnter} style={{ ...btnPrimary, padding: '0.65rem 2rem' }}>
          {isReopen ? 'Return to app →' : 'Start assessing →'}
        </button>
      </div>
    </div>
  )
}

// ── Shared styles ─────────────────────────────────────────────────────────

const labelStyle: React.CSSProperties = {
  display: 'block', fontSize: 13, fontWeight: 600, color: '#3b4147', marginBottom: 6,
}
const inputStyle: React.CSSProperties = {
  width: '100%', padding: '0.6rem 0.9rem', borderRadius: 8,
  border: '1.5px solid #c9ccc6', fontSize: 14, outline: 'none', fontFamily: 'monospace',
}
const btnPrimary: React.CSSProperties = {
  padding: '0.65rem 1.4rem', borderRadius: 8, background: '#1f2328',
  color: 'white', border: 'none', cursor: 'pointer', fontSize: 14, fontWeight: 600,
}
const btnSecondary: React.CSSProperties = {
  padding: '0.65rem 1.4rem', borderRadius: 8, background: '#f6f7f4',
  color: '#4b5157', border: '1px solid #e4e5e0', cursor: 'pointer', fontSize: 14,
}
