import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import StatementCard from '../StatementCard'
import { heldBackSentence, namedReasons, REJECT_REASONS } from '../RejectReason'

const stmt = {
  id: 's1',
  claim: 'Inhibition of X lowers Y.',
  status: 'pending',
  supports: true,
  study_design_tier: 2,
  span: { pmcid: 'PMC999', verbatim_quote: 'X was inhibited and Y fell.', section_xpath: 'body/sec[1]' },
}

describe('reject reason', () => {
  it('offers the six server reasons', () => {
    expect(REJECT_REASONS.map((r) => r.code)).toEqual([
      'quote_does_not_support', 'wrong_direction', 'wrong_study_type',
      'wrong_key_events', 'too_vague', 'other',
    ])
  })

  it('will not reject until a reason is chosen, then sends it', () => {
    const onValidate = vi.fn()
    render(<StatementCard statement={stmt} onValidate={onValidate} />)
    fireEvent.click(screen.getByText('Reject'))
    expect(onValidate).not.toHaveBeenCalled()
    const confirm = screen.getByText('Confirm rejection') as HTMLButtonElement
    expect(confirm.disabled).toBe(true)
    fireEvent.change(screen.getByLabelText('Reason for rejecting'), { target: { value: 'too_vague' } })
    fireEvent.click(screen.getByText('Confirm rejection'))
    expect(onValidate).toHaveBeenCalledWith('s1', 'rejected', 'too_vague')
  })

  it('accept and withdraw need no reason', () => {
    const onValidate = vi.fn()
    const { rerender } = render(<StatementCard statement={stmt} onValidate={onValidate} />)
    fireEvent.click(screen.getByText('Accept'))
    expect(onValidate).toHaveBeenLastCalledWith('s1', 'accepted')
    rerender(<StatementCard statement={{ ...stmt, status: 'rejected' }} onValidate={onValidate} />)
    fireEvent.click(screen.getByText('✗ Rejected'))
    expect(onValidate).toHaveBeenLastCalledWith('s1', 'pending')
  })

  it('states why a statement is held back', () => {
    const v = { accepted: 0, rejected: 1, total: 1, verdict: 'rejected', overridden: false }
    expect(heldBackSentence(v)).toBe('Held back: 1 rejection, needs 3 votes at two thirds accepting')
    expect(heldBackSentence({ ...v, rejected: 2 })).toContain('2 rejections')
    expect(heldBackSentence({ ...v, verdict: 'accepted' })).toBe('')
    expect(heldBackSentence({ ...v, rejected: 0, verdict: 'pending' })).toBe('')
    render(<StatementCard statement={{ ...stmt, validation: v }} onValidate={vi.fn()} />)
    expect(screen.getByText(/Held back: 1 rejection/)).toBeTruthy()
  })

  it('shows reasons only when the API sent named votes', () => {
    const v = { accepted: 0, rejected: 1, total: 1, verdict: 'rejected', overridden: false }
    expect(namedReasons(v)).toEqual([])
    expect(namedReasons({
      ...v, votes: [{ action: 'rejected', by: 'Ada', reason_code: 'wrong_direction' }],
    })).toEqual(['Ada: Wrong direction'])
  })
})
