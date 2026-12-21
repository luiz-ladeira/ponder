import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import BackLabel from '../BackLabel'

describe('BackLabel', () => {
  it('the accessible name contains the visible text, arrow included', () => {
    render(<button><BackLabel text="← KERs" /></button>)
    expect(screen.getByRole('button', { name: /← KERs/ })).toBeTruthy()
  })
})
