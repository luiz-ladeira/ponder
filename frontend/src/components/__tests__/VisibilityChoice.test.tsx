import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import VisibilityChoice from '../VisibilityChoice'
import { EVIDENCE_BANK_NOTICE } from '../EvidenceBankNotice'

describe('VisibilityChoice', () => {
  it('is a radio group with each description linked to its radio', () => {
    render(<VisibilityChoice idPrefix="t" value="private" onChange={() => undefined} />)
    expect(screen.getByRole('group', { name: 'Who can see it' })).toBeTruthy()
    const priv = screen.getByRole('radio', { name: 'Private' }) as HTMLInputElement
    expect(priv.checked).toBe(true)
    expect(priv.getAttribute('aria-describedby')).toBe('t-private-desc')
    expect(document.getElementById('t-private-desc')?.textContent)
      .toContain('Only project members can open this project')
    expect(screen.getByRole('radio', { name: 'Platform' })
      .getAttribute('aria-describedby')).toBe('t-platform-desc')
  })

  it('shows the Evidence bank notice below the choice', () => {
    render(<VisibilityChoice idPrefix="t" value="private" onChange={() => undefined} />)
    const note = screen.getByRole('note')
    expect(note.textContent).toContain(EVIDENCE_BANK_NOTICE.heading)
    expect(note.textContent).toContain(EVIDENCE_BANK_NOTICE.consequence)
  })

  it('reports the choice and shows public as platform', async () => {
    const onChange = vi.fn()
    const { rerender } = render(<VisibilityChoice idPrefix="t" value="private" onChange={onChange} />)
    await userEvent.click(screen.getByRole('radio', { name: 'Platform' }))
    expect(onChange).toHaveBeenCalledWith('platform')
    rerender(<VisibilityChoice idPrefix="t" value="public" onChange={onChange} />)
    expect((screen.getByRole('radio', { name: 'Platform' }) as HTMLInputElement).checked).toBe(true)
  })
})
