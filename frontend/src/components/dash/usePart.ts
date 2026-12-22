import axios from 'axios'
import { useCallback, useEffect, useRef, useState } from 'react'
import { apiError } from '../../session'

const TIMEOUT_MS = 10000

/**
 * One part of GET /api/admin/performance: loads on mount, again on `reload`, and aborts the
 * request in flight when a newer one starts or the panel unmounts. `normalise` returns null for
 * an answer that is not the expected shape. The last good `data` stays under an error.
 */
export function usePart<T>(part: string, normalise: (raw: unknown) => T | null) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const ctl = useRef<AbortController | null>(null)
  const norm = useRef(normalise)
  norm.current = normalise

  const reload = useCallback(async () => {
    ctl.current?.abort()
    const mine = new AbortController()
    ctl.current = mine
    setBusy(true)
    try {
      const r = await axios.get('/api/admin/performance', { params: { part }, timeout: TIMEOUT_MS, signal: mine.signal })
      if (mine.signal.aborted) return
      const next = norm.current(r.data)
      if (!next) throw new Error('The answer could not be read.')
      setData(next)
      setError('')
    } catch (e) {
      if (mine.signal.aborted) return
      setError(apiError(e, 'Could not load this section.'))
    } finally {
      if (ctl.current === mine) { ctl.current = null; setBusy(false) }
    }
  }, [part])

  useEffect(() => {
    void reload()
    return () => { ctl.current?.abort(); ctl.current = null }
  }, [reload])

  return { data, error, busy, reload: () => void reload() }
}
