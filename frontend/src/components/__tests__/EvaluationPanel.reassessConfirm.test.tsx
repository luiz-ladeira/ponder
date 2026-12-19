/** Re-evaluating spends tokens, so it asks first and says so. */
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('axios', () => ({
  default: {
    get: vi.fn(), post: vi.fn(), put: vi.fn(),
    interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
  },
}))

import { REASSESS_COST_WARNING, confirmReassess } from '../EvaluationPanel'

afterEach(() => { vi.restoreAllMocks() })

describe('confirmReassess', () => {
  it('warns that the re-evaluation uses tokens on the API key', () => {
    const ask = vi.spyOn(window, 'confirm').mockReturnValue(true)
    expect(confirmReassess()).toBe(true)
    expect(ask).toHaveBeenCalledWith(REASSESS_COST_WARNING)
    expect(REASSESS_COST_WARNING).toMatch(/tokens/)
    expect(REASSESS_COST_WARNING).toMatch(/Claude API/)
  })

  it('does not go on when the person declines', () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    expect(confirmReassess()).toBe(false)
  })
})
