import { useEffect, useState } from 'react'
import axios from 'axios'
import PageHeading from './PageHeading'

interface PromptSpec {
  prompt_id: string
  title: string
  phase: string
  purpose: string
  builder: string
  topics: string[]
  editable: boolean
  notes?: string
}

interface PromptDetail extends PromptSpec {
  text: string | null
  text_note: string
}

const PHASE_ORDER = ['retrieval', 'grounding', 'extraction', 'rating', 'synthesis', 'structural']

const PHASE_NOTE: Record<string, string> = {
  retrieval: 'Turns the relationship into literature queries. Runs before any evidence exists.',
  grounding: 'Walks the indexed full texts and proposes claims, each tied to a verbatim passage.',
  extraction: 'Reads one paper at a time in full and extracts per-study measurements.',
  rating: 'Judges one rated axis over the admissible statements and returns a rating with its rationale.',
  synthesis: 'Writes a narrative over results already produced; grounds nothing new.',
  structural: 'Reads the AOP-Wiki record rather than the literature.',
}

/**
 * The prompts the pipeline runs, grouped by the phase they belong to.
 *
 * Read-only for everyone, administrators included (owner decision, 2026-12-21):
 * the texts are built in ``backend/assessment/prompts.py`` and carry rubric blocks
 * reproduced verbatim from the Handbook, so a run could claim a rubric it did not
 * apply. There is no editor. The only thing a user edits is the search query,
 * in the KER entry.
 */
export default function PromptManagerPanel() {
  const [prompts, setPrompts] = useState<PromptSpec[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  // Texts are fetched on demand and kept, so reopening a prompt is instant.
  const [texts, setTexts] = useState<Record<string, PromptDetail>>({})
  const [open, setOpen] = useState<Set<string>>(new Set())
  const [loadingText, setLoadingText] = useState<string | null>(null)
  // A long prompt in a 420px scroll box is a scroll area inside a scrolling
  // page; the reader can lift the cap and let the page scroll instead.
  const [tall, setTall] = useState<Set<string>>(new Set())
  const [copied, setCopied] = useState<string | null>(null)

  function toggleTall(id: string) {
    setTall((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id); else next.add(id)
      return next
    })
  }
  function copyText(id: string, text: string) {
    navigator.clipboard?.writeText(text).then(() => {
      setCopied(id); setTimeout(() => setCopied((c) => (c === id ? null : c)), 1800)
    }).catch(() => undefined)
  }

  function toggle(id: string) {
    setOpen((prev) => {
      const next = new Set(prev)
      if (next.has(id)) { next.delete(id); return next }
      next.add(id)
      return next
    })
    if (!texts[id]) {
      setLoadingText(id)
      axios.get(`/api/prompts/${id}`)
        .then((r) => setTexts((t) => ({ ...t, [id]: r.data })))
        .catch((e) => setTexts((t) => ({
          ...t,
          [id]: {
            ...(prompts || []).find((p) => p.prompt_id === id)!,
            text: null,
            text_note: e?.response?.data?.detail || 'The prompt text could not be loaded.',
          },
        })))
        .finally(() => setLoadingText(null))
    }
  }

  useEffect(() => {
    axios.get('/api/prompts')
      .then((r) => setPrompts(r.data))
      .catch((e) => setError(e?.response?.status === 404
        ? 'This build of the backend does not serve the prompt registry yet.'
        : (e?.message || 'Could not load the prompt registry.')))
  }, [])

  if (error) {
    return (
      <div style={{ maxWidth: 720 }}>
        <PageHeading title="Prompt manager" />
        <div style={{
          background: '#f8eabe', border: '1px solid #e0b73f', color: '#2b3136',
          borderRadius: 8, padding: '10px 14px', fontSize: 13, lineHeight: 1.6,
        }}>{error}</div>
      </div>
    )
  }
  if (!prompts) return <div style={{ padding: 8, fontSize: 13, color: '#6b7178' }}>Loading…</div>

  if (prompts.length === 0) {
    return (
      <div style={{ maxWidth: 720 }}>
        <PageHeading title="Prompt manager" />
        <p style={{ fontSize: 13, color: '#4b5157', lineHeight: 1.6 }}>
          The backend reports no prompts. This is not normal: every assessment is built from
          them. Reload the page; if the list is still empty, the backend needs attention.
        </p>
      </div>
    )
  }

  const phases = [
    ...PHASE_ORDER.filter((p) => prompts.some((x) => x.phase === p)),
    ...Array.from(new Set(prompts.map((p) => p.phase))).filter((p) => !PHASE_ORDER.includes(p)),
  ]

  return (
    <div style={{ maxWidth: 860 }}>
      <PageHeading title="Prompt manager" sub={<>
        Prompts are read-only for everyone: you can read and copy them, not change them. The
        search query is edited when you start a KER assessment, in &quot;Review &amp; edit search strategy&quot;.
      </>} />
      <p style={{ fontSize: 12.5, color: '#6b7178', lineHeight: 1.65, marginBottom: 16 }}>
        Every model call in an assessment is built by one of these prompts. The phase says when in
        the run it fires and what it is allowed to do. The same list, with the phase of each prompt,
        is written into the methods section of every exported report, so a reader can tell which
        instructions produced which part of the assessment.
      </p>

      {phases.map((phase) => (
        <div key={phase} style={{ marginBottom: 20 }}>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, marginBottom: 6 }}>
            <h3 style={{ fontSize: 13, fontWeight: 700, color: '#1f2328', textTransform: 'capitalize' }}>
              {phase}
            </h3>
            <span style={{ fontSize: 12, color: '#5a6168' }}>{PHASE_NOTE[phase] || ''}</span>
          </div>
          {prompts.filter((p) => p.phase === phase).map((p) => (
            <div key={p.prompt_id} style={{
              border: '1px solid #e4e5e0', borderRadius: 8, padding: '10px 14px',
              marginBottom: 6, background: 'white',
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <strong style={{ fontSize: 13 }}>{p.title}</strong>
                <code style={{ fontSize: 12, color: '#5a6168', background: '#f6f7f4', padding: '1px 6px', borderRadius: 4 }}>
                  {p.prompt_id}
                </code>
                {!p.editable && (
                  <span
                    title="The text contains a rubric reproduced verbatim from the OECD guidance. Editing it would let a run report a rubric it did not apply."
                    style={{ fontSize: 12, fontWeight: 600, background: '#f0f1ee', color: '#1f2328', padding: '1px 7px', borderRadius: 9 }}
                  >locked rubric</span>
                )}
              </div>
              <p style={{ fontSize: 12, color: '#4b5157', margin: '4px 0 0', lineHeight: 1.6 }}>{p.purpose}</p>
              <p style={{ fontSize: 12, color: '#5a6168', margin: '4px 0 0' }}>
                built by <code>{p.builder}</code>
                {p.topics.length > 0 && <> · used for {p.topics.join(', ')}</>}
              </p>

              <button
                aria-expanded={open.has(p.prompt_id)}
                onClick={() => toggle(p.prompt_id)}
                style={{
                  marginTop: 6, fontSize: 12, padding: '4px 10px', minHeight: 28, borderRadius: 5,
                  background: 'white', border: '1px solid #c9ccc6', color: '#3f464c',
                  cursor: 'pointer',
                }}
              >
                {open.has(p.prompt_id) ? 'Hide prompt text' : 'Show prompt text'}
              </button>

              {open.has(p.prompt_id) && (
                <div style={{ marginTop: 8 }}>
                  {loadingText === p.prompt_id && !texts[p.prompt_id] ? (
                    <div style={{ fontSize: 12, color: '#6b7178' }}>Loading…</div>
                  ) : (
                    <>
                      <p style={{ fontSize: 12, color: '#5a6168', margin: '0 0 6px', lineHeight: 1.55 }}>
                        {texts[p.prompt_id]?.text_note}
                      </p>
                      {texts[p.prompt_id]?.text && (
                        <div style={{ display: 'flex', gap: 6, marginBottom: 6 }}>
                          <button
                            onClick={() => copyText(p.prompt_id, texts[p.prompt_id]!.text!)}
                            style={{ fontSize: 12, padding: '4px 10px', minHeight: 28, borderRadius: 5,
                              background: 'white', border: '1px solid #c9ccc6', color: '#3f464c', cursor: 'pointer' }}
                          >{copied === p.prompt_id ? 'Copied' : 'Copy text'}</button>
                          <button
                            aria-pressed={tall.has(p.prompt_id)}
                            onClick={() => toggleTall(p.prompt_id)}
                            style={{ fontSize: 12, padding: '4px 10px', minHeight: 28, borderRadius: 5,
                              background: 'white', border: '1px solid #c9ccc6', color: '#3f464c', cursor: 'pointer' }}
                          >{tall.has(p.prompt_id) ? 'Limit height' : 'Show full length'}</button>
                        </div>
                      )}
                      {texts[p.prompt_id]?.text && (
                        <pre style={{
                          margin: 0, padding: '10px 12px', background: '#1f2328', color: '#e4e5e0',
                          borderRadius: 6, fontSize: 12, lineHeight: 1.55, whiteSpace: 'pre-wrap',
                          overflowX: 'auto', maxHeight: tall.has(p.prompt_id) ? 'none' : 420, overflowY: 'auto',
                          fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
                        }}>{texts[p.prompt_id]!.text}</pre>
                      )}
                    </>
                  )}
                </div>
              )}
            </div>
          ))}
        </div>
      ))}
    </div>
  )
}
