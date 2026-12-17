import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import StatementCard, { designChips } from '../StatementCard'

const stmt = {
  id: 's1',
  public_id: 'PS123',
  claim: 'Inhibition of X lowers Y.',
  status: 'pending',
  supports: true,
  study_design_tier: 2,
  span: { pmcid: 'PMC999', verbatim_quote: 'X was inhibited and Y fell.', section_xpath: 'body/sec[1]/sec[2]' },
}

describe('StatementCard', () => {
  it('hides paper, locator and code until expanded', () => {
    render(<StatementCard statement={stmt} onValidate={vi.fn()} />)
    expect(screen.getByText('Inhibition of X lowers Y.')).toBeTruthy()
    expect(screen.getByText('Supports')).toBeTruthy()
    expect(screen.queryByText(/PMC999/)).toBeNull()
    expect(screen.queryByText('PS123')).toBeNull()
    fireEvent.click(screen.getByText('Details'))
    expect(screen.getByText(/open in paper/)).toBeTruthy()
    expect(screen.getByText('PS123')).toBeTruthy()
    expect(screen.getByText('copy')).toBeTruthy()
    expect(screen.getByText('§1.2')).toBeTruthy()
  })

  it('shows an n papers chip, one row per paper with a secondary mark, and related statements', () => {
    const papers = [
      { pmcid: 'PMC999', quote: 'X was inhibited and Y fell.', section_xpath: 'body/sec[1]', key_start: 0, key_end: 1 },
      { pmcid: 'PMC555', quote: 'A review of X.', section_xpath: 'body/sec[2]', secondary: true },
    ]
    render(<StatementCard
      statement={{ ...stmt, n_papers: 2, papers, related: [{ public_id: 'PS9', claim: 'Broader.', kind: 'broader' }] }}
      onValidate={vi.fn()} />)
    expect(screen.getByText('2 papers')).toBeTruthy()
    expect(screen.queryByTestId('paper-rows')).toBeNull()
    fireEvent.click(screen.getByText('Details'))
    expect(screen.getByTestId('paper-rows').querySelectorAll('li')).toHaveLength(2)
    expect(screen.getByText('secondary')).toBeTruthy()
    expect(screen.getByText(/broader PS9/)).toBeTruthy()
  })

  it('shows how many papers are independent, with the edges in the tooltip', () => {
    const papers = [
      { pmcid: 'PMC999', quote: 'X.' },
      { pmcid: 'PMC555', quote: 'Y.' },
    ]
    const independence = {
      n_papers: 2, n_independent_groups: 1,
      edges: [{ a: 'PMC555', b: 'PMC999', kind: 'cites', evidence: 'reference list' }],
    }
    render(<StatementCard statement={{ ...stmt, n_papers: 2, papers, independence }} onValidate={vi.fn()} />)
    const chip = screen.getByText('2 papers, 1 independent')
    expect(chip.getAttribute('title')).toContain('PMC555 cites PMC999')
  })

  it('shows one Context chip for a context stance', () => {
    render(<StatementCard statement={{ ...stmt, supports: false, stance: 'context' }} onValidate={vi.fn()} />)
    expect(screen.getByText('Context')).toBeTruthy()
    expect(screen.queryByText('Supports')).toBeNull()
  })

  it('shows the reason on a contradicting stance and the Check badge', () => {
    render(<StatementCard
      statement={{ ...stmt, supports: false, stance: 'contradicts', counter_reason: 'no_effect', stance_status: 'check' }}
      onValidate={vi.fn()} />)
    expect(screen.getByText('Contradicts: no effect')).toBeTruthy()
    expect(screen.getByText('Check')).toBeTruthy()
  })

  it('never shows the topic', () => {
    render(<StatementCard statement={{ ...stmt, consideration_key: 'empirical_support' } as never} onValidate={vi.fn()} />)
    fireEvent.click(screen.getByText('Details'))
    expect(screen.queryByText(/empirical/i)).toBeNull()
  })

  it('shows the paper design as chips from the paper record', () => {
    render(<StatementCard
      statement={{ ...stmt, study_type: 'Primary research, Animal in vivo, Controlled experiment' }}
      onValidate={vi.fn()} />)
    expect(screen.getByText('Primary research')).toBeTruthy()
    expect(screen.getByText('Animal in vivo')).toBeTruthy()
    expect(screen.getByText('Controlled experiment')).toBeTruthy()
    expect(screen.queryByText('unverified')).toBeNull()
  })

  it('marks a design that nobody has confirmed', () => {
    render(<StatementCard
      statement={{ ...stmt, study_type: 'Primary research, Unclear (unverified)' }}
      onValidate={vi.fn()} />)
    expect(screen.getByText('Unclear')).toBeTruthy()
    expect(screen.getByText('unverified')).toBeTruthy()
  })

  it('shows no design chip when the paper has no record', () => {
    render(<StatementCard statement={{ ...stmt, study_type: '' }} onValidate={vi.fn()} />)
    expect(screen.queryByText('unverified')).toBeNull()
    expect(designChips('')).toEqual([])
  })

  it('highlights the key phrase inside its sentence', () => {
    render(<StatementCard statement={{ ...stmt, key_start: 2, key_end: 15 }} onValidate={vi.fn()} />)
    const mark = screen.getByTestId('key-phrase')
    expect(mark.textContent).toBe('was inhibited')
    expect(mark.parentElement?.textContent).toContain('X was inhibited and Y fell.')
  })

  it('shows the whole quote plain when the key offsets do not fit it', () => {
    render(<StatementCard statement={{ ...stmt, key_start: 5, key_end: 999 }} onValidate={vi.fn()} />)
    expect(screen.queryByTestId('key-phrase')).toBeNull()
    expect(screen.getByText(/X was inhibited and Y fell\./)).toBeTruthy()
  })
})
