import { beforeEach, describe, expect, it } from 'vitest'
import { renderHook } from '@testing-library/react'
import { useStoredState } from '../../useStoredState'

beforeEach(() => sessionStorage.clear())

describe('useStoredState', () => {
  it('returns what was stored when it has the shape of the initial value', () => {
    sessionStorage.setItem('ponder.filter.a', JSON.stringify('abc'))
    expect(renderHook(() => useStoredState('a', '')).result.current[0]).toBe('abc')
  })

  it('falls back to the initial value on another shape or broken JSON', () => {
    sessionStorage.setItem('ponder.filter.b', JSON.stringify({ x: 1 }))
    expect(renderHook(() => useStoredState('b', '')).result.current[0]).toBe('')
    sessionStorage.setItem('ponder.filter.c', JSON.stringify('text'))
    expect(renderHook(() => useStoredState<string[]>('c', [])).result.current[0]).toEqual([])
    sessionStorage.setItem('ponder.filter.d', '{oops')
    expect(renderHook(() => useStoredState('d', 5)).result.current[0]).toBe(5)
  })
})
