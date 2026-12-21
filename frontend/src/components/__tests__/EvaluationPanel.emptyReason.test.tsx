/**
 * V-06. The axis badge shows the backend's own empty_reason sentence verbatim.
 * A three-way ternary used to label every axis with any other reason as
 * "counter-evidence only", which was false for an axis whose reason was that no
 * Open Access full text was indexed for the relationship.
 */
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'

vi.mock('axios', () => {
  const instance = {
    get: vi.fn(), post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  }
  return { default: instance }
})

import { TailoredPanel } from '../EvaluationPanel'

const NO_OA = 'No Open Access full text was indexed for this relationship'

function axis(empty_reason: string | null) {
  return {
    rating: "Not Specified", narrative: "", supporting_statement_ids: [], supporting_statements: [], counter_statement_ids: [], counter_statements: [], empty_reason,
  }
}

function renderPanel(empty_reason: string | null) {
  const tbh: any = {
    biological_plausibility: axis(empty_reason),
    empirical_support: axis(null),
    rollup_rationale: '',
  }
  return render(
    <TailoredPanel
      tbh={tbh} stale={false} overrideFor={() => undefined}
      onSetOverride={async () => {}} onReleaseOverride={() => {}}
    />,
  )
}

describe('TailoredPanel empty_reason', () => {
  it('renders the backend sentence verbatim and never "counter-evidence only"', () => {
    renderPanel(NO_OA)
    expect(screen.getByText(NO_OA)).toBeTruthy()
    expect(screen.queryByText(/counter-evidence only/)).toBeNull()
  })

  it('renders nothing for an axis with no empty reason', () => {
    renderPanel(null)
    expect(screen.queryByText(NO_OA)).toBeNull()
  })
})
