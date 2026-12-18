import { useEffect, useRef } from 'react'

/**
 * Call `fn` every `ms` while the page is visible. A hidden tab holds no timer;
 * coming back to the tab calls `fn` once at once and restarts the timer.
 * Unmounting clears everything. The first call is the caller's: this hook only repeats it.
 */
export function usePolling(fn: () => void, ms: number): void {
  const latest = useRef(fn)
  useEffect(() => { latest.current = fn })
  useEffect(() => {
    let id: number | undefined
    const visible = () => document.visibilityState === 'visible'
    const stop = () => { if (id !== undefined) { window.clearInterval(id); id = undefined } }
    const start = () => { stop(); if (visible()) id = window.setInterval(() => latest.current(), ms) }
    const onVisibility = () => {
      if (visible()) { latest.current(); start() } else stop()
    }
    start()
    document.addEventListener('visibilitychange', onVisibility)
    return () => { stop(); document.removeEventListener('visibilitychange', onVisibility) }
  }, [ms])
}
