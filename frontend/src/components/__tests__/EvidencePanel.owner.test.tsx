/** Validation goes to the card's own evaluation, and useAnchors reads either source form. */
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { fireEvent, render, renderHook, screen, waitFor } from '@testing-library/react'

vi.mock('axios', () => ({
  default: { get: vi.fn(), post: vi.fn(), interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } } },
}))

import axios from 'axios'
import EvidencePanel, { useAnchors, type AnchorPayload } from '../EvidencePanel'

const get = axios.get as unknown as ReturnType<typeof vi.fn>
const post = axios.post as unknown as ReturnType<typeof vi.fn>

describe('useAnchors', () => {
  beforeEach(() => { get.mockReset(); get.mockResolvedValue({ data: { anchors: [], unanchored: {}, cards: {}, report: {} } }) })

  it('reads an evaluation id from the evaluation route', async () => {
    renderHook(() => useAnchors('ev-1'))
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/evaluation/ev-1/anchors'))
  })

  it('reads an explicit anchors URL as given', async () => {
    renderHook(() => useAnchors('/api/aop/a-1/anchors'))
    await waitFor(() => expect(get).toHaveBeenCalledWith('/api/aop/a-1/anchors'))
  })

  it('reads nothing without a source', () => {
    renderHook(() => useAnchors(null))
    expect(get).not.toHaveBeenCalled()
  })
})

function payload(owner?: string): AnchorPayload {
  return {
    anchors: [{
      topic_key: 't', char_start: 0, char_end: 1, label: 'x', url: '', pmcid: null, statement_ids: ['s1'],
      level: '', unresolved_reason: '', redundant: false, rejected_statement_ids: [], replace_span: true, marker: true,
    }],
    unanchored: {},
    cards: {
      s1: {
        id: 's1', claim: 'A claim', supports: true, status: 'pending', consideration_key: 'k', study_type: null,
        pmcid: 'PMC1', citation: 'Smith 2020', url: '', pmcid_url: '', section: '', paragraph_index: 0,
        verbatim_quote: 'q', scope_verdict: null, public_id: null, origin: 'extracted', reused_from_ker_id: null,
        bank_validation_status: null, mechanism_similarity: null, evaluation_id: owner,
      },
    },
    report: {},
  }
}

describe('validation target', () => {
  beforeEach(() => { post.mockReset(); post.mockResolvedValue({ data: {} }) })

  const accept = async (data: AnchorPayload) => {
    render(<EvidencePanel data={data} evalId="panel-eval" width={340} onWidthChange={() => undefined} onValidated={() => undefined} />)
    fireEvent.click((await screen.findAllByRole('button', { name: /accept|support|agree/i }))[0])
  }

  it("posts to the card's own evaluation", async () => {
    await accept(payload('owner-eval'))
    await waitFor(() => expect(post.mock.calls[0][0]).toBe('/api/evaluation/owner-eval/validate'))
  })

  it('posts to the panel evaluation when the card names none', async () => {
    await accept(payload())
    await waitFor(() => expect(post.mock.calls[0][0]).toBe('/api/evaluation/panel-eval/validate'))
  })
})
