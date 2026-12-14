/**
 * NU-02's acceptance criterion, and UX-08's.
 *
 * *Done when:* Tab never leaves the panel; Escape closes a clean panel and
 * returns focus; Escape on a dirty panel prompts.
 *
 * The three are tested with a real keyboard driver rather than by firing
 * `keyDown` at a node: a focus trap that passes under synthetic events and
 * fails under Tab is the defect, not the test.
 */
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import SidePanel, { Field, SIDE_PANEL_WIDTH } from '../SidePanel'

function Harness({ dirty = false, onClose = () => undefined }: {
  dirty?: boolean
  onClose?: () => void
}) {
  const [open, setOpen] = useState(false)
  return (
    <div>
      <button onClick={() => setOpen(true)}>Open the panel</button>
      <button>A control behind the panel</button>
      {open && (
        <SidePanel
          title="Editing the account of M. Example"
          subtitle="Name, address and affiliation"
          dirty={dirty}
          onClose={() => { setOpen(false); onClose() }}
          footer={<button>Save changes</button>}
        >
          <Field label="Name">
            {(id) => <input id={id} defaultValue="M. Example" />}
          </Field>
          <Field label="Affiliation">
            {(id) => <input id={id} defaultValue="Somewhere" />}
          </Field>
        </SidePanel>
      )}
    </div>
  )
}

describe('the panel announces itself', () => {
  it('is a modal dialog named by its heading', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    const panel = screen.getByRole('dialog')
    expect(panel).toHaveProperty('ariaModal', 'true')
    expect(panel.getAttribute('aria-labelledby')).toBeTruthy()
    expect(screen.getByRole('heading', { level: 2 }).textContent)
      .toBe('Editing the account of M. Example')
  })

  it('names every control it renders', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    expect(screen.getByLabelText('Name')).toBeDefined()
    expect(screen.getByLabelText('Affiliation')).toBeDefined()
  })

  it('is 480 px wide, and the full width on a narrow screen', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    expect(SIDE_PANEL_WIDTH).toBe('min(480px, 100vw)')
    expect(screen.getByRole('dialog').style.width).toBe(SIDE_PANEL_WIDTH)
  })

  it('renders through a portal, outside the opener`s subtree', async () => {
    const user = userEvent.setup()
    const { container } = render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    expect(container.querySelector('[role="dialog"]')).toBeNull()
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
  })
})

describe('focus', () => {
  it('moves into the panel when it opens', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await waitFor(() => {
      expect(screen.getByRole('dialog').contains(document.activeElement)).toBe(true)
    })
  })

  it('never leaves the panel on Tab', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    const panel = screen.getByRole('dialog')
    // More presses than there are controls, so the cycle has to wrap.
    for (let i = 0; i < 12; i++) {
      await user.tab()
      expect(panel.contains(document.activeElement)).toBe(true)
    }
  })

  it('never leaves the panel on Shift+Tab either', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    const panel = screen.getByRole('dialog')
    for (let i = 0; i < 12; i++) {
      await user.tab({ shift: true })
      expect(panel.contains(document.activeElement)).toBe(true)
    }
  })
})

describe('Escape on a clean panel', () => {
  it('closes it and returns focus to the control that opened it', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness onClose={onClose} />)
    const opener = screen.getByRole('button', { name: 'Open the panel' })
    await user.click(opener)
    await user.keyboard('{Escape}')
    expect(onClose).toHaveBeenCalledTimes(1)
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    await waitFor(() => expect(document.activeElement).toBe(opener))
  })

  it('closes on the close button as well', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.click(screen.getByRole('button', {
      name: 'Close the panel: Editing the account of M. Example',
    }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})

describe('Escape on a dirty panel', () => {
  it('prompts instead of closing', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness dirty onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.keyboard('{Escape}')
    expect(onClose).not.toHaveBeenCalled()
    expect(screen.getByRole('alertdialog')).toBeDefined()
    expect(screen.getByRole('dialog')).toBeDefined()
  })

  it('keeps the panel open when the reader keeps editing', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness dirty onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.keyboard('{Escape}')
    await user.click(screen.getByRole('button', { name: 'Keep editing' }))
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(onClose).not.toHaveBeenCalled()
  })

  it('closes once the reader discards', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()
    render(<Harness dirty onClose={onClose} />)
    await user.click(screen.getByRole('button', { name: 'Open the panel' }))
    await user.keyboard('{Escape}')
    await user.click(screen.getByRole('button', { name: 'Discard changes' }))
    expect(onClose).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('dialog')).toBeNull()
  })
})
