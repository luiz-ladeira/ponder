/**
 * The KER workspace chrome: Open from the console reaches the workspace, the left
 * panel holds the item's own sections and an Edit button (and none of the
 * library entries it used to carry), and the brand leads back to the console.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { useEffect } from 'react'

vi.mock('axios', () => ({
  default: {
    get: vi.fn((url: string) => Promise.resolve({
      data: url === '/api/jobs' ? { jobs: [] }
        : url.startsWith('/api/items/') ? { can_manage: true, visibility: 'inherit' }
        : { is_configured: true, caller_key_set: true, ncbi_api_key_set: false },
    })),
    post: vi.fn(), put: vi.fn(), patch: vi.fn(), delete: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => ({ loading: false, signedIn: true, authEnabled: false, user: null,
    refresh: () => {}, rights: 'full', may: () => true, setProject: () => {}, activeProject: null }),
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
  runningJobCount: async () => 0,
}))
vi.mock('../Console', () => ({
  default: ({ onOpenEvaluation }: { onOpenEvaluation: (id: string) => void }) => (
    <button onClick={() => onOpenEvaluation('e-1')}>open-ker</button>),
}))
vi.mock('../ProjectSettings', () => ({ default: () => <div>settings-screen</div> }))
vi.mock('../ProjectConsole', () => ({ default: () => <div>project-screen</div> }))
vi.mock('../EvaluationPanel', async (orig) => {
  const real = await orig<typeof import('../EvaluationPanel')>()
  return {
    ...real,
    default: ({ evalId, onKerLoaded }: { evalId: string; onKerLoaded?: (i: { title: string; subtitle?: string }) => void }) => {
      useEffect(() => { onKerLoaded?.({ title: 'KER 5 · v1', subtitle: 'Up → Down' }) }, [onKerLoaded])
      return <div>ker-workspace-{evalId}</div>
    },
  }
})

import App from '../../App'

beforeEach(() => { window.location.hash = '#/console/projects' })

async function openWorkspace() {
  render(<App />)
  fireEvent.click(await screen.findByText('open-ker'))
  await screen.findByText('ker-workspace-e-1')
}

describe('the KER workspace', () => {
  it('is reached from the console Open button, and its address names it', async () => {
    await openWorkspace()
    expect(window.location.hash).toBe('#/ker/e-1')
  })

  it('has the item sections, Evidence then Export, and none of the library entries', async () => {
    await openWorkspace()
    const nav = screen.getByRole('navigation', { name: 'Sections' })
    const labels = within(nav).getAllByRole('button').map((b) => b.textContent?.replace('▸', '').trim())
    expect(labels.slice(-6)).toEqual(
      ['Review strategy', 'WoE evaluation', 'KER page', 'Review findings', 'Evidence', 'Export'])
    for (const gone of ['New KER assessment', 'Assemble an AOP', 'KERs', 'Prompt manager', 'Settings']) {
      expect(within(nav).queryByRole('button', { name: gone })).toBeNull()
    }
  })

  it('shows no privacy strip above the page, and an Edit button that opens the Edit card', async () => {
    await openWorkspace()
    expect(screen.queryByTestId('item-controls')).toBeNull()
    fireEvent.click(await screen.findByRole('button', { name: 'Edit' }))
    const dialog = await screen.findByRole('dialog', { name: 'KER 5 · v1' })
    // Who can see it, and delete: the same card the console's rows open.
    expect(await within(dialog).findByText('Who can see it')).toBeTruthy()
    expect(within(dialog).getByRole('button', { name: 'Delete this KER assessment' })).toBeTruthy()
  })

  it('has a brand link back to the console', async () => {
    await openWorkspace()
    const brand = screen.getByRole('link', { name: /back to the console/ })
    expect(brand.getAttribute('href')).toBe('#/console/projects')
    fireEvent.click(brand)
    expect(await screen.findByText('open-ker')).toBeTruthy()
  })
})
