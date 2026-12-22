import { useEffect, useState } from 'react'

/**
 * FE-04 — minimal hash router.
 *
 * App.tsx was a five-state machine with no router, which cannot express
 * landing / KER level / explorer / AOP. This adds routes with no new
 * dependency; swap for react-router if the route tree ever justifies one.
 *
 * 'aop' is the AOP workspace: the same application, with a pathway of
 * relationships above the single relationship the rest of the app assesses.
 * 'run' is the progress page of one assessment run: #/run/<job id>.
 */
export type Route = 'landing' | 'ker' | 'explorer' | 'aop' | 'console' | 'project' | 'ke' | 'run' | 'privacy'

const ROUTES: Route[] = ['landing', 'ker', 'explorer', 'aop', 'console', 'project', 'ke', 'run', 'privacy']

/**
 * NU-03 — a route is a known first segment plus the segments after it.
 *
 * The router had one segment and nothing after it, so anything the interface
 * opened inside a screen was unaddressable: a drawer, a tab, a selected row
 * existed only in React state and died on reload. `#/console/users/abc` now
 * parses to the console route with `['users', 'abc']`, which is what makes a
 * right-side drawer a place you can link to and leave with the Back button.
 *
 * An unknown first segment resolves to 'landing' with no parameters, as
 * before: a typed URL that names nothing lands somewhere real.
 */
export interface HashRoute {
  route: Route
  /** The segments after the route, decoded. Empty for a bare route. */
  params: string[]
}

/** Pure, so the route table is testable without a window. */
export function parseHash(hash: string): HashRoute {
  const raw = (hash || '').replace(/^#\/?/, '')
  const segments = raw.split('/').filter((s) => s.length > 0)
  const head = segments[0] || ''
  if (!(ROUTES as string[]).includes(head)) return { route: 'landing', params: [] }
  return {
    route: head as Route,
    params: segments.slice(1).map((s) => {
      // A segment that is not valid percent-encoding is passed through rather
      // than throwing: a malformed URL should land somewhere, not crash the
      // application shell.
      try { return decodeURIComponent(s) } catch { return s }
    }),
  }
}

/**
 * The console tab an old library address stands for, or null. The library views had no
 * address of their own; these are the first segments a link or bookmark may still carry.
 */
const LEGACY_TABS: Record<string, string> = { database: 'ker', statements: 'statements', prompts: 'prompts', settings: 'settings' }
export function legacyTab(hash: string): string | null {
  return LEGACY_TABS[(hash || '').replace(/^#\/?/, '').split('/')[0]] ?? null
}

/** The hash a route and its parameters are written as. */
export function hashFor(to: Route, params: string[] = []): string {
  const tail = params.filter((p) => p !== '' && p != null)
    .map((p) => encodeURIComponent(p)).join('/')
  return tail ? `#/${to}/${tail}` : `#/${to}`
}

function current(): HashRoute {
  return parseHash(window.location.hash)
}

/**
 * Go to a route.
 *
 * Writing `location.hash` adds a history entry, which is the whole point for
 * a deep-linked drawer: Back returns to the screen without it. Writing the
 * hash it already has would add an entry for no movement, so that case is
 * skipped.
 */
export function navigate(to: Route, params: string[] = []) {
  const next = hashFor(to, params)
  if (window.location.hash !== next) window.location.hash = next
}

/**
 * The current route, its parameters, and the way to change them.
 *
 * The tuple keeps `[route, navigate]` in the first two places so existing
 * call sites are untouched; the parameters are third.
 */
export function useHashRoute(): [Route, (to: Route, params?: string[]) => void, string[]] {
  const [state, setState] = useState<HashRoute>(current)
  useEffect(() => {
    const onHash = () => setState(current())
    window.addEventListener('hashchange', onHash)
    // The hash can have changed between the first render and this effect.
    onHash()
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  return [state.route, navigate, state.params]
}
