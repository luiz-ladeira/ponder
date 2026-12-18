/**
 * Where papers come from: the status of Europe PMC and of the NCBI PMC
 * fallback, and the check made before an assessment starts.
 *
 * GET /sources/status is advisory for the interface. If the call itself fails,
 * a start goes ahead and the backend preflight, which is authoritative,
 * answers with its own reason.
 */
import axios from 'axios'

export type SourceState = 'up' | 'degraded' | 'down' | 'disabled'

export interface SourceStatus {
  checked_at: string
  europe_pmc: { search: 'up' | 'down'; fulltext: 'up' | 'degraded' | 'down'; detail: string }
  ncbi_pmc: { fulltext: 'up' | 'down' | 'disabled'; detail: string }
  fallback_enabled: boolean
  assessment_possible: boolean
  message: string
}

export const FALLBACK_NOTICE =
  'Europe PMC full text is slow or not responding. Papers are downloaded from NCBI PMC instead.'

/** The status, or null when the call fails or the answer has no usable shape. */
export async function fetchSourceStatus(refresh = false): Promise<SourceStatus | null> {
  try {
    const r = await axios.get('/api/sources/status', {
      timeout: 150000, ...(refresh ? { params: { refresh: 1 } } : {}),
    })
    const d = r.data
    return d && d.europe_pmc && d.ncbi_pmc ? (d as SourceStatus) : null
  } catch {
    return null
  }
}

/** Europe PMC full text is not fully up. */
export const fulltextImpaired = (s: SourceStatus) => s.europe_pmc.fulltext !== 'up'

/** The fallback will carry the downloads: Europe PMC full text is slow or down and NCBI PMC is up. */
export const usingFallback = (s: SourceStatus) =>
  s.europe_pmc.fulltext !== 'up' && s.ncbi_pmc.fulltext === 'up'

// ---- a message from a start, shown once by <SourceToast /> ----

export interface SourceMessage { kind: 'block' | 'notice'; text: string }
type Listener = (m: SourceMessage) => void
const listeners = new Set<Listener>()

export function onSourceMessage(fn: Listener): () => void {
  listeners.add(fn)
  return () => { listeners.delete(fn) }
}
const say = (m: SourceMessage) => listeners.forEach((fn) => fn(m))

/**
 * The check before any assessment starts, with a fresh probe. Returns the
 * message that blocks the start, or null when it may go ahead. When the
 * fallback carries the downloads, the one-line notice is shown here.
 */
export async function preflightSources(): Promise<string | null> {
  const s = await fetchSourceStatus(true)
  if (!s) return null
  if (!s.assessment_possible) {
    return s.message || 'Papers cannot be downloaded right now. Try again later.'
  }
  if (usingFallback(s)) say({ kind: 'notice', text: FALLBACK_NOTICE })
  return null
}

/** Run `go` unless the sources block the start; a blocked start is shown as an alert. */
export async function guardedStart(go: () => void): Promise<void> {
  const block = await preflightSources()
  if (block) say({ kind: 'block', text: block })
  else go()
}
