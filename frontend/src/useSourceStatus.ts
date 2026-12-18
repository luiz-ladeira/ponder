/**
 * The source status for the Platform button: fetched once on mount (after
 * sign-in the button appears), again on demand, and every 60 s only while
 * `active` (the popover is open or an assessment is running). Idle, no timer.
 * `null` with `loaded` true means the status call failed: "status unavailable".
 */
import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchSourceStatus, type SourceStatus } from './sources'

export const SOURCE_POLL_MS = 60000

export function useSourceStatus(active: boolean) {
  const [status, setStatus] = useState<SourceStatus | null>(null)
  const [loaded, setLoaded] = useState(false)
  const alive = useRef(true)

  const refresh = useCallback(async (fresh = false) => {
    const s = await fetchSourceStatus(fresh)
    if (!alive.current) return
    setStatus(s); setLoaded(true)
  }, [])

  useEffect(() => {
    alive.current = true
    void refresh(false)
    return () => { alive.current = false }
  }, [refresh])

  useEffect(() => {
    if (!active) return
    const t = window.setInterval(() => void refresh(false), SOURCE_POLL_MS)
    return () => window.clearInterval(t)
  }, [active, refresh])

  return { status, loaded, refresh }
}
