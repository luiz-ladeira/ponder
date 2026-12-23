import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import axios from 'axios'
import StatementCard, { designChips } from '../StatementCard'

const get = axios.get as unknown as ReturnType<typeof vi.fn>

const stmt = {
  id: 's1',
  public_id: 'PS123',
  claim: 'Inhibition of X lowers Y.',
  status: 'pending',
  supports: true,
  span: { pmcid: 'PMC999', verbatim_quote: 'X was inhibited and Y fell.', section_xpath: 'body/sec[1]/sec[2]', paragraph_index: 4 },
}

describe('StatementCard', () => {
  it('hides paper, locator and code until expanded', () => {
    render(<StatementCard statement={stmt} onValidate={vi.fn()} />)
    expect(screen.getByText('Inhibition of X lowers Y.')).toBeTruthy()
    expect(screen.getByText('Supports')).toBeTruthy()
    expect(screen.queryByText(/PMC999/)).toBeNull()
    expect(screen.queryByText('PS123')).toBeNull()
    expect(screen.queryByText(/X was inhibited/)).toBeNull()
    fireEvent.click(screen.getByText('Show evidence'))
    expect(screen.getByText(/X was inhibited/)).toBeTruthy()
    expect(screen.getByText(/open in paper/)).toBeTruthy()
    expect((screen.getByText('Show neighbouring sentences') as HTMLButtonElement).disabled).toBe(true)  // no evaluation id here
    expect(screen.getByText('PS123')).toBeTruthy()
    expect(screen.getByText('copy')).toBeTruthy()
    expect(screen.getByText('section 1.2')).toBeTruthy()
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
    expect(screen.queryByText(/A review of X/)).toBeNull()
    fireEvent.click(screen.getByText('Show evidence'))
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
    fireEvent.click(screen.getByText('Show evidence'))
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
    expect(screen.getByText('unverified').getAttribute('title'))
      .toBe('Study design assigned automatically and not yet checked by a reviewer.')
  })

  it('marks a paper with no design record as pending, apart from unverified', () => {
    render(<StatementCard statement={{ ...stmt, study_type: '' }} onValidate={vi.fn()} />)
    const chip = screen.getByText('study design pending')
    expect(chip.getAttribute('title')).toBe('The study design of this paper has not been assigned yet.')
    expect(screen.queryByText('study design unverified')).toBeNull()
    expect(designChips('')).toEqual([])
  })

  it('highlights the key phrase inside its sentence', () => {
    render(<StatementCard statement={{ ...stmt, key_start: 2, key_end: 15 }} onValidate={vi.fn()} />)
    fireEvent.click(screen.getByText('Show evidence'))
    const mark = screen.getByTestId('key-phrase')
    expect(mark.textContent).toBe('was inhibited')
    expect(mark.parentElement?.textContent).toContain('X was inhibited and Y fell.')
  })

  it('shows the whole quote plain when the key offsets do not fit it', () => {
    render(<StatementCard statement={{ ...stmt, key_start: 5, key_end: 999 }} onValidate={vi.fn()} />)
    fireEvent.click(screen.getByText('Show evidence'))
    expect(screen.queryByTestId('key-phrase')).toBeNull()
    expect(screen.getByText(/X was inhibited and Y fell\./)).toBeTruthy()
  })

  it('shows the design from the paper record when the text is missing, and no chip when it is null', () => {
    expect(designChips('', { record_type: 'primary', system: 'animal_in_vivo', design: 'NA', design_status: 'unverified' }))
      .toEqual([{ text: 'primary' }, { text: 'animal in vivo' }, { text: 'unverified', waiting: true }])
    render(<StatementCard statement={{ ...stmt, paper_design: null }} onValidate={vi.fn()} />)
    expect(screen.getByText('Supports')).toBeTruthy()
  })

  it('keeps provenance behind Details', () => {
    render(<StatementCard
      statement={{ ...stmt, origin: 'epmc', entailment: 'entails', gate: ['one_sentence'], stance_basis: 'No effect seen', corroboration_count: 3 }}
      onValidate={vi.fn()} />)
    expect(screen.queryByTestId('provenance')).toBeNull()
    expect(screen.queryByText(/corroborated/)).toBeNull()
    fireEvent.click(screen.getByText('Show evidence'))
    const prov = screen.getByTestId('provenance').textContent || ''
    expect(prov).toContain('PMC999')
    expect(prov).toContain('entailment: entails')
    expect(prov).toContain('gates: one_sentence')
    expect(prov).toContain('No effect seen')
    expect(prov).toContain('3 runs')
  })

  it('renders a statement with no quote without an empty quote block', () => {
    render(<StatementCard statement={{ ...stmt, span: { pmcid: 'PMC999', verbatim_quote: '' } }} onValidate={vi.fn()} showQuote />)
    fireEvent.click(screen.getByText('Show evidence'))
    expect(screen.queryByText(/"/)).toBeNull()
  })

  it('shows the quote on the collapsed card only when showQuote is set', () => {
    const { rerender } = render(<StatementCard statement={stmt} onValidate={vi.fn()} />)
    expect(screen.queryByTestId('collapsed-quote')).toBeNull()
    rerender(<StatementCard statement={{ ...stmt, key_start: 2, key_end: 15 }} onValidate={vi.fn()} showQuote />)
    expect(screen.getByTestId('collapsed-quote').textContent).toContain('X was inhibited and Y fell.')
    expect(screen.getByTestId('key-phrase').textContent).toBe('was inhibited')
  })

  describe('neighbouring sentences', () => {
    beforeEach(() => get.mockReset())

    it('loads on click, marks the cited sentences and hides again', async () => {
      get.mockResolvedValue({ data: { cited_first: 1, cited_last: 1, sentences: [
        { index: 0, text: 'Before.' }, { index: 1, text: 'X was inhibited and Y fell.' }, { index: 2, text: 'After.' },
      ] } })
      render(<StatementCard statement={stmt} currentEvaluationId="E1" onValidate={vi.fn()} />)
      fireEvent.click(screen.getByText('Show evidence'))
      fireEvent.click(screen.getByText('Show neighbouring sentences'))
      await waitFor(() => expect(screen.getByTestId('neighbouring-sentences')).toBeTruthy())
      expect(get.mock.calls[0][0]).toBe('/api/evaluation/E1/paragraph')
      expect(get.mock.calls[0][1]).toEqual({ params: { pmcid: 'PMC999', paragraph_index: 4 } })
      const cited = screen.getByTestId('neighbouring-sentences').querySelectorAll('[data-cited="true"]')
      expect(cited).toHaveLength(1)
      expect(cited[0].textContent).toContain('X was inhibited')
      fireEvent.click(screen.getByText('Hide neighbouring sentences'))
      expect(screen.queryByTestId('neighbouring-sentences')).toBeNull()
    })

    it('says so when the text is not available any more', async () => {
      get.mockImplementation((url: string) => !String(url).endsWith('/paragraph') ? Promise.resolve({ data: {} }) : new Promise((_ok, fail) => fail({ response: { data: { detail: 'Neighbouring sentences are not available for this paper any more.' } } })))
      render(<StatementCard statement={stmt} currentEvaluationId="E1" onValidate={vi.fn()} />)
      fireEvent.click(screen.getByText('Show evidence'))
      fireEvent.click(screen.getByText('Show neighbouring sentences'))
      await waitFor(() => expect(screen.getByRole('alert').textContent)
        .toBe('Neighbouring sentences are not available for this paper any more.'))
    })
  })
})
