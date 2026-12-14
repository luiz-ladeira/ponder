/**
 * `AopEditPanel` (NU-09).
 *
 * The acceptance clauses:
 *
 * * a user-authored key event persists with no AOP-Wiki link;
 * * a wiki title is read-only unless it is forked.
 *
 * Plus the three the action names: the panel has Details, Key events and
 * Relationships sections, structured fields are controlled pickers, and every
 * edit is logged with its author.
 */
import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'

interface VersionRow { version: number; created_by: string;
  created_at: string; change_note: string }
const emptyVersions: VersionRow[] = []
const get = vi.fn(() => Promise.resolve({ data: { versions: emptyVersions } }))
const post = vi.fn(() => Promise.resolve({ data: { id: 'uke:new', kind: 'ke' } }))
const put = vi.fn(() => Promise.resolve({ data: { id: 'uke:1', kind: 'ke' } }))

vi.mock('axios', () => {
  const instance = {
    get: (...a: unknown[]) => get(...(a as [])),
    post: (...a: unknown[]) => post(...(a as [])),
    put: (...a: unknown[]) => put(...(a as [])),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import AopEditPanel, {
  AUTHORED_BADGE, type AuthoredEntity, type SidePanelProps,
} from '../AopEditPanel'

const ENTITY: AuthoredEntity = {
  id: 'uke:1', kind: 'ke', version: 1, etag: '"uke:1.1.abc"', derived_from: '',
  payload: {
    structure: {
      id: 'uke:1', title: 'Reduced testosterone synthesis',
      description: 'Leydig cells produce less testosterone.',
      biological_organization_level: 'Cellular', aop_wiki_id: null,
      source: 'Other', origin: 'custom',
    },
  },
}

/** A stand-in for NU-02's SidePanel, to the interface this panel assumes. */
function TestPanel({ title, onClose, children, footer }: SidePanelProps) {
  return (
    <div role="dialog" aria-label={title} data-panel="injected"
      data-testid="aop-edit-panel">
      {children}{footer}
      <button onClick={onClose}>Close</button>
    </div>
  )
}

describe('the panel sits on a side panel it does not own', () => {
  it('uses the injected panel when one is given', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('aop-edit-panel').getAttribute('data-panel'))
      .toBe('injected')
    expect(screen.queryByTestId('fallback-notice')).toBeNull()
  })

  it('says so in the DOM when it is running without one', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined} />)
    expect(screen.getByTestId('aop-edit-panel').getAttribute('data-panel'))
      .toBe('fallback')
    expect(screen.getByTestId('fallback-notice').textContent)
      .toMatch(/traps no focus/)
  })

  it('has the three sections the task names', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('section-details')).toBeTruthy()
    expect(screen.getByTestId('section-key-events')).toBeTruthy()
    expect(screen.getByTestId('section-relationships')).toBeTruthy()
  })
})

describe('a user-authored entity persists with no AOP-Wiki link', () => {
  it('badges it as authored here', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    const badge = screen.getByTestId('origin-badge')
    expect(badge.getAttribute('data-origin')).toBe('user')
    expect(badge.textContent).toBe(AUTHORED_BADGE)
  })

  it('draws no AOP-Wiki link for it', () => {
    const { container } = render(<AopEditPanel entity={ENTITY}
      onClose={() => undefined} panel={TestPanel} />)
    const links = Array.from(container.querySelectorAll('a'))
      .map((a) => a.getAttribute('href') ?? '')
    expect(links.filter((h) => h.includes('aopwiki.org'))).toEqual([])
  })

  it('saves an edit against the authored routes, with If-Match', async () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    fireEvent.change(screen.getByLabelText('Title'),
      { target: { value: 'A revised title' } })
    fireEvent.click(screen.getByTestId('save'))
    await waitFor(() => expect(put).toHaveBeenCalled())
    const [url, body, config] = put.mock.calls[0] as unknown as
      [string, Record<string, unknown>, { headers: Record<string, string> }]
    expect(url).toBe('/api/authored/ke/uke%3A1')
    expect(body.title).toBe('A revised title')
    expect(config.headers['If-Match']).toBe(ENTITY.etag)
  })

  it('creates a new key event when there is nothing to edit yet', async () => {
    render(<AopEditPanel onClose={() => undefined} panel={TestPanel} />)
    fireEvent.change(screen.getByLabelText('Title'),
      { target: { value: 'A new key event' } })
    fireEvent.click(screen.getByTestId('save'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    expect((post.mock.calls[0] as unknown as [string])[0])
      .toBe('/api/authored/ke')
  })
})

describe('a wiki title is read-only unless it is forked', () => {
  const wiki = { ...ENTITY, payload: { structure: {
    ...(ENTITY.payload.structure as Record<string, unknown>),
    aop_wiki_id: '100' } } }

  it('disables the title, the description and the level', () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    expect((screen.getByLabelText('Title') as HTMLInputElement).disabled).toBe(true)
    expect((screen.getByLabelText('Description') as HTMLTextAreaElement).disabled)
      .toBe(true)
    expect((screen.getByTestId('picker-level') as HTMLSelectElement).disabled)
      .toBe(true)
  })

  it('offers forking, and says what forking does', () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('fork')).toBeTruthy()
    expect((screen.getByTestId('save') as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByTestId('fork-notice').textContent)
      .toMatch(/leaves AOP-Wiki's own record untouched/)
  })

  it('forks through the route that re-identifies the copy', async () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    fireEvent.click(screen.getByTestId('fork'))
    await waitFor(() => expect(post).toHaveBeenCalled())
    const [url, body] = post.mock.calls[0] as unknown as
      [string, Record<string, unknown>]
    expect(url).toBe('/api/authored/ke/from-wiki')
    expect(body.wiki_id).toBe('100')
  })

  it('badges it as AOP-Wiki\u2019s, not as authored here', () => {
    render(<AopEditPanel entity={wiki} wikiId="100" onClose={() => undefined}
      panel={TestPanel} />)
    expect(screen.getByTestId('origin-badge').getAttribute('data-origin'))
      .toBe('aopwiki')
  })
})

describe('structured fields are controlled pickers', () => {
  it('offers the biological level as a closed list', () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    const picker = screen.getByTestId('picker-level') as HTMLSelectElement
    expect(picker.tagName).toBe('SELECT')
    const options = Array.from(picker.options).map((o) => o.value)
    expect(options).toContain('Cellular')
    expect(options).toContain('Organ')
    expect(options[0]).toBe('')
  })
})

describe('every edit is logged with its author', () => {
  it('lists the version history with who wrote each version', async () => {
    get.mockResolvedValueOnce({ data: { versions: [
      { version: 1, created_by: 'L. Ladeira', created_at: '2026-12-01T09:00:00Z',
        change_note: 'created' },
      { version: 2, created_by: 'A. Reviewer', created_at: '2026-12-02T09:00:00Z',
        change_note: 'edited' },
    ] } })
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} author="L. Ladeira" />)
    const entries = await screen.findAllByTestId('edit-log-entry')
    expect(entries.map((e) => e.getAttribute('data-author')))
      .toEqual(['L. Ladeira', 'A. Reviewer'])
    expect(within(screen.getByTestId('edit-log')).getByText(
      /Saving records this edit against L\. Ladeira/)).toBeTruthy()
  })

  it('says plainly when nothing has been recorded yet', async () => {
    render(<AopEditPanel entity={ENTITY} onClose={() => undefined}
      panel={TestPanel} />)
    expect(await screen.findByText('No edit recorded yet.')).toBeTruthy()
  })
})
