/**
 * The KER, KE and AOP pages hide the console's left panel behind one Menu button.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, fireEvent, waitFor, within } from '@testing-library/react'

const session = vi.hoisted(() => ({
  state: { loading: false, signedIn: true, authEnabled: false, user: null as unknown, refresh: () => {},
           rights: 'full', may: () => true, activeProject: null, setProject: () => {} },
}))

vi.mock('axios', () => ({
  default: {
    get: vi.fn(() => Promise.resolve({ data: { is_configured: true } })),
    post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))
vi.mock('../../session', () => ({
  useSession: () => session.state,
  apiError: (e: unknown, f: string) => (e instanceof Error ? e.message : f),
  openStream: vi.fn(),
}))
vi.mock('../Console', () => ({
  default: ({ page }: { page?: React.ReactNode }) => <div>console-screen{page}</div>,
}))
vi.mock('../ProjectSettings', () => ({ default: () => <div>settings-screen</div> }))
vi.mock('../PlatformStatus', () => ({ default: () => <span>platform</span> }))
vi.mock('../AccountMenu', () => ({ default: () => <span>account</span> }))
vi.mock('../KerEntry', () => ({ default: () => <div>ker-entry</div> }))
vi.mock('../KeTab', () => ({ KE_SECTIONS: [], KePage: () => <div>ke-page</div> }))
vi.mock('../aop/AopWorkspace', () => ({
  default: () => <div>aop-workspace</div>, aopOpenKey: (id: string) => `aop-${id}`,
}))
vi.mock('../ProjectConsole', () => ({
  default: ({ onNewKer, onAssembleAop }: { onNewKer: () => void; onAssembleAop: () => void }) => (
    <div>project-screen
      <button onClick={onNewKer}>start-ker</button>
      <button onClick={onAssembleAop}>start-aop</button>
    </div>),
}))

import App from '../../App'

const pages: [string, () => Promise<void>][] = [
  ['KER', async () => {
    window.location.hash = '#/project/p1'
    render(<App />)
    fireEvent.click(await screen.findByText('start-ker'))
    await screen.findByText('ker-entry')
  }],
  ['AOP', async () => {
    window.location.hash = '#/project/p1'
    render(<App />)
    fireEvent.click(await screen.findByText('start-aop'))
    await screen.findByText('aop-workspace')
  }],
  ['KE', async () => {
    window.location.hash = '#/ke/k1'
    render(<App />)
    await screen.findByText('ke-page')
  }],
]

describe('console menu on the KER, KE and AOP pages', () => {
  beforeEach(() => { window.location.hash = '' })


  for (const [name, open] of pages) {
    it(`${name}: hidden at first, opens with the button, Escape closes, a tab goes to the console`, async () => {
      await open()
      const button = screen.getByRole('button', { name: /menu/i })
      expect(button.getAttribute('aria-expanded')).toBe('false')
      expect(screen.queryByRole('dialog', { name: 'Console menu' })).toBeNull()

      fireEvent.click(button)
      expect(button.getAttribute('aria-expanded')).toBe('true')
      const panel = screen.getByRole('dialog', { name: 'Console menu' }) as HTMLDialogElement
      expect(button.getAttribute('aria-controls')).toBe(panel.id)
      for (const label of ['Projects', 'KERs', 'KEs', 'AOPs', 'Users', 'Platform health']) {
        expect(within(panel).getByRole('button', { name: label })).toBeTruthy()
      }

      // Escape: the browser closes the dialog, which fires close and returns focus.
      act(() => panel.close())
      expect(screen.queryByRole('dialog', { name: 'Console menu' })).toBeNull()
      expect(button.getAttribute('aria-expanded')).toBe('false')
      expect(document.activeElement).toBe(button)

      // A click on the backdrop reaches the dialog itself.
      fireEvent.click(button)
      fireEvent.click(screen.getByRole('dialog', { name: 'Console menu' }))
      expect(screen.queryByRole('dialog', { name: 'Console menu' })).toBeNull()

      fireEvent.click(button)
      fireEvent.click(within(screen.getByRole('dialog', { name: 'Console menu' })).getByRole('button', { name: 'Evidence' }))
      await screen.findByText('console-screen')
      await waitFor(() => expect(window.location.hash).toBe('#/console/statements'))
      expect(screen.queryByRole('dialog', { name: 'Console menu' })).toBeNull()
    })
  }
})
