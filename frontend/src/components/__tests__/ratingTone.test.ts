/** One palette for every rating pill, each carrying its word. */
import { describe, expect, it } from 'vitest'
import { RATING_TONE, pillStyle, toneOf } from '../../design/ratingTone'

describe('RATING_TONE', () => {
  it('uses the agreed colours', () => {
    expect(RATING_TONE.High).toEqual({ bg: '#dcefd0', fg: '#27501a' })
    expect(RATING_TONE.Moderate).toEqual({ bg: '#fbe9a6', fg: '#654200' })
    expect(RATING_TONE.Low).toEqual({ bg: '#f6cfc6', fg: '#7f2a18' })
  })

  it('gives Not Specified, Not assessed and any unknown word the same grey', () => {
    const grey = { bg: '#d9dbde', fg: '#3f464c' }
    expect(RATING_TONE['Not Specified']).toEqual(grey)
    expect(RATING_TONE['Not assessed']).toEqual(grey)
    expect(toneOf('abstain')).toEqual(grey)
    expect(toneOf(null)).toEqual(grey)
  })

  it('paints fill and text colour with no outline', () => {
    const s = pillStyle('Low')
    expect(s.border).toBeUndefined()
    expect(s.color).toBe('#7f2a18')
    expect(s.background).toBe('#f6cfc6')
  })
})
