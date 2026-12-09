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
 */
export type Route = 'landing' | 'ker' | 'explorer' | 'aop'

const ROUTES: Route[] = ['landing', 'ker', 'explorer', 'aop']

function parse(): Route {
  const h = window.location.hash.replace(/^#\/?/, '')
  return (ROUTES as string[]).includes(h) ? (h as Route) : 'landing'
}

export function navigate(to: Route) {
  if (parse() !== to) window.location.hash = `#/${to}`
}

export function useHashRoute(): [Route, (to: Route) => void] {
  const [route, setRoute] = useState<Route>(parse)
  useEffect(() => {
    const onHash = () => setRoute(parse())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  return [route, navigate]
}
