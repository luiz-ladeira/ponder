/**
 * Who is signed in, what they may do, and which project they are working in.
 *
 * One module because the three travel together: a token with no project is
 * useless, and a project with no rights cannot decide what to draw. Every
 * component asks here rather than reading localStorage, so there is one
 * definition of "signed in" instead of a different one per screen.
 *
 * The interceptors are installed on import. That is deliberate — a request
 * fired before a component mounts still carries the token, and a 401 arriving
 * from any call anywhere clears the session exactly once.
 */
import axios from 'axios'
import { useCallback, useEffect, useRef, useState } from 'react'

export type Rights = 'full' | 'curator' | 'read_only'

export interface User {
  id: string
  name: string
  email: string
  affiliation: string
  role: 'admin' | 'user'
  must_change_password: boolean
  has_saved_api_key?: boolean
  /** The model this user's runs use; empty means the installation default. */
  preferred_model?: string
  /** Cap bundle their runs use: fast | balanced | thorough, '' = installation. */
  preferred_preset?: string
  disabled?: boolean
  memberships?: { project_id: string; name: string; rights: Rights }[]
}

export interface Project {
  id: string
  /** Readable, permanent code (PJ0001) — what a person writes down. */
  public_id?: string
  name: string
  description?: string
  owner_id?: string
  rights: Rights
  evaluation_count?: number
  members?: { user_id: string; name: string; email: string; affiliation: string; rights: Rights }[]
}

const TOKEN_KEY = 'ponder.token'
const PROJECT_KEY = 'ponder.project'

export const getToken = () => localStorage.getItem(TOKEN_KEY) || ''
export const setToken = (t: string) => localStorage.setItem(TOKEN_KEY, t)
export const clearToken = () => localStorage.removeItem(TOKEN_KEY)
export const getActiveProject = () => localStorage.getItem(PROJECT_KEY) || ''
export const setActiveProject = (id: string) => localStorage.setItem(PROJECT_KEY, id)

/** Fired when the server rejects our token, so the app can show sign-in. */
const EXPIRED = 'ponder:session-expired'
export const onSessionExpired = (fn: () => void) => {
  window.addEventListener(EXPIRED, fn)
  return () => window.removeEventListener(EXPIRED, fn)
}

/** The key of a browser with no sign-in (local mode): this browser session only, never stored on the server. */
const LOCAL_KEY = 'ponder.localApiKey'
export const getLocalKey = () => sessionStorage.getItem(LOCAL_KEY) || ''
export const setLocalKey = (k: string) => sessionStorage.setItem(LOCAL_KEY, k)

axios.interceptors.request.use((config) => {
  const key = getLocalKey()
  if (key) config.headers['X-Ponder-Api-Key'] = key
  const token = getToken()
  if (token) config.headers.Authorization = `Bearer ${token}`
  // Which project new work belongs to. Advisory: the backend checks it
  // against the caller's memberships and ignores a project that is not
  // theirs, so this header cannot place an assessment somewhere it should
  // not go.
  const project = getActiveProject()
  if (project) config.headers['X-Ponder-Project'] = project
  return config
})

axios.interceptors.response.use(
  (r) => r,
  (error) => {
    const status = error?.response?.status
    // 401 means the token is gone or stale. 403 does NOT: the caller is known
    // and simply may not do this, and signing them out for it would lose
    // their place over a button they should not have been shown.
    if (status === 401 && getToken()) {
      clearToken()
      window.dispatchEvent(new Event(EXPIRED))
    }
    return Promise.reject(error)
  },
)

/**
 * Open a Server-Sent Events stream that the server will accept.
 *
 * EventSource takes a URL and nothing else: it cannot send the
 * `Authorization` header the interceptor above puts on every other request,
 * which is why every progress stream came back 401 while the ordinary polling
 * request beside it succeeded.
 *
 * So the stream carries a short-lived ticket in the query string instead —
 * a separate credential that expires in minutes and opens nothing but
 * streams. The session token is deliberately NOT used here: the full URL of
 * every request is printed in the access log, and a session token sitting in
 * that log stays valid for days.
 *
 * Returns the EventSource once the ticket is in hand, so callers await it
 * rather than wiring handlers to a stream that has not been authorised.
 */
export async function openStream(path: string): Promise<EventSource> {
  let url = path
  if (getToken()) {
    try {
      const r = await axios.post('/api/auth/stream-ticket')
      const ticket = r.data?.ticket
      if (ticket) {
        url += (path.includes('?') ? '&' : '?')
          + `ticket=${encodeURIComponent(ticket)}`
      }
    } catch {
      // No ticket: with enforcement off the stream is open anyway, and with
      // it on the EventSource will fail and the caller's reconnect path takes
      // over. Better than refusing to open it at all.
    }
  }
  return new EventSource(url)
}

/**
 * Exports: links to `/api/…` fetched through the authenticated client.
 *
 * A browser following an ordinary link sends cookies, never the bearer token
 * the API checks, so every export link — report, HTML report, AOP-Wiki zip,
 * session log — came back 401 once sign-in was enforced, while the axios
 * calls on the same page succeeded.
 *
 * One document-level click handler, rather than a change at each of the
 * dozen places such links are drawn: any `<a href="/api/...">` is fetched
 * with the session's headers and then either saved (the link has `download`)
 * or opened in a new tab (`target="_blank"`), with the server's refusal shown
 * if there is one. A link added later is covered without anyone having to
 * remember this. The session token stays out of the URL, and so out of the
 * access log, for the same reason the run stream uses a ticket.
 */
export async function openExport(
  path: string, opts: { download?: string | null; newTab?: boolean } = {},
): Promise<void> {
  // A tab must be opened inside the click itself or the browser blocks it as
  // a pop-up; it is pointed at the document once the document has arrived.
  const tab = opts.newTab && !opts.download ? window.open('', '_blank') : null
  if (tab) tab.document.title = 'Preparing…'
  try {
    const r = await axios.get(path, { responseType: 'blob' })
    const blob: Blob = r.data
    const url = URL.createObjectURL(blob)
    if (tab) {
      tab.location.href = url
    } else {
      const a = document.createElement('a')
      a.href = url
      a.download = opts.download || filenameFrom(r.headers?.['content-disposition'], path)
      document.body.appendChild(a)
      a.click()
      a.remove()
    }
    // Long enough for the tab or the save to take hold of it.
    setTimeout(() => URL.revokeObjectURL(url), 60_000)
  } catch (e) {
    const msg = await blobError(e)
    if (tab) {
      tab.document.body.textContent = msg
    } else {
      toast(msg)
    }
  }
}

function filenameFrom(disposition: string | undefined, path: string): string {
  const m = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(disposition || '')
  if (m) return decodeURIComponent(m[1])
  return path.split('?')[0].split('/').filter(Boolean).slice(-1)[0] || 'download'
}

/**
 * A FastAPI `detail` is a string for most refusals and an object for the
 * structured ones (the AOP-Wiki export refusal is
 * `{error, reasons: string[], export_fitness, page_block}`). `String(object)`
 * is how the toast came to read "[object Object]".
 */
export function detailText(detail: unknown): string {
  if (detail == null) return ''
  if (typeof detail === 'string') return detail.trim()
  if (Array.isArray(detail)) {
    // Validation errors arrive as [{msg, loc, ...}]; plain strings also occur.
    return detail.map((d) => detailText(
      typeof d === 'object' && d && 'msg' in d ? (d as { msg: unknown }).msg : d,
    )).filter(Boolean).join(' ')
  }
  if (typeof detail === 'object') {
    const d = detail as Record<string, unknown>
    if (Array.isArray(d.reasons)) {
      const joined = d.reasons.map((r) => detailText(r)).filter(Boolean).join(' ')
      if (joined) return joined
    }
    for (const k of ['message', 'msg', 'error']) {
      const t = detailText(d[k])
      if (t) return t
    }
  }
  return ''
}

/** The server's words for a failed blob request: the body is a Blob, not JSON. */
async function blobError(e: unknown): Promise<string> {
  const res = (e as { response?: { status?: number; data?: unknown } })?.response
  if (res?.data instanceof Blob) {
    try {
      const body = JSON.parse(await res.data.text())
      const text = detailText(body?.detail)
      if (text) return text
    } catch { /* not JSON */ }
  }
  if (res?.status === 401) return 'Your session has ended. Sign in again, then retry the export.'
  if (res?.status === 404) return 'That export was not found.'
  return 'The export could not be produced.'
}

function toast(text: string): void {
  const el = document.createElement('div')
  el.textContent = text
  el.setAttribute('role', 'alert')
  Object.assign(el.style, {
    position: 'fixed', bottom: '24px', left: '50%', transform: 'translateX(-50%)',
    background: '#7d3122', color: 'white', padding: '10px 16px', borderRadius: '8px',
    fontSize: '13px', zIndex: '5000', maxWidth: '560px', lineHeight: '1.5',
    boxShadow: '0 8px 24px rgba(0,0,0,0.2)',
  })
  document.body.appendChild(el)
  setTimeout(() => el.remove(), 7000)
}

// Once per page: the dev server re-runs this module on every edit, and a
// second listener would save every export twice.
const w = (typeof window !== 'undefined' ? window : null) as
  (Window & { __ponderExportLinks?: boolean }) | null
if (w && !w.__ponderExportLinks) {
  w.__ponderExportLinks = true
  const handle = (ev: MouseEvent) => {
    // Left click, or middle click ("open in a new tab"), which arrives as
    // `auxclick` and would otherwise still go out without the token.
    if (ev.defaultPrevented || (ev.button !== 0 && ev.button !== 1)) return
    const a = (ev.target as Element | null)?.closest?.('a')
    const href = a?.getAttribute('href') || ''
    if (!a || !href.startsWith('/api/')) return
    ev.preventDefault()
    const download = a.hasAttribute('download') ? a.getAttribute('download') : null
    const newTab = a.getAttribute('target') === '_blank' || ev.button === 1
      || ev.ctrlKey || ev.metaKey
    void openExport(href, { download, newTab })
  }
  document.addEventListener('click', handle)
  document.addEventListener('auxclick', handle)
}

/** The message a failed call should show, preferring the server's own words. */
/** How many assessments the caller has queued or running; 0 when that cannot be read. */
export async function runningJobCount(): Promise<number> {
  try {
    const r = await axios.get('/api/jobs', { timeout: 4000 })
    return (r.data?.jobs ?? []).filter((j: { mine?: boolean, status: string }) =>
      j.mine && (j.status === 'queued' || j.status === 'running')).length
  } catch { return 0 }   // the check is a courtesy; sign-out must still work
}

export function apiError(e: unknown, fallback = 'Something went wrong.'): string {
  const detail = (e as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  const msg = (e as { message?: string })?.message
  return msg || fallback
}

export type Capability = 'read' | 'export' | 'validate' | 'assess' | 'administer'

/** capability -> the rights levels that hold it, as the SERVER reports it. */
export type Matrix = Record<string, string[]>

/**
 * What the signed-in user may do in a project.
 *
 * The matrix comes from GET /capabilities, not from a copy of the rules kept
 * here. An administrator can change it in the console, and a second copy in
 * the frontend would mean a button appearing for someone the server refuses —
 * or missing for someone it would allow.
 */
export function can(rights: Rights | null, capability: Capability,
                    matrix?: Matrix | null, isAdmin = false): boolean {
  if (isAdmin) return true
  if (!rights) return false
  if (matrix && matrix[capability]) return matrix[capability].includes(rights)
  // Before the matrix has loaded, assume the shipped defaults. Cumulative:
  // every member reads and exports, a curator adds validation, full adds
  // authoring and project administration.
  if (rights === 'full') return true
  if (rights === 'curator') return capability !== 'assess' && capability !== 'administer'
  return capability === 'read' || capability === 'export'   // read_only
}

export interface SessionState {
  loading: boolean
  authEnabled: boolean
  user: User | null
  projects: Project[]
  activeProject: Project | null
  rights: Rights | null
  signedIn: boolean
  /** The capability matrix in force, as the server reports it. */
  matrix: Matrix | null
  /** Whether the signed-in user may do this in the active project. */
  may: (capability: Capability) => boolean
  isAdmin: boolean
  setProject: (id: string) => void
  refresh: () => Promise<void>
  signOut: () => Promise<void>
}

export function useSession(): SessionState {
  const [loading, setLoading] = useState(true)
  const [authEnabled, setAuthEnabled] = useState(true)
  const [user, setUser] = useState<User | null>(null)
  const [projects, setProjects] = useState<Project[]>([])
  const [matrix, setMatrix] = useState<Matrix | null>(null)
  const [activeId, setActiveId] = useState<string>(getActiveProject())
  // Only the FIRST resolution is a loading state. Later refreshes happen
  // after a change the user just made, and flipping `loading` then unmounts
  // whatever screen they are on: the console blinked and threw them back to
  // its first tab on every save. A re-fetch is not a page load.
  const settled = useRef(false)

  const refresh = useCallback(async () => {
    if (!settled.current) setLoading(true)
    try {
      const mode = await axios.get('/api/auth/mode')
      const enabled = mode.data?.auth_enabled !== false
      setAuthEnabled(enabled)
      if (enabled && !getToken()) { setUser(null); setProjects([]); return }
      const me = await axios.get('/api/auth/me')
      setUser(me.data)
      const [ps, caps] = await Promise.all([
        axios.get('/api/projects'),
        axios.get('/api/capabilities').catch(() => null),
      ])
      const list: Project[] = ps.data?.projects || []
      setProjects(list)
      if (caps) setMatrix(caps.data?.matrix || null)
      // Keep the stored choice only while it is still one of theirs — a
      // membership can be revoked between visits, and silently working in a
      // project you no longer belong to is how a 404 looks like a bug.
      const stored = getActiveProject()
      const keep = list.find((p) => p.id === stored)
      const next = keep?.id || list[0]?.id || ''
      if (next !== stored) setActiveProject(next)
      setActiveId(next)
    } catch {
      setUser(null); setProjects([])
    } finally {
      settled.current = true
      setLoading(false)
    }
  }, [])

  useEffect(() => { void refresh() }, [refresh])
  useEffect(() => onSessionExpired(() => { setUser(null); setProjects([]) }), [])

  const setProject = useCallback((id: string) => {
    setActiveProject(id); setActiveId(id)
  }, [])

  // The confirmation lives in SignOutButton, which asks runningJobCount first.
  const signOut = useCallback(async () => {
    try { await axios.post('/api/auth/logout') } catch { /* already gone */ }
    clearToken()
    settled.current = false
    setUser(null); setProjects([])
  }, [])

  const activeProject = projects.find((p) => p.id === activeId) || null
  const rights = activeProject?.rights || (user?.role === 'admin' ? 'full' : null)
  const isAdmin = !authEnabled || user?.role === 'admin'
  return {
    loading, authEnabled, user, projects, activeProject, rights,
    signedIn: !authEnabled || !!user,
    matrix,
    may: (capability: Capability) => can(rights, capability, matrix, isAdmin),
    isAdmin,
    setProject, refresh, signOut,
  }
}
